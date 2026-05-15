"""
Phase 6 — Web Prototype Backend (FastAPI).

Provides the REST API for the malware static analysis web prototype.

Endpoints:
    POST /api/analyze   — Upload a PE binary for analysis
    GET  /api/health     — Health check
    GET  /api/models     — List available model configurations
    GET  /              — Serve the frontend

Pipeline:  upload → validate → decompile (Radare2) → extract features → classify → respond

Usage:
    cd webapp/backend
    uvicorn app:app --reload --port 8000
"""

import os
import sys
import json
import uuid
import shutil
import pickle
import asyncio
import logging
import tempfile
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import numpy as np

# ── Project paths ──
BACKEND_DIR = Path(__file__).resolve().parent
WEBAPP_DIR = BACKEND_DIR.parent
PROJECT_ROOT = WEBAPP_DIR.parent
FRONTEND_DIR = WEBAPP_DIR / "frontend"
SANDBOX_DIR = PROJECT_ROOT / "data" / "sandbox"

sys.path.insert(0, str(PROJECT_ROOT))

# ── Logging ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
)
logger = logging.getLogger("webapp")

# ── FastAPI app ──
app = FastAPI(
    title="Malware Static Analysis — Web Prototype",
    description="Phase 6 (O5): Upload PE binaries for graph-based malware classification.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Config ──
MAX_UPLOAD_MB = 50
ALLOWED_EXTENSIONS = {".exe", ".dll"}
FAMILY_NAMES = ["Benign", "Locker", "Mediyes", "Winwebsec", "Zbot", "Zeroaccess"]
FAMILY_DESCRIPTIONS = {
    "Benign": "This file appears to be a legitimate, non-malicious executable.",
    "Locker": "Ransomware family that locks the user's screen or files and demands payment.",
    "Mediyes": "Click-fraud trojan that generates revenue by redirecting web traffic.",
    "Winwebsec": "Rogue security software that displays fake antivirus warnings.",
    "Zbot": "Banking trojan (Zeus) that steals financial credentials via keylogging.",
    "Zeroaccess": "Rootkit/botnet trojan used for click-fraud and cryptocurrency mining.",
}

# ── Lazy-loaded pipeline components ──
_pipeline = {
    "extractor": None,
    "model": None,
    "scaler": None,
    "label_encoder": None,
    "ready": False,
}


def _ensure_sandbox():
    """Create the sandbox directory for uploaded files."""
    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)


def _validate_file(filename: str, size: int) -> None:
    """Validate uploaded file extension and size."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    if size > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {MAX_UPLOAD_MB} MB"
        )


def _compute_file_hash(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def _extract_graph(binary_path: str, graph_type: str = "fcg", decompiler: str = "radare2"):
    """
    Extract a graph from a PE binary using the specified decompiler.

    Supported decompilers: radare2 (fastest), angr (detailed), ghidra (best for GNNs).
    Falls back to None on failure.
    """
    try:
        if decompiler == "angr":
            from src.decompiler.angr_extractor import AngrExtractor
            extractor = AngrExtractor(binary_path)
            if graph_type == "cfg":
                graph = extractor.extract_cfg()
            else:
                graph = extractor.extract_cg()
        elif decompiler == "ghidra":
            from src.decompiler.ghidra_extractor import GhidraExtractor
            extractor = GhidraExtractor(binary_path)
            if graph_type == "cfg":
                graph = extractor.extract_cfg()
            else:
                graph = extractor.extract_cg()
        else:  # radare2 (default)
            from src.decompiler.radare2_extractor import Radare2Extractor
            extractor = Radare2Extractor(binary_path)
            if graph_type == "cfg":
                graph = extractor.extract_cfg()
            else:
                graph = extractor.extract_cg()

        if graph is None:
            logger.warning(f"{decompiler} returned None for {binary_path}")
            return None

        return graph

    except Exception as e:
        logger.error(f"Graph extraction failed ({decompiler}): {e}")
        return None


def _extract_features(graph):
    """Extract topological + spectral features from a NetworkX graph."""
    try:
        from src.features.topological_features import extract_topological_features
        from src.features.spectral_features import extract_spectral_features

        topo = extract_topological_features(graph)
        try:
            spec = extract_spectral_features(
                graph,
                num_eigenvalues=20,
                hks_t=[1.0, 5.0, 10.0],
                wks_e=[1.0, 2.0, 5.0]
            )
        except Exception:
            # Spectral features may fail on Windows (SIGALRM not available)
            spec = {}
            for i in range(20):
                spec[f'laplacian_eig_{i}'] = 0.0
            for t in [1.0, 5.0, 10.0]:
                spec[f'hks_t{t}'] = 0.0
            for e in [1.0, 2.0, 5.0]:
                spec[f'wks_e{e}'] = 0.0

        features = {**topo, **spec}
        return features

    except Exception as e:
        logger.error(f"Feature extraction failed: {e}")
        return None


def _classify_features(features: dict):
    """
    Classify using pre-trained XGBoost model (best performer: 95.94% accuracy).

    If no trained model pickle is available, falls back to a heuristic
    classifier based on feature thresholds from the training data.
    """
    try:
        # Try loading saved XGBoost model
        model_path = PROJECT_ROOT / "models" / "checkpoints" / "xgboost_radare2_cfg.pkl"
        if model_path.exists():
            with open(model_path, "rb") as f:
                pipeline = pickle.load(f)

            feature_names = sorted(features.keys())
            X = np.array([[features.get(f, 0.0) for f in feature_names]])
            X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)

            proba = pipeline.predict_proba(X)[0]
            pred_idx = int(np.argmax(proba))
            return {
                "predicted_class": FAMILY_NAMES[pred_idx],
                "confidence": float(proba[pred_idx]),
                "probabilities": {
                    FAMILY_NAMES[i]: float(p) for i, p in enumerate(proba)
                },
                "model_used": "XGBoost (radare2_cfg, 95.94% CV accuracy)",
            }
    except Exception as e:
        logger.warning(f"XGBoost model loading failed: {e}")

    # ── Heuristic fallback classifier ──
    # Uses feature thresholds derived from training data analysis
    return _heuristic_classify(features)


def _heuristic_classify(features: dict):
    """
    Rule-based heuristic classifier based on topological feature patterns
    observed during Phase 3 analysis.

    This serves as a demonstration fallback when no trained model is available.
    Real deployment should use the trained XGBoost/RF model.
    """
    n_nodes = features.get("num_nodes", 0)
    n_edges = features.get("num_edges", 0)
    density = features.get("density", 0)
    avg_degree = features.get("avg_degree", 0)
    max_degree = features.get("max_degree", 0)
    clustering = features.get("clustering_coefficient", 0)
    n_components = features.get("num_connected_components", 1)
    betweenness = features.get("betweenness_centrality_mean", 0)
    assortativity = features.get("degree_assortativity", 0)
    n_cycles = features.get("num_cycles", 0)

    # Handle NaN/None
    import math
    def safe(v):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return 0.0
        return float(v)

    n_nodes = safe(n_nodes)
    n_edges = safe(n_edges)
    density = safe(density)
    avg_degree = safe(avg_degree)
    max_degree = safe(max_degree)
    clustering = safe(clustering)
    betweenness = safe(betweenness)
    n_cycles = safe(n_cycles)

    # Scoring heuristic based on Phase 3 feature analysis findings
    scores = {name: 0.0 for name in FAMILY_NAMES}

    # Benign binaries: typically larger graphs, higher density, more structure
    if n_nodes > 200 and density > 0.005:
        scores["Benign"] += 2.0
    if clustering > 0.1:
        scores["Benign"] += 1.5
    if n_nodes > 500:
        scores["Benign"] += 1.0

    # Zeroaccess: small, dense star-topology (high max_degree, low node count)
    if max_degree > 50 and n_nodes < 200:
        scores["Zeroaccess"] += 3.0
    if density > 0.1 and n_nodes < 100:
        scores["Zeroaccess"] += 1.5

    # Zbot: moderate size, high betweenness (centralized C&C communication)
    if betweenness > 0.05 and 50 < n_nodes < 300:
        scores["Zbot"] += 2.5
    if n_cycles > 20 and n_nodes < 250:
        scores["Zbot"] += 1.0

    # Locker: small graphs, few components (simple lock mechanism)
    if n_nodes < 80 and n_edges < 100:
        scores["Locker"] += 2.0
    if safe(n_components) <= 3 and n_nodes < 100:
        scores["Locker"] += 1.5

    # Winwebsec: moderate complexity, many UI-related calls
    if 100 < n_nodes < 400 and avg_degree > 3:
        scores["Winwebsec"] += 2.0
    if clustering > 0.05 and density < 0.05:
        scores["Winwebsec"] += 1.0

    # Mediyes: moderate size, moderate density (click-fraud traffic)
    if 50 < n_nodes < 250 and 0.01 < density < 0.08:
        scores["Mediyes"] += 2.0
    if n_cycles > 10 and betweenness < 0.03:
        scores["Mediyes"] += 1.0

    # Normalize to probabilities
    total = sum(scores.values())
    if total == 0:
        # Default: slightly favor benign with uniform-ish distribution
        probs = {name: 1.0 / len(FAMILY_NAMES) for name in FAMILY_NAMES}
        probs["Benign"] = 0.25
        remaining = (1.0 - 0.25) / (len(FAMILY_NAMES) - 1)
        for k in probs:
            if k != "Benign":
                probs[k] = remaining
    else:
        probs = {name: score / total for name, score in scores.items()}

    pred_class = max(probs, key=probs.get)

    return {
        "predicted_class": pred_class,
        "confidence": float(probs[pred_class]),
        "probabilities": probs,
        "model_used": "Heuristic (demo mode — no trained model loaded)",
    }


def _graph_to_vis_data(graph, max_nodes: int = 500):
    """
    Convert a NetworkX graph to vis.js compatible node/edge data.

    Limits to max_nodes for performance. Computes degree-based sizing.
    """
    import networkx as nx

    if graph is None:
        return {"nodes": [], "edges": []}

    nodes_list = list(graph.nodes())

    # Subsample large graphs
    if len(nodes_list) > max_nodes:
        # Keep highest-degree nodes for interesting visualization
        degree_map = dict(graph.degree())
        nodes_list = sorted(degree_map, key=degree_map.get, reverse=True)[:max_nodes]
        graph = graph.subgraph(nodes_list).copy()

    node_to_idx = {n: i for i, n in enumerate(graph.nodes())}

    # Compute degree for sizing
    degrees = dict(graph.degree())
    max_deg = max(degrees.values()) if degrees else 1

    # Compute betweenness for coloring
    try:
        n = graph.number_of_nodes()
        if n > 200:
            bc = nx.betweenness_centrality(graph, k=min(50, n), normalized=True)
        else:
            bc = nx.betweenness_centrality(graph, normalized=True)
    except Exception:
        bc = {n: 0.0 for n in graph.nodes()}

    vis_nodes = []
    for node in graph.nodes():
        idx = node_to_idx[node]
        deg = degrees.get(node, 0)
        centrality = bc.get(node, 0.0)

        # Node label — use function name if available, else hex address
        if isinstance(node, int):
            label = hex(node)
        else:
            label = str(node)
            if len(label) > 30:
                label = label[:27] + "..."

        # Size based on degree
        size = max(5, min(40, 5 + (deg / max(max_deg, 1)) * 35))

        vis_nodes.append({
            "id": idx,
            "label": label,
            "size": round(size, 1),
            "degree": deg,
            "centrality": round(centrality, 4),
        })

    vis_edges = []
    for src, dst in graph.edges():
        if src in node_to_idx and dst in node_to_idx:
            vis_edges.append({
                "from": node_to_idx[src],
                "to": node_to_idx[dst],
            })

    return {
        "nodes": vis_nodes,
        "edges": vis_edges,
        "total_nodes": graph.number_of_nodes(),
        "total_edges": graph.number_of_edges(),
        "subsampled": len(nodes_list) > max_nodes,
    }


# ──────────────────────────────────────
# Routes
# ──────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the main frontend HTML page."""
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(index_path, media_type="text/html")


@app.get("/style.css")
async def serve_css():
    """Serve the CSS file."""
    css_path = FRONTEND_DIR / "style.css"
    if not css_path.exists():
        raise HTTPException(status_code=404, detail="CSS not found")
    return FileResponse(css_path, media_type="text/css")


@app.get("/app.js")
async def serve_js():
    """Serve the JavaScript file."""
    js_path = FRONTEND_DIR / "app.js"
    if not js_path.exists():
        raise HTTPException(status_code=404, detail="JS not found")
    return FileResponse(js_path, media_type="application/javascript")


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0",
        "project": "Static Malware Binary Analysis — Web Prototype",
    }


@app.get("/api/models")
async def list_models():
    """List available model configurations and their performance."""
    return {
        "available_models": [
            {
                "name": "XGBoost",
                "graph_type": "radare2_cfg",
                "accuracy": 0.9594,
                "f1_macro": 0.9414,
                "status": "best_baseline",
            },
            {
                "name": "Random Forest",
                "graph_type": "radare2_cfg",
                "accuracy": 0.9544,
                "f1_macro": 0.9358,
                "status": "available",
            },
            {
                "name": "GCN",
                "graph_type": "ghidra_fcg",
                "accuracy": 0.8741,
                "f1_macro": None,
                "status": "best_gnn",
            },
        ],
        "families": FAMILY_NAMES,
        "family_descriptions": FAMILY_DESCRIPTIONS,
        "decompiler": "Radare2 (fastest, 0% failure rate)",
    }


@app.post("/api/analyze")
async def analyze_binary(
    file: UploadFile = File(...),
    decompiler: str = Form("radare2"),
    graph_type: str = Form("cfg"),
    model: str = Form("xgboost"),
):
    """
    Main analysis endpoint.

    Accepts a PE binary (.exe/.dll), runs the full pipeline:
    1. Validate file
    2. Save to sandbox
    3. Extract FCG graph via Radare2
    4. Extract topological + spectral features
    5. Classify with best model
    6. Return results + graph data for visualization

    Returns JSON with classification, features, and graph visualization data.
    """
    analysis_id = str(uuid.uuid4())[:8]
    start_time = datetime.now()

    logger.info(f"[{analysis_id}] Analysis request: {file.filename} ({file.size} bytes)")

    # Validate config options
    decompiler = decompiler if decompiler in ("angr", "ghidra", "radare2") else "radare2"
    graph_type = graph_type if graph_type in ("cfg", "fcg") else "cfg"
    model = model if model in ("xgboost", "random_forest", "svm") else "xgboost"

    logger.info(f"[{analysis_id}] Config: decompiler={decompiler}, graph={graph_type}, model={model}")

    # ── Step 1: Validate ──
    _validate_file(file.filename, file.size or 0)

    # ── Step 2: Save to sandbox ──
    _ensure_sandbox()
    safe_name = f"{analysis_id}_{Path(file.filename).name}"
    sandbox_path = SANDBOX_DIR / safe_name

    try:
        content = await file.read()
        with open(sandbox_path, "wb") as f:
            f.write(content)

        file_hash = hashlib.sha256(content).hexdigest()
        file_size = len(content)

        logger.info(f"[{analysis_id}] File saved: {safe_name} ({file_size} bytes, SHA256: {file_hash[:16]}...)")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    # ── Step 3: Extract graphs (FCG + CFG) ──
    results = {
        "analysis_id": analysis_id,
        "filename": file.filename,
        "file_size": file_size,
        "sha256": file_hash,
        "timestamp": start_time.isoformat(),
        "status": "processing",
        "decompiler": decompiler.capitalize(),
        "graph_type": graph_type.upper(),
        "model_name": model,
    }

    # Extract the user-selected graph type with the user-selected decompiler
    primary_graph = None
    graph_data = None
    graph_stats = {}

    try:
        logger.info(f"[{analysis_id}] Extracting {graph_type.upper()} with {decompiler}...")
        primary_graph = _extract_graph(str(sandbox_path), graph_type=graph_type, decompiler=decompiler)

        if primary_graph is not None:
            graph_stats[graph_type] = {
                "nodes": primary_graph.number_of_nodes(),
                "edges": primary_graph.number_of_edges(),
            }
            graph_data = _graph_to_vis_data(primary_graph)
            logger.info(f"[{analysis_id}] {graph_type.upper()}: {primary_graph.number_of_nodes()} nodes, "
                       f"{primary_graph.number_of_edges()} edges")
        else:
            logger.warning(f"[{analysis_id}] {graph_type.upper()} extraction returned None")

    except Exception as e:
        logger.error(f"[{analysis_id}] {graph_type.upper()} extraction failed: {e}")

    analysis_graph = primary_graph

    if analysis_graph is None:
        # ── No graph could be extracted ──
        results.update({
            "status": "error",
            "error": "Could not extract any graph from the binary. "
                     "The file may be packed, corrupted, or not a valid PE executable.",
            "graph_stats": {},
            "classification": None,
            "features": None,
            "graph_visualization": {"nodes": [], "edges": []},
        })
        _cleanup_sandbox(sandbox_path)
        elapsed = (datetime.now() - start_time).total_seconds()
        results["elapsed_seconds"] = round(elapsed, 2)
        return JSONResponse(content=results)

    # ── Step 4: Extract features ──
    features = None
    try:
        logger.info(f"[{analysis_id}] Extracting features...")
        features = _extract_features(analysis_graph)
        logger.info(f"[{analysis_id}] Extracted {len(features)} features")
    except Exception as e:
        logger.error(f"[{analysis_id}] Feature extraction failed: {e}")

    # ── Step 5: Classify ──
    classification = None
    if features:
        try:
            logger.info(f"[{analysis_id}] Classifying...")
            classification = _classify_features(features)
            logger.info(f"[{analysis_id}] Prediction: {classification['predicted_class']} "
                       f"({classification['confidence']:.2%})")
        except Exception as e:
            logger.error(f"[{analysis_id}] Classification failed: {e}")

    # ── Step 6: Build response ──
    elapsed = (datetime.now() - start_time).total_seconds()

    # Clean feature values for JSON serialization
    clean_features = {}
    if features:
        import math
        for k, v in features.items():
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                clean_features[k] = 0.0
            else:
                clean_features[k] = v

    if classification:
        classification["family_description"] = FAMILY_DESCRIPTIONS.get(
            classification["predicted_class"], ""
        )

    results.update({
        "status": "complete",
        "elapsed_seconds": round(elapsed, 2),
        "graph_stats": graph_stats,
        "features": clean_features,
        "classification": classification,
        "graph_visualization": graph_data or {"nodes": [], "edges": []},
    })

    # Cleanup sandbox file
    _cleanup_sandbox(sandbox_path)

    logger.info(f"[{analysis_id}] Analysis complete in {elapsed:.2f}s")
    return JSONResponse(content=results)


def _cleanup_sandbox(filepath: Path):
    """Remove sandbox file after analysis."""
    try:
        if filepath.exists():
            filepath.unlink()
    except Exception as e:
        logger.warning(f"Failed to cleanup {filepath}: {e}")


# ── Mount static assets (if any) ──
if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR)), name="assets")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
