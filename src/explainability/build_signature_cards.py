"""
Signature cards + triangulation + webapp audit
(docs/family_pattern_discovery_plan.md §6).

Aggregates the P1/P2/P3 outputs and the validation report into:

    family_signatures.md / .json   one signature card per family (the JSON
                                   is webapp-loadable so O5 can replace its
                                   hard-coded heuristics)
    triangulation_matrix.md        cross-level agreement per family: a theme
                                   is CONFIRMED only when >= 2 independent
                                   evidence levels agree (§4)
    webapp_rules_audit.md          confirmed/refuted/refined verdict for each
                                   hard-coded rule in webapp/backend/app.py
                                   ::_heuristic_classify, measured on
                                   train-split representatives
    pattern_run_meta.json          consolidated reproducibility stamp

Refuses to run when upstream artifacts are missing (plan §8 gate) unless
--allow-missing is passed.

    python src/explainability/build_signature_cards.py --primary-tool ghidra
"""

import sys
import json
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.explainability.pattern_utils import (  # noqa: E402
    FAMILIES, TOOLS, load_thresholds, discovery_split,
    representative_subset, run_meta, write_json, df_to_markdown)
from src.explainability.family_signatures import load_feature_matrix  # noqa: E402

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# Structural themes linking the three evidence levels. A P1 feature or P2/P3
# motif dimension "votes" for a theme; a theme is confirmed for a family when
# >= 2 levels vote for it (§4 triangulation principle).
THEMES = {
    'hub / star fan-out': {
        'p1': {'max_degree', 'avg_degree', 'density'},
        'p2': {'high_fanout', 'branch_nodes', 'triad_021D', 'triad_021U',
               'triad_120D', 'triad_120U', 'triad_210', 'triad_300'},
    },
    'linear chains': {
        'p1': set(),
        'p2': {'linear_nodes', 'triad_012', 'triad_021C'},
    },
    'cycles / looping flow': {
        'p1': {'num_cycles'},
        'p2': {'cyclomatic', 'triad_030T', 'triad_030C', 'triad_201'},
    },
    'fragmentation / leaves': {
        'p1': {'num_connected_components'},
        'p2': {'leaf_nodes', 'triad_003', 'self_loops'},
    },
    'size / density profile': {
        'p1': {'num_nodes', 'num_edges', 'clustering_coefficient',
               'degree_assortativity', 'betweenness_centrality_mean'},
        'p2': set(),
    },
}


def theme_of_p1(feature):
    for theme, spec in THEMES.items():
        if feature in spec['p1']:
            return theme
    if feature.startswith(('laplacian_eig_', 'hks_', 'wks_')):
        return 'spectral profile'
    return None


def theme_of_p2(motif):
    for theme, spec in THEMES.items():
        if motif in spec['p2']:
            return theme
    return None


# ───────────────────── webapp heuristic rules ─────────────────────
# Mirrors webapp/backend/app.py::_heuristic_classify (lines ~268-304).
# Column names follow the feature matrices.

WEBAPP_RULES = [
    ('Benign', 'num_nodes > 200 and density > 0.005',
     lambda r: r['num_nodes'] > 200 and r['density'] > 0.005),
    ('Benign', 'clustering_coefficient > 0.1',
     lambda r: r['clustering_coefficient'] > 0.1),
    ('Benign', 'num_nodes > 500',
     lambda r: r['num_nodes'] > 500),
    ('Zeroaccess', 'max_degree > 50 and num_nodes < 200  ("dense star")',
     lambda r: r['max_degree'] > 50 and r['num_nodes'] < 200),
    ('Zeroaccess', 'density > 0.1 and num_nodes < 100',
     lambda r: r['density'] > 0.1 and r['num_nodes'] < 100),
    ('Zbot', 'betweenness > 0.05 and 50 < num_nodes < 300  ("C&C hub")',
     lambda r: r['betweenness_centrality_mean'] > 0.05
     and 50 < r['num_nodes'] < 300),
    ('Zbot', 'num_cycles > 20 and num_nodes < 250',
     lambda r: r['num_cycles'] > 20 and r['num_nodes'] < 250),
    ('Locker', 'num_nodes < 80 and num_edges < 100',
     lambda r: r['num_nodes'] < 80 and r['num_edges'] < 100),
    ('Locker', 'num_connected_components <= 3 and num_nodes < 100',
     lambda r: r['num_connected_components'] <= 3 and r['num_nodes'] < 100),
    ('Winwebsec', '100 < num_nodes < 400 and avg_degree > 3',
     lambda r: 100 < r['num_nodes'] < 400 and r['avg_degree'] > 3),
    ('Winwebsec', 'clustering_coefficient > 0.05 and density < 0.05',
     lambda r: r['clustering_coefficient'] > 0.05 and r['density'] < 0.05),
    ('Mediyes', '50 < num_nodes < 250 and 0.01 < density < 0.08',
     lambda r: 50 < r['num_nodes'] < 250 and 0.01 < r['density'] < 0.08),
    ('Mediyes', 'num_cycles > 10 and betweenness < 0.03',
     lambda r: r['num_cycles'] > 10
     and r['betweenness_centrality_mean'] < 0.03),
]


def audit_webapp_rules(feature_dir, manifest, cluster_map, tool, gt, seed):
    """
    Fraction of family vs non-family train representatives satisfying each
    hard-coded rule. Verdict: confirmed (family fraction >= 30% and >= 2x the
    rest), refuted (<= rest, or fires for < 10% of the family), else refined.
    """
    df, _ = load_feature_matrix(feature_dir, tool, gt)
    if df is None:
        return None
    train, _, _, _, cmap = discovery_split(manifest, cluster_map, seed=seed)
    reps = representative_subset(set(train) & set(df['name']), cmap)
    sub = df[df['name'].isin(reps)].fillna(0.0)

    rows = []
    for fam, desc, cond in WEBAPP_RULES:
        fires = sub.apply(cond, axis=1)
        in_fam = sub['family'] == fam
        fam_frac = float(fires[in_fam].mean()) if in_fam.any() else np.nan
        rest_frac = float(fires[~in_fam].mean()) if (~in_fam).any() else np.nan
        if np.isnan(fam_frac):
            verdict = 'no data'
        elif fam_frac >= 0.3 and fam_frac >= 2 * max(rest_frac, 1e-9):
            verdict = 'confirmed'
        elif fam_frac <= rest_frac or fam_frac < 0.1:
            verdict = 'refuted'
        else:
            verdict = 'refined'
        rows.append({'family': fam, 'rule': desc,
                     'family_frac': round(fam_frac, 3),
                     'rest_frac': round(rest_frac, 3), 'verdict': verdict})
    return pd.DataFrame(rows)


# ───────────────────────── loading upstream ─────────────────────────

def load_upstream(patterns_dir, tool, gt):
    """(p1 json, p2 json, p2 csv, p3 json or None) for one combo."""
    p1 = patterns_dir / f'p1_feature_signatures_{tool}_{gt}.json'
    p2 = patterns_dir / f'p2_motif_signatures_{tool}_{gt}.json'
    p3 = patterns_dir / f'p3_explanation_signatures_{tool}_{gt}.json'
    out = {}
    out['p1'] = json.loads(p1.read_text()) if p1.exists() else None
    out['p2'] = json.loads(p2.read_text()) if p2.exists() else None
    out['p3'] = json.loads(p3.read_text()) if p3.exists() else None
    return out


def robustness_labels(validation):
    """{(family, feature): 'robust'|'single-tool'} from the validation json."""
    labels = {}
    for key in ('robustness_p1', 'robustness_p2'):
        for rec in (validation or {}).get(key, []) or []:
            labels[(rec['family'], rec['feature'])] = (
                'decompiler-robust' if rec['robust'] else
                f"single-tool ({rec['tools']})")
    return labels


# ───────────────────────── card assembly ─────────────────────────

def describe(fam, p1_feats, p2_motifs, p3_info):
    """Plain-language one-paragraph description (plan §6)."""
    bits = []
    if p1_feats:
        top = p1_feats[:3]
        phr = ', '.join(
            f"{'higher' if rec['delta'] > 0 else 'lower'} {rec['feature']}"
            for rec in top)
        bits.append(f'Compared with all other families, {fam} binaries show '
                    f'{phr}')
    structural = [m for m in p2_motifs if m.get('structural') is True]
    if structural:
        phr = ', '.join(m['feature'] for m in structural[:3])
        bits.append(f'their graphs are structurally enriched (beyond what '
                    f'size and degree alone explain) in {phr}')
    elif p2_motifs:
        phr = ', '.join(m['feature'] for m in p2_motifs[:3])
        bits.append(f'their motif profile differs in {phr}, though this is '
                    f'explained by the size/degree profile')
    if p3_info and p3_info.get('n_explanations'):
        cov = p3_info['coverage']
        dom = ', '.join(p3_info['dominant_top_motifs'][:3]) or 'mixed motifs'
        bits.append(f'the trained GNN recognizes the family through '
                    f'subgraphs dominated by {dom} '
                    f'(coverage {cov:.0%} of correctly classified samples)')
    if not bits:
        return (f'No graph property passed the pre-registered evidence '
                f'thresholds for {fam}; the family is separated by a '
                f'combination of weaker signals rather than one distinctive '
                f'structure (a valid, reportable outcome).')
    return '. '.join(b[0].upper() + b[1:] for b in bits) + '.'


def build_cards(patterns_dir, tool, gts, validation):
    labels = robustness_labels(validation)
    fid = {(r['tool'], r['graph_type'], r['family']): r
           for r in (validation or {}).get('fidelity', []) or []}
    stab = {(r['tool'], r['graph_type'], r['family']): r
            for r in (validation or {}).get('stability', []) or []}

    cards = {}
    for fam in FAMILIES:
        card = {'family': fam, 'primary_tool': tool, 'graph_types': {}}
        for gt in gts:
            up = load_upstream(patterns_dir, tool, gt)
            p1_feats = (up['p1'] or {}).get(fam, [])
            p2_motifs = ((up['p2'] or {}).get('families') or {}).get(fam, [])
            p3_info = ((up['p3'] or {}).get('families') or {}).get(fam)
            for rec in p1_feats:
                rec['robustness'] = labels.get((fam, rec['feature']), 'n/a')
            for rec in p2_motifs:
                rec['robustness'] = labels.get((fam, rec['feature']), 'n/a')
            entry = {
                'features': p1_feats,
                'motifs': p2_motifs,
                'gnn_explanation': p3_info,
                'fidelity': fid.get((tool, gt, fam)),
                'stability': stab.get((tool, gt, fam)),
                'description': describe(fam, p1_feats, p2_motifs, p3_info),
            }
            card['graph_types'][gt] = entry
        cards[fam] = card
    return cards


def triangulate(cards, gt):
    """Theme-level agreement table rows for one graph type."""
    rows = []
    for fam, card in cards.items():
        entry = card['graph_types'].get(gt, {})
        votes = {}  # theme -> set of levels
        for rec in entry.get('features') or []:
            t = theme_of_p1(rec['feature'])
            if t:
                votes.setdefault(t, set()).add('P1')
        for rec in entry.get('motifs') or []:
            t = theme_of_p2(rec['feature'])
            if t:
                votes.setdefault(t, set()).add('P2')
        p3 = entry.get('gnn_explanation') or {}
        for motif in p3.get('dominant_top_motifs', []):
            t = theme_of_p2(motif)
            if t:
                votes.setdefault(t, set()).add('P3')
        if not votes:
            rows.append({'family': fam, 'theme': '—', 'levels': '',
                         'verdict': 'no significant pattern'})
            continue
        for theme, levels in sorted(votes.items(),
                                    key=lambda kv: -len(kv[1])):
            verdict = ('CONFIRMED (>=2 levels)' if len(levels) >= 2
                       else 'tentative (1 level)')
            rows.append({'family': fam, 'theme': theme,
                         'levels': '+'.join(sorted(levels)),
                         'verdict': verdict})
    return pd.DataFrame(rows)


def write_cards_md(cards, gts, path):
    lines = ['# Family signature cards (O4)', '',
             'Evidence levels: P1 = feature statistics, P2 = motif '
             'enrichment (bold = survives the degree-preserving null), '
             'P3 = GNN explanation profile. Discovery on train-split '
             'cluster representatives; validation on the untouched test '
             'split (see validation_report.md).', '']
    for fam, card in cards.items():
        lines += [f'## {fam}', '']
        for gt in gts:
            e = card['graph_types'].get(gt)
            if not e:
                continue
            lines += [f'### {card["primary_tool"]} / {gt}', '',
                      e['description'], '']
            if e['features']:
                lines += ['| P1 feature | delta | fold mean±std | robustness |',
                          '|---|---|---|---|']
                for r in e['features'][:8]:
                    fm = r.get('delta_fold_mean')
                    fs = r.get('delta_fold_std')
                    cell = (f'{fm:+.2f}±{fs:.2f}'
                            if fm is not None and fs is not None else 'n/a')
                    lines.append(f"| {r['feature']} | {r['delta']:+.2f} | "
                                 f"{cell} | {r.get('robustness', 'n/a')} |")
                lines.append('')
            if e['motifs']:
                lines += ['| P2 motif | delta | null z | structural | robustness |',
                          '|---|---|---|---|---|']
                for r in e['motifs'][:8]:
                    z = r.get('null_z_median')
                    zc = f'{z:+.1f}' if isinstance(z, (int, float)) and \
                        not pd.isna(z) else 'n/a'
                    lines.append(
                        f"| {r['feature']} | {r['delta']:+.2f} | {zc} | "
                        f"{'yes' if r.get('structural') is True else 'no'} | "
                        f"{r.get('robustness', 'n/a')} |")
                lines.append('')
            p3 = e['gnn_explanation']
            if p3 and p3.get('n_explanations'):
                lines.append(
                    f"GNN explanations: n={p3['n_explanations']}, coverage "
                    f"{p3['coverage']:.2f}, dominant motifs: "
                    f"{', '.join(p3['dominant_top_motifs'][:4])}.")
                lines.append('')
    Path(path).write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--patterns-dir', default='results/patterns')
    parser.add_argument('--feature-dir', default='results/feature_report_pe_v2')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--primary-tool', default='ghidra',
                        help='tool whose statistics populate the cards '
                             '(ghidra = Phase 1 winner)')
    parser.add_argument('--webapp-tool', default='radare2',
                        help='the webapp inference path uses radare2')
    parser.add_argument('--graph-types', nargs='+', default=['cfg', 'fcg'])
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--allow-missing', action='store_true',
                        help='build with whatever upstream artifacts exist')
    args = parser.parse_args()

    patterns_dir = PROJECT_ROOT / args.patterns_dir

    # §8 gate: refuse when upstream meta files are missing
    required = ['p1_meta.json', 'p2_meta.json', 'p3_meta.json',
                'validation_report.json']
    missing = [m for m in required if not (patterns_dir / m).exists()]
    if missing and not args.allow_missing:
        logger.error(f'Upstream artifacts missing: {missing}. Run the '
                     'earlier pipeline steps first, or pass --allow-missing.')
        sys.exit(1)
    if missing:
        logger.warning(f'Building without: {missing}')

    val_path = patterns_dir / 'validation_report.json'
    validation = json.loads(val_path.read_text()) if val_path.exists() else {}

    cards = build_cards(patterns_dir, args.primary_tool, args.graph_types,
                        validation)
    write_json(patterns_dir / 'family_signatures.json', cards)
    write_cards_md(cards, args.graph_types,
                   patterns_dir / 'family_signatures.md')

    tri_lines = ['# Triangulation matrix (§4)', '',
                 'A structural claim is CONFIRMED only when at least two '
                 'independent evidence levels agree on the same theme.', '']
    for gt in args.graph_types:
        tri = triangulate(cards, gt)
        if len(tri):
            tri_lines += [f'## {args.primary_tool} / {gt}', '',
                          df_to_markdown(tri), '']
    (patterns_dir / 'triangulation_matrix.md').write_text(
        '\n'.join(tri_lines), encoding='utf-8')

    audit_lines = ['# Webapp heuristic rules audit (§5 external alignment)',
                   '',
                   'Each hard-coded rule in webapp/backend/app.py'
                   '::_heuristic_classify, measured on train-split cluster '
                   'representatives of the webapp\'s own extraction tool '
                   f'({args.webapp_tool}). family_frac / rest_frac = fraction '
                   'of that family / of all other binaries the rule fires '
                   'on.', '']
    for gt in args.graph_types:
        audit = audit_webapp_rules(args.feature_dir, args.manifest,
                                   args.cluster_map, args.webapp_tool, gt,
                                   args.seed)
        if audit is not None:
            audit_lines += [f'## {args.webapp_tool} / {gt}', '',
                            df_to_markdown(audit), '']
    (patterns_dir / 'webapp_rules_audit.md').write_text(
        '\n'.join(audit_lines), encoding='utf-8')

    metas = {}
    for m in ['p1_meta.json', 'p2_meta.json', 'p3_meta.json']:
        p = patterns_dir / m
        if p.exists():
            metas[m.replace('.json', '')] = json.loads(p.read_text())
    write_json(patterns_dir / 'pattern_run_meta.json', run_meta(
        step='build_signature_cards', seed=args.seed,
        thresholds=load_thresholds(), primary_tool=args.primary_tool,
        webapp_tool=args.webapp_tool, upstream=metas))

    logger.info(f'-> {patterns_dir / "family_signatures.md"}')
    logger.info(f'-> {patterns_dir / "triangulation_matrix.md"}')
    logger.info(f'-> {patterns_dir / "webapp_rules_audit.md"}')


if __name__ == '__main__':
    main()
