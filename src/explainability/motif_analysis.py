"""
P2 — Motif-level family signatures (docs/family_pattern_discovery_plan.md §4).

Per graph: a 22-dim motif vector (6 size-normalized base motifs from the O1
stability pipeline + the 16-class directed triad census as fractions).
Per family: one-vs-rest enrichment under the same pre-registered rule as P1
(|delta| >= 0.33, Holm p < 0.05, fold-sign consistency), then a
degree-preserving null-model check: a candidate motif is only reported as a
STRUCTURAL signature if its median z-score against edge-swap randomizations
is >= 2 in the direction of the effect — otherwise it is annotated
"explained by size/degree profile".

Graphs below --min-nodes (default 10, the radare2 unpacker-stub floor) are
excluded with per-family counts documented.

    python src/explainability/motif_analysis.py --workers 8
    python src/explainability/motif_analysis.py --tools ghidra --graph-types fcg

Outputs (per tool x graph type, under --output):
    motif_matrix_{tool}_{gt}.csv             per-graph 22-dim vectors (cache)
    p2_motif_signatures_{tool}_{gt}.csv/.json
    p2_summary.md, p2_meta.json
"""

import sys
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.explainability.pattern_utils import (  # noqa: E402
    FAMILIES, TOOLS, MOTIF_KEYS, load_thresholds, one_vs_rest_stats,
    fold_sign_consistency, apply_inclusion_rule, discovery_split,
    fold_training_sets, representative_subset, load_graph, motif_vector,
    null_model_z, run_meta, write_json)

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# Worker globals, set by the pool initializer (Windows-spawn safe).
_W = {}


def _init_worker(processed_dir, tool, graph_type, min_nodes,
                 null_randomizations, swap_factor, seed):
    _W.update(processed_dir=processed_dir, tool=tool, graph_type=graph_type,
              min_nodes=min_nodes, null_randomizations=null_randomizations,
              swap_factor=swap_factor, seed=seed)


def _vector_job(item):
    """(name, family) -> per-graph motif row (or exclusion record)."""
    name, family = item
    g = load_graph(_W['processed_dir'], _W['tool'], _W['graph_type'], name)
    if g is None:
        return {'name': name, 'family': family, 'status': 'missing'}
    n, e = g.number_of_nodes(), g.number_of_edges()
    if n < _W['min_nodes']:
        return {'name': name, 'family': family, 'status': 'excluded',
                'num_nodes': n, 'num_edges': e}
    row = {'name': name, 'family': family, 'status': 'ok',
           'num_nodes': n, 'num_edges': e}
    row.update(motif_vector(g))
    return row


def _null_job(item):
    """(name, family) -> {'name', 'family', 'z': {motif: z} or None}."""
    name, family = item
    g = load_graph(_W['processed_dir'], _W['tool'], _W['graph_type'], name)
    z = None
    if g is not None and g.number_of_nodes() >= _W['min_nodes']:
        z = null_model_z(g, _W['null_randomizations'], _W['swap_factor'],
                         seed=_W['seed'] + (hash(name) % 100000))
    return {'name': name, 'family': family, 'z': z}


def _run_pool(jobs, worker, args, tool, gt, thresholds):
    """Map worker over jobs, in-process or with a multiprocessing pool."""
    init_args = (args.processed_dir, tool, gt, thresholds['min_nodes'],
                 thresholds['null_randomizations'], thresholds['swap_factor'],
                 args.seed)
    if args.workers <= 1:
        _init_worker(*init_args)
        return [worker(j) for j in jobs]
    import multiprocessing as mp
    ctx = mp.get_context('fork' if sys.platform != 'win32' else 'spawn')
    with ctx.Pool(args.workers, initializer=_init_worker,
                  initargs=init_args) as pool:
        return pool.map(worker, jobs, chunksize=8)


def build_motif_matrix(tool, gt, pairs, args, thresholds, out_dir):
    """Per-graph motif vectors for every manifest binary (cached to CSV)."""
    cache = out_dir / f'motif_matrix_{tool}_{gt}.csv'
    if cache.exists() and args.reuse_matrix:
        logger.info(f'{tool}_{gt}: reusing {cache.name}')
        return pd.read_csv(cache)
    rows = _run_pool(pairs, _vector_job, args, tool, gt, thresholds)
    df = pd.DataFrame(rows)
    df.to_csv(cache, index=False)
    return df


def null_check(candidates, disc_ok, tool, gt, args, thresholds):
    """
    Median per-graph z per (family, motif candidate) against the
    degree-preserving null. One randomization batch per sampled graph is
    shared across all of that family's candidate motifs.
    """
    rng = np.random.default_rng(args.seed)
    fam_z = {}  # family -> list of {motif: z} dicts
    for fam in sorted({f for f, _ in candidates}):
        names = disc_ok.loc[disc_ok['family'] == fam, 'name'].tolist()
        if len(names) > thresholds['null_sample_per_family']:
            names = list(rng.choice(names, thresholds['null_sample_per_family'],
                                    replace=False))
        jobs = [(n, fam) for n in names]
        results = _run_pool(jobs, _null_job, args, tool, gt, thresholds)
        fam_z[fam] = [r['z'] for r in results if r['z'] is not None]
        logger.info(f'{tool}_{gt}: null model {fam}: '
                    f'{len(fam_z[fam])}/{len(names)} graphs randomizable')

    rows = []
    for fam, motif in candidates:
        zs = [z[motif] for z in fam_z.get(fam, [])]
        med = float(np.median(zs)) if zs else np.nan
        rows.append({'family': fam, 'feature': motif,
                     'null_z_median': med, 'null_n_graphs': len(zs)})
    return pd.DataFrame(rows)


def analyze_combo(tool, gt, args, thresholds, split, folds_sets_all, out_dir):
    train_names, _, _, name_to_family, cmap = split
    pairs = sorted(name_to_family.items())
    mm = build_motif_matrix(tool, gt, pairs, args, thresholds, out_dir)

    # Exclusion accounting (§3.3) — documented per family
    exclusions = (mm[mm['status'] != 'ok'].groupby(['family', 'status'])
                  .size().reset_index(name='count'))
    ok = mm[mm['status'] == 'ok']
    logger.info(f'{tool}_{gt}: {len(ok)} usable graphs, '
                f'{len(mm) - len(ok)} excluded/missing')

    pool = set(train_names) & set(ok['name'])
    reps = representative_subset(pool, cmap)
    disc = ok[ok['name'].isin(reps)]
    full = ok[ok['name'].isin(pool)]

    stats = one_vs_rest_stats(disc, MOTIF_KEYS)
    sens = one_vs_rest_stats(full, MOTIF_KEYS)[['family', 'feature', 'delta']]
    stats = stats.merge(sens.rename(columns={'delta': 'delta_full_set'}),
                        on=['family', 'feature'], how='left')

    fold_sets = [s & reps for s in folds_sets_all]
    signs = fold_sign_consistency(disc, MOTIF_KEYS, fold_sets)
    stats = stats.merge(signs, on=['family', 'feature'], how='left')
    stats = apply_inclusion_rule(stats, thresholds['min_delta'],
                                 thresholds['alpha'])

    # Null-model check on the inclusion-rule survivors only
    candidates = [(r.family, r.feature)
                  for r in stats[stats['included']].itertuples()]
    if candidates and not args.skip_null:
        nulls = null_check(candidates, disc, tool, gt, args, thresholds)
        stats = stats.merge(nulls, on=['family', 'feature'], how='left')
        z, d = stats['null_z_median'], stats['delta']
        stats['structural'] = (
            stats['included']
            & (((d > 0) & (z >= thresholds['null_z']))
               | ((d < 0) & (z <= -thresholds['null_z']))))
        stats['annotation'] = np.where(
            stats['included'] & ~stats['structural'].fillna(False),
            'explained by size/degree profile', '')
    else:
        stats['null_z_median'] = np.nan
        stats['structural'] = np.nan if args.skip_null else False
        stats['annotation'] = 'null model skipped' if args.skip_null else ''

    stats.insert(0, 'graph_type', gt)
    stats.insert(0, 'tool', tool)
    return stats, exclusions


def signature_json(stats, exclusions):
    out = {'exclusions': exclusions.to_dict('records'), 'families': {}}
    for fam in FAMILIES:
        sub = stats[(stats['family'] == fam) & stats['included']]
        sub = sub.reindex(sub['delta'].abs().sort_values(ascending=False).index)
        out['families'][fam] = [
            {k: (None if pd.isna(v) else v) for k, v in row.items()
             if k not in ('tool', 'graph_type')}
            for row in sub.to_dict('records')]
    return out


def write_summary(all_stats, out_dir, thresholds):
    lines = ['# P2 — Motif-level family signatures', '',
             f"Inclusion: |delta| >= {thresholds['min_delta']}, Holm p < "
             f"{thresholds['alpha']}, fold-sign consistent. **bold** = also "
             f"exceeds the degree-preserving null (|median z| >= "
             f"{thresholds['null_z']}) — a structural signature; plain = "
             'explained by size/degree profile.', '']
    for (tool, gt), (stats, exclusions) in all_stats.items():
        lines += [f'## {tool} / {gt}', '',
                  '| Family | Enriched motifs (delta, null z) |', '|---|---|']
        for fam in FAMILIES:
            sub = stats[(stats['family'] == fam) & stats['included']]
            sub = sub.reindex(sub['delta'].abs().sort_values(ascending=False).index)
            if len(sub) == 0:
                cell = '_none_'
            else:
                parts = []
                for r in sub.itertuples():
                    z = ('n/a' if pd.isna(r.null_z_median)
                         else f'{r.null_z_median:+.1f}')
                    label = f'{r.feature} ({r.delta:+.2f}, z={z})'
                    if getattr(r, 'structural', False) is True:
                        label = f'**{label}**'
                    parts.append(label)
                cell = '; '.join(parts)
            lines.append(f'| {fam} | {cell} |')
        lines.append('')
        if len(exclusions):
            lines += ['Excluded graphs (below min-node floor or missing):', '']
            for r in exclusions.itertuples():
                lines.append(f'- {r.family}: {r.count} {r.status}')
            lines.append('')
    (out_dir / 'p2_summary.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--processed-dir', default='data/processed')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--folds', default='results/rigor/cv_fold_assignments.csv')
    parser.add_argument('--tools', nargs='+', default=TOOLS)
    parser.add_argument('--graph-types', nargs='+', default=['cfg', 'fcg'])
    parser.add_argument('--output', default='results/patterns')
    parser.add_argument('--min-nodes', type=int, default=None)
    parser.add_argument('--min-delta', type=float, default=None)
    parser.add_argument('--alpha', type=float, default=None)
    parser.add_argument('--null-randomizations', type=int, default=None)
    parser.add_argument('--null-sample', type=int, default=None)
    parser.add_argument('--swap-factor', type=float, default=None)
    parser.add_argument('--skip-null', action='store_true')
    parser.add_argument('--reuse-matrix', action='store_true',
                        help='reuse a previously computed motif_matrix CSV')
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()

    thresholds = load_thresholds()
    for arg_name, key in [('min_nodes', 'min_nodes'), ('min_delta', 'min_delta'),
                          ('alpha', 'alpha'),
                          ('null_randomizations', 'null_randomizations'),
                          ('null_sample', 'null_sample_per_family'),
                          ('swap_factor', 'swap_factor')]:
        val = getattr(args, arg_name)
        if val is not None:
            thresholds[key] = val

    out_dir = PROJECT_ROOT / args.output
    out_dir.mkdir(parents=True, exist_ok=True)

    split = discovery_split(args.manifest, args.cluster_map, seed=args.seed)
    folds_sets_all = fold_training_sets(args.folds)

    all_stats = {}
    for tool in args.tools:
        for gt in args.graph_types:
            folder = Path(args.processed_dir) / f'{tool}_{gt}_graphs'
            if not folder.exists():
                logger.warning(f'{tool}_{gt}: {folder} missing — skipped')
                continue
            stats, exclusions = analyze_combo(tool, gt, args, thresholds,
                                              split, folds_sets_all, out_dir)
            all_stats[(tool, gt)] = (stats, exclusions)
            stats.to_csv(out_dir / f'p2_motif_signatures_{tool}_{gt}.csv',
                         index=False)
            write_json(out_dir / f'p2_motif_signatures_{tool}_{gt}.json',
                       signature_json(stats, exclusions))
            n_inc = int(stats['included'].sum())
            n_str = int(stats['structural'].fillna(False).sum())
            logger.info(f'{tool}_{gt}: {n_inc} enriched motifs, '
                        f'{n_str} survive the null model')

    if not all_stats:
        logger.error('No graph folders found — nothing written')
        sys.exit(1)

    write_summary(all_stats, out_dir, thresholds)
    write_json(out_dir / 'p2_meta.json', run_meta(
        step='p2_motif_analysis', seed=args.seed, thresholds=thresholds,
        processed_dir=str(args.processed_dir), manifest=str(args.manifest),
        cluster_map=str(args.cluster_map), folds=str(args.folds),
        combos=[f'{t}_{g}' for t, g in all_stats]))
    logger.info(f'-> {out_dir / "p2_summary.md"}')


if __name__ == '__main__':
    main()
