# Decompiler Stability: Deep Structural Evaluation Framework

## The Problem with Current Metrics

The existing `stability_analysis.py` uses these metrics:

| Current Metric | What It Measures | Why It's Shallow |
|----------------|-----------------|------------------|
| Node count | Number of basic blocks | More nodes ≠ better. Tool A may split blocks that Tool B merges. Both are valid. |
| Edge count | Number of transitions | Same problem — merging linear blocks reduces edges without losing information |
| Node Jaccard | Label overlap | **Fails completely** — tools use different node labeling schemes (hex addresses vs. function names), so Jaccard ≈ 0 even for structurally identical graphs |
| Approximate GED | Edit distance | Too expensive for real CFGs (NP-hard), and the subsampling to 200 nodes throws away most of the graph |
| Execution time | Speed | Useful operationally, says nothing about quality |

> [!CAUTION]
> The biggest flaw: **Node Jaccard between different tools is meaningless** because Angr uses hex addresses (`0x401000`), Ghidra uses function names (`FUN_00401000`), and Radare2 uses `fcn.00401000`. The Jaccard similarity will always be ~0, regardless of structural similarity.

---

## Proposed 5-Tier Evaluation Framework

```
Tier 5: Downstream Impact     ← "Does tool choice affect classification?"
   │                             (Train same GNN on each tool's CFGs)
   │
Tier 4: Cross-Tool Agreement  ← "Do tools agree on function structure?"
   │                             (Per-function CFG matching)
   │
Tier 3: Semantic Quality      ← "How complete is the reconstruction?"
   │                             (Code coverage, function recovery)
   │
Tier 2: Structural Topology   ← "Are the graph shapes similar?"
   │                             (Graph kernels, spectral similarity)
   │
Tier 1: Sanity Checks         ← "Basic operational metrics"
                                 (Determinism, failure rate, speed)
```

---

## Tier 1: Sanity Checks (Operational)

These are necessary but not sufficient. They answer: *"Does the tool work reliably?"*

### 1.1 Intra-Tool Determinism
Run each tool **N times on the same binary**. A good tool should produce **identical** graphs every run.

```python
def check_determinism(binary_path, tool, n_runs=5):
    """Run the same tool N times and check if outputs are identical."""
    graphs = []
    for i in range(n_runs):
        g = extract_cfg(binary_path, tool)
        graphs.append(g)
    
    # Compare all pairs - should all be isomorphic
    all_identical = True
    for i in range(len(graphs)):
        for j in range(i+1, len(graphs)):
            if not nx.is_isomorphic(graphs[i], graphs[j]):
                all_identical = False
    
    return {
        'tool': tool,
        'binary': binary_path,
        'deterministic': all_identical,
        'node_variance': np.var([g.number_of_nodes() for g in graphs]),
        'edge_variance': np.var([g.number_of_edges() for g in graphs]),
    }
```

### 1.2 Failure Rate & Execution Time
*(Already implemented — keep these)*

---

## Tier 2: Structural Topology (Shape Comparison)

These answer: *"Even if node labels differ, are the graph SHAPES similar?"*

### 2.1 Weisfeiler-Leman (WL) Graph Kernel

The WL kernel captures structural similarity by iteratively hashing neighborhood structures. It's the same theoretical foundation as GIN (mentioned in your proposal, Section 2.3.1). **This is label-invariant** — it doesn't care that Angr calls a node `0x401000` and Ghidra calls it `FUN_00401000`.

```python
from grakel import Graph as GrakelGraph, WeisfeilerLehman, VertexHistogram

def wl_kernel_similarity(g1, g2, n_iterations=5):
    """
    Weisfeiler-Leman graph kernel similarity.
    Captures structural similarity independent of node labels.
    Returns similarity score in [0, 1].
    """
    # Convert NetworkX graphs to grakel format
    # Use degree as node label (label-invariant)
    def nx_to_grakel(g):
        edges = list(g.edges())
        node_labels = {n: g.degree(n) for n in g.nodes()}
        return GrakelGraph(edges, node_labels=node_labels)
    
    gk1 = nx_to_grakel(g1)
    gk2 = nx_to_grakel(g2)
    
    wl_kernel = WeisfeilerLehman(
        n_iter=n_iterations,
        base_graph_kernel=VertexHistogram,
        normalize=True
    )
    
    K = wl_kernel.fit_transform([gk1, gk2])
    return K[0, 1]  # Normalized kernel value = similarity
```

### 2.2 Spectral Similarity (Laplacian Eigenvalue Distribution)

Two graphs with similar structure have similar eigenvalue distributions of their graph Laplacian — even if nodes are labeled completely differently. This directly connects to the spectral features mentioned in your proposal (Section 3.3: *"spectral descriptors such as Heat and Wave kernel signatures"*).

```python
def spectral_similarity(g1, g2, k=50):
    """
    Compare eigenvalue distributions of graph Laplacians.
    Invariant to node labeling and ordering.
    Returns distance in [0, 1] (lower = more similar).
    """
    def get_eigenvalues(g, k):
        L = nx.normalized_laplacian_matrix(g).toarray()
        eigenvalues = np.sort(np.linalg.eigvalsh(L))[:k]
        return eigenvalues
    
    eig1 = get_eigenvalues(g1, k)
    eig2 = get_eigenvalues(g2, k)
    
    # Pad to same length
    max_len = max(len(eig1), len(eig2))
    eig1 = np.pad(eig1, (0, max_len - len(eig1)))
    eig2 = np.pad(eig2, (0, max_len - len(eig2)))
    
    # Euclidean distance between eigenvalue sequences
    dist = np.linalg.norm(eig1 - eig2)
    # Normalize to [0, 1]
    max_dist = np.linalg.norm(eig1) + np.linalg.norm(eig2)
    return dist / max_dist if max_dist > 0 else 0.0
```

### 2.3 Degree Distribution Similarity

Compare the overall connectivity pattern — does Tool A produce denser/sparser graphs?

```python
from scipy.stats import wasserstein_distance

def degree_distribution_similarity(g1, g2):
    """
    Earth Mover's Distance between degree distributions.
    Captures: do tools produce similar connectivity patterns?
    Lower = more similar.
    """
    deg1 = sorted([d for _, d in g1.degree()])
    deg2 = sorted([d for _, d in g2.degree()])
    return wasserstein_distance(deg1, deg2)
```

### 2.4 Motif/Substructure Frequency Analysis

Control flow patterns produce characteristic subgraphs:
- **if-else** → diamond motif (node splits into 2 paths, then merges)
- **loops** → back-edges (cycle in CFG)
- **switch/case** → star motif (node with many outgoing edges)

```python
def motif_frequency_vector(g, motif_sizes=[3, 4]):
    """
    Count frequency of small subgraph patterns (motifs).
    Different tools should preserve these control flow patterns.
    """
    features = {}
    
    # Cycle count (loops)
    try:
        cycles = list(nx.simple_cycles(g))
        features['num_cycles'] = len([c for c in cycles if len(c) <= 10])
    except:
        features['num_cycles'] = 0
    
    # Diamond patterns (if-else): nodes with out-degree 2
    # where both successors share a common successor
    diamonds = 0
    for node in g.nodes():
        succs = list(g.successors(node))
        if len(succs) == 2:
            succs_of_a = set(g.successors(succs[0]))
            succs_of_b = set(g.successors(succs[1]))
            if succs_of_a & succs_of_b:  # Common merge point
                diamonds += 1
    features['diamonds'] = diamonds
    
    # Star patterns (switch/case): nodes with high out-degree
    features['high_fanout_nodes'] = sum(1 for _, d in g.out_degree() if d >= 4)
    
    # Sequential chains: nodes with in-degree=1 and out-degree=1
    features['linear_chain_nodes'] = sum(
        1 for n in g.nodes()
        if g.in_degree(n) == 1 and g.out_degree(n) == 1
    )
    
    # Back edges (loops): edges where destination dominates source
    features['back_edge_ratio'] = (
        features['num_cycles'] / max(g.number_of_edges(), 1)
    )
    
    return features

def motif_cosine_similarity(g1, g2):
    """Compare motif frequency vectors using cosine similarity."""
    from sklearn.metrics.pairwise import cosine_similarity
    
    m1 = motif_frequency_vector(g1)
    m2 = motif_frequency_vector(g2)
    
    keys = sorted(set(m1.keys()) | set(m2.keys()))
    v1 = np.array([m1.get(k, 0) for k in keys]).reshape(1, -1)
    v2 = np.array([m2.get(k, 0) for k in keys]).reshape(1, -1)
    
    return cosine_similarity(v1, v2)[0, 0]
```

---

## Tier 3: Semantic Quality (Completeness)

These answer: *"How much of the binary did the tool actually understand?"*

### 3.1 Function Recovery Rate

How many functions does each tool discover? Compare against each other (since we don't have ground truth).

```python
def function_recovery_analysis(binary_path, tools=['angr', 'ghidra', 'radare2']):
    """
    Compare function boundaries across tools.
    Functions that ALL tools agree on are high-confidence.
    Functions only ONE tool finds may be false positives or superior recovery.
    """
    tool_functions = {}
    for tool in tools:
        cfg = extract_cfg(binary_path, tool)
        # Extract function entry points (addresses)
        functions = get_function_entries(binary_path, tool)
        tool_functions[tool] = set(functions)
    
    # Consensus analysis
    all_functions = set.union(*tool_functions.values())
    consensus = set.intersection(*tool_functions.values())
    
    return {
        'total_unique_functions': len(all_functions),
        'consensus_functions': len(consensus),  # All 3 agree
        'consensus_ratio': len(consensus) / len(all_functions),
        'per_tool_count': {t: len(f) for t, f in tool_functions.items()},
        'unique_to_tool': {
            t: len(f - set.union(*(tool_functions[t2] for t2 in tools if t2 != t)))
            for t, f in tool_functions.items()
        }
    }
```

### 3.2 Code Coverage

What percentage of the binary's `.text` section is represented in the CFG?

```python
def code_coverage(binary_path, cfg_graph, tool):
    """
    What fraction of the code section does the CFG cover?
    Higher = tool analyzed more of the binary.
    """
    import pefile
    
    pe = pefile.PE(binary_path)
    text_section = None
    for section in pe.sections:
        if b'.text' in section.Name:
            text_section = section
            break
    
    if not text_section:
        return None
    
    text_start = pe.OPTIONAL_HEADER.ImageBase + text_section.VirtualAddress
    text_end = text_start + text_section.Misc_VirtualSize
    text_size = text_section.Misc_VirtualSize
    
    # Sum up sizes of all basic blocks within .text
    covered_bytes = 0
    for node in cfg_graph.nodes(data=True):
        addr = node[1].get('addr', 0)
        size = node[1].get('size', 0)
        if text_start <= addr < text_end:
            covered_bytes += size
    
    return covered_bytes / text_size if text_size > 0 else 0.0
```

---

## Tier 4: Cross-Tool Structural Agreement (Per-Function)

This is where it gets interesting. Instead of comparing **whole-binary CFGs** (which are massive and hard to compare), compare **per-function CFGs**.

### 4.1 Function-Level CFG Matching

For functions that both tools discover, compare their internal CFG structure:

```python
def per_function_cfg_comparison(binary_path, tool_a, tool_b):
    """
    For each function both tools detect:
    1. Extract the function's local CFG from each tool
    2. Compare using WL kernel (structure-aware, label-invariant)
    
    This is the CORE metric — it measures whether tools agree on
    HOW functions work internally, not just THAT they exist.
    """
    funcs_a = get_function_cfgs(binary_path, tool_a)  # {addr: nx.DiGraph}
    funcs_b = get_function_cfgs(binary_path, tool_b)  # {addr: nx.DiGraph}
    
    # Find common function entry points
    common_addrs = set(funcs_a.keys()) & set(funcs_b.keys())
    
    similarities = []
    for addr in common_addrs:
        cfg_a = funcs_a[addr]
        cfg_b = funcs_b[addr]
        
        # Skip trivial functions (< 3 blocks)
        if cfg_a.number_of_nodes() < 3 or cfg_b.number_of_nodes() < 3:
            continue
        
        sim = wl_kernel_similarity(cfg_a, cfg_b)
        similarities.append({
            'function_addr': hex(addr),
            'blocks_tool_a': cfg_a.number_of_nodes(),
            'blocks_tool_b': cfg_b.number_of_nodes(),
            'wl_similarity': sim,
            'spectral_distance': spectral_similarity(cfg_a, cfg_b),
        })
    
    return {
        'common_functions': len(common_addrs),
        'compared_functions': len(similarities),
        'mean_wl_similarity': np.mean([s['wl_similarity'] for s in similarities]),
        'mean_spectral_distance': np.mean([s['spectral_distance'] for s in similarities]),
        'details': similarities
    }
```

---

## Tier 5: Downstream Impact (The Ultimate Test)

This is the **most important metric** and the one that makes your research genuinely novel:

> *"Does the choice of decompiler actually affect malware classification accuracy?"*

### 5.1 Tool-Specific Classification Accuracy

```python
def downstream_classification_test(tools, dataset_path, model_class='GIN'):
    """
    THE DEFINITIVE TEST:
    1. Generate CFGs for ALL binaries using EACH tool
    2. Train the SAME GNN architecture on each tool's CFGs
    3. Compare classification accuracy
    
    If Tool A gives 92% and Tool B gives 85%, that's a REAL
    difference — not just "Tool A found more nodes."
    """
    results = {}
    
    for tool in tools:
        # 1. Generate CFGs
        cfgs = generate_all_cfgs(dataset_path, tool)
        
        # 2. Convert to PyG dataset
        pyg_dataset = cfgs_to_pyg_dataset(cfgs, labels)
        
        # 3. Train GIN model (same architecture, same hyperparameters)
        model = GIN(num_features=..., num_classes=...)
        accuracy, f1 = train_and_evaluate(model, pyg_dataset)
        
        results[tool] = {
            'accuracy': accuracy,
            'f1_score': f1,
            'num_graphs': len(cfgs),
            'avg_nodes': np.mean([g.number_of_nodes() for g in cfgs]),
        }
    
    return results
```

### 5.2 Feature Stability Across Tools

Do the same topological features (from O2) produce consistent values across tools?

```python
def feature_stability_test(binary_path, tools):
    """
    Extract the SAME structural features from each tool's CFG.
    If features are stable across tools → the choice of decompiler
    doesn't matter for ML (good for reproducibility).
    If features vary wildly → decompiler choice is critical.
    """
    feature_vectors = {}
    for tool in tools:
        cfg = extract_cfg(binary_path, tool)
        features = extract_topological_features(cfg)  # density, degree, etc.
        feature_vectors[tool] = features
    
    # Compute coefficient of variation for each feature across tools
    feature_names = list(feature_vectors[tools[0]].keys())
    stability = {}
    for feat in feature_names:
        values = [feature_vectors[t][feat] for t in tools]
        cv = np.std(values) / (np.mean(values) + 1e-10)  # Coefficient of variation
        stability[feat] = {
            'values': {t: feature_vectors[t][feat] for t in tools},
            'cv': cv,  # Lower = more stable across tools
            'stable': cv < 0.1  # <10% variation = stable
        }
    
    return stability
```

---

## Summary: Complete Metric Hierarchy

| Tier | Metric | Question Answered | Novel? |
|------|--------|-------------------|--------|
| 1 | Determinism (N runs) | Is the tool consistent with itself? | No |
| 1 | Failure rate | Does it crash? | No |
| 1 | Execution time | Is it practical? | No |
| 2 | **WL Kernel Similarity** | Do graphs have the same shape? | **Yes** |
| 2 | **Spectral Distance** | Are eigenvalue distributions similar? | **Yes** |
| 2 | **Motif Frequency Cosine** | Are control flow patterns preserved? | **Yes** |
| 2 | Degree Distribution (EMD) | Is connectivity similar? | Moderate |
| 3 | **Function Recovery Rate** | How many functions found? | Moderate |
| 3 | **Code Coverage** | How much .text section covered? | **Yes** |
| 4 | **Per-Function WL Similarity** | Do tools agree on function internals? | **Yes — novel** |
| 5 | **Downstream Classification Accuracy** | Does tool choice affect ML results? | **Yes — most novel** |
| 5 | **Feature Stability (CV)** | Are ML features consistent across tools? | **Yes — novel** |

---

## How This Maps to Your Proposal

### RQ1: *"How do different decompilation tools affect the consistency and quality of generated graph structures?"*

**Surface answer (current code):** "Angr found 500 nodes, Ghidra found 450" — says nothing.

**Deep answer (this framework):**
- Tier 2: "Despite different node counts, the WL kernel similarity between Angr and Ghidra CFGs is 0.87, indicating highly similar structural topology"
- Tier 3: "Angr recovers 92% of .text section bytes, Ghidra recovers 88%, Radare2 recovers 78%"
- Tier 4: "For the 340 functions all tools agree on, per-function CFG similarity averages 0.91 between Angr-Ghidra but only 0.72 for Radare2-Ghidra"
- Tier 5: **"GIN trained on Angr CFGs achieves 91.2% F1, Ghidra CFGs achieve 90.8%, and Radare2 CFGs achieve 86.3% — confirming that Radare2's lower structural quality translates to measurably worse classification performance"**

### Research Contribution
This framework produces a **multi-dimensional stability assessment** that:
1. Goes beyond surface metrics to capture **structural and semantic** quality
2. Directly measures **downstream impact** on the actual research goal (classification)
3. Is **label-invariant** (doesn't break when tools use different naming schemes)
4. Addresses the **decompilation gap** mentioned in your literature review (Section 2.1.2)

---

## Required Additional Dependencies

```
grakel>=0.8           # Graph kernel computations (WL kernel)
pefile>=2024.0        # PE file parsing for code coverage analysis
```
