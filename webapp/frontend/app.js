/**
 * Phase 6 — Malware Static Analysis Web Prototype
 * Frontend Application Logic
 */

const API_BASE = 'http://127.0.0.1:8000';

// ── State ──
let selectedFile = null;
let analysisResults = null;
let graphNetwork = null;

// ── DOM Elements ──
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const filePreview = document.getElementById('filePreview');
const fileName = document.getElementById('fileName');
const fileSize = document.getElementById('fileSize');
const analyzeBtn = document.getElementById('analyzeBtn');
const progressContainer = document.getElementById('progressContainer');
const progressBarFill = document.getElementById('progressBarFill');
const resultsSection = document.getElementById('resultsSection');

// ── Upload Zone Events ──
uploadZone.addEventListener('click', () => fileInput.click());

uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('dragover');
});

uploadZone.addEventListener('dragleave', () => {
    uploadZone.classList.remove('dragover');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) handleFileSelect(files[0]);
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) handleFileSelect(e.target.files[0]);
});

function handleFileSelect(file) {
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!['.exe', '.dll'].includes(ext)) {
        showError('Invalid file type. Only .exe and .dll files are supported.');
        return;
    }
    if (file.size > 50 * 1024 * 1024) {
        showError('File too large. Maximum size is 50 MB.');
        return;
    }
    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatBytes(file.size);
    filePreview.classList.add('visible');
    analyzeBtn.disabled = false;
    resultsSection.classList.remove('visible');
}

function removeFile() {
    selectedFile = null;
    fileInput.value = '';
    filePreview.classList.remove('visible');
    analyzeBtn.disabled = true;
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

// ── Analysis ──
async function startAnalysis() {
    if (!selectedFile) return;

    analyzeBtn.disabled = true;
    analyzeBtn.classList.add('loading');
    analyzeBtn.innerHTML = '<div class="spinner"></div> Analyzing...';
    progressContainer.classList.add('visible');
    resultsSection.classList.remove('visible');

    // Animate progress steps
    const steps = document.querySelectorAll('.progress-step');
    const durations = [500, 2000, 4000, 6000];
    const fills = [10, 30, 60, 85];

    for (let i = 0; i < steps.length; i++) {
        setTimeout(() => {
            steps.forEach((s, j) => {
                s.classList.remove('active');
                if (j < i) s.classList.add('done');
            });
            steps[i].classList.add('active');
            progressBarFill.style.width = fills[i] + '%';
        }, durations[i]);
    }

    try {
        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('decompiler', document.getElementById('decompilerSelect').value);
        formData.append('graph_type', document.getElementById('graphTypeSelect').value);
        formData.append('model', document.getElementById('modelSelect').value);

        const response = await fetch(API_BASE + '/api/analyze', {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();
        progressBarFill.style.width = '100%';

        steps.forEach(s => { s.classList.remove('active'); s.classList.add('done'); });

        setTimeout(() => {
            if (data.status === 'error') {
                showErrorResult(data);
            } else {
                analysisResults = data;
                renderResults(data);
            }
            progressContainer.classList.remove('visible');
            progressBarFill.style.width = '0%';
            steps.forEach(s => { s.classList.remove('done', 'active'); });
        }, 500);

    } catch (err) {
        showError('Analysis failed: ' + err.message);
        progressContainer.classList.remove('visible');
    } finally {
        analyzeBtn.disabled = false;
        analyzeBtn.classList.remove('loading');
        analyzeBtn.innerHTML = '🔬 Analyze Binary';
    }
}

// ── Render Results ──
function renderResults(data) {
    // Restore normal visibility and remove any previous error banner
    Array.from(resultsSection.children).forEach(c => c.style.display = '');
    const prevError = resultsSection.querySelector('.analysis-error');
    if (prevError) prevError.remove();

    const cls = data.classification;
    const isBenign = cls && cls.predicted_class === 'Benign';
    const verdictClass = isBenign ? 'benign' : 'malware';

    // Verdict banner
    document.getElementById('verdictBanner').className = 'verdict-banner ' + verdictClass;
    document.getElementById('verdictIcon').textContent = isBenign ? '✅' : '🚨';
    document.getElementById('verdictTitle').textContent = cls ? cls.predicted_class : 'Unknown';
    document.getElementById('verdictDesc').textContent = cls ? cls.family_description : '';
    document.getElementById('verdictConfidence').textContent = cls
        ? (cls.confidence * 100).toFixed(1) + '%'
        : 'N/A';

    // Probability bars
    if (cls && cls.probabilities) {
        renderProbBars(cls.probabilities, cls.predicted_class);
    }

    // Stats
    const gs = data.graph_stats || {};
    const fcg = gs.fcg || {};
    const cfg = gs.cfg || {};
    document.getElementById('statNodes').textContent = (fcg.nodes || cfg.nodes || 0).toLocaleString();
    document.getElementById('statEdges').textContent = (fcg.edges || cfg.edges || 0).toLocaleString();
    document.getElementById('statTime').textContent = (data.elapsed_seconds || 0) + 's';
    document.getElementById('statModel').textContent = cls ? cls.model_used.split('(')[0].trim() : 'N/A';

    // File metadata
    document.getElementById('metaFilename').textContent = data.filename || '';
    document.getElementById('metaSize').textContent = formatBytes(data.file_size || 0);
    document.getElementById('metaSha256').textContent = data.sha256 || '';
    document.getElementById('metaTimestamp').textContent = data.timestamp
        ? new Date(data.timestamp).toLocaleString()
        : '';
    document.getElementById('metaDecompiler').textContent = data.decompiler || 'Radare2';

    // Features
    if (data.features) renderFeatures(data.features);

    // Graph visualization
    if (data.graph_visualization) {
        renderGraph(data.graph_visualization, cls ? cls.predicted_class : 'Unknown');
    }

    resultsSection.classList.add('visible');
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderProbBars(probs, predicted) {
    const container = document.getElementById('probBars');
    container.innerHTML = '';

    const sorted = Object.entries(probs).sort((a, b) => b[1] - a[1]);

    sorted.forEach(([name, prob]) => {
        const isBenign = name === 'Benign';
        const isPredicted = name === predicted;
        const pct = (prob * 100).toFixed(1);

        const item = document.createElement('div');
        item.className = 'prob-item';
        item.innerHTML = `
            <span class="prob-label">${name}</span>
            <div class="prob-bar-bg">
                <div class="prob-bar-fill ${isBenign ? 'benign' : 'malware'} ${isPredicted ? 'predicted' : ''}"
                     style="width: 0%"></div>
            </div>
            <span class="prob-value">${pct}%</span>
        `;
        container.appendChild(item);

        // Animate bar
        requestAnimationFrame(() => {
            setTimeout(() => {
                item.querySelector('.prob-bar-fill').style.width = pct + '%';
            }, 100);
        });
    });
}

function renderFeatures(features) {
    const topoFeatures = ['num_nodes', 'num_edges', 'density', 'avg_degree', 'max_degree',
        'clustering_coefficient', 'num_connected_components', 'betweenness_centrality_mean',
        'degree_assortativity', 'num_cycles'];

    const topoBody = document.getElementById('topoFeatureBody');
    const specBody = document.getElementById('specFeatureBody');
    topoBody.innerHTML = '';
    specBody.innerHTML = '';

    Object.entries(features).forEach(([key, val]) => {
        const row = document.createElement('tr');
        const displayVal = typeof val === 'number'
            ? (Number.isInteger(val) ? val.toLocaleString() : val.toFixed(6))
            : val;
        row.innerHTML = `<td>${key}</td><td>${displayVal}</td>`;

        if (topoFeatures.includes(key)) {
            topoBody.appendChild(row);
        } else {
            specBody.appendChild(row);
        }
    });
}

function switchTab(tabName) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    document.getElementById(`tab-${tabName}`).classList.add('active');
}

// ── Graph Visualization (vis.js) ──
function renderGraph(graphData, prediction) {
    const container = document.getElementById('graphCanvas');
    if (!graphData.nodes || graphData.nodes.length === 0) {
        container.innerHTML = '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-muted)">No graph data to display</div>';
        return;
    }

    const isBenign = prediction === 'Benign';
    const baseColor = isBenign ? '#10b981' : '#ef4444';
    const highlightColor = isBenign ? '#34d399' : '#f87171';

    // Create vis.js data
    const nodes = new vis.DataSet(graphData.nodes.map(n => ({
        id: n.id,
        label: n.label,
        size: n.size,
        title: `${n.label}\nDegree: ${n.degree}\nCentrality: ${n.centrality}`,
        color: {
            background: n.centrality > 0.05
                ? highlightColor
                : interpolateColor('#4b5563', baseColor, Math.min(n.degree / 20, 1)),
            border: n.centrality > 0.05 ? '#fff' : 'rgba(255,255,255,0.1)',
            highlight: { background: highlightColor, border: '#fff' },
        },
        borderWidth: n.centrality > 0.05 ? 2 : 1,
        font: { color: '#e2e8f0', size: 8 },
    })));

    const edges = new vis.DataSet(graphData.edges.map((e, i) => ({
        id: i,
        from: e.from,
        to: e.to,
        arrows: 'to',
        color: { color: 'rgba(99,102,241,0.3)', highlight: 'rgba(99,102,241,0.7)' },
        width: 1,
        smooth: { type: 'continuous' },
    })));

    const options = {
        physics: {
            solver: 'forceAtlas2Based',
            forceAtlas2Based: { gravitationalConstant: -30, centralGravity: 0.005, springLength: 80 },
            stabilization: { iterations: 150, fit: true },
        },
        interaction: {
            hover: true,
            tooltipDelay: 100,
            zoomView: true,
            dragView: true,
        },
        nodes: { shape: 'dot', font: { size: 0 } },
        edges: { smooth: { type: 'continuous' } },
    };

    if (graphNetwork) graphNetwork.destroy();
    graphNetwork = new vis.Network(container, { nodes, edges }, options);
}

function interpolateColor(c1, c2, factor) {
    const hex = (c) => {
        c = c.replace('#', '');
        return [parseInt(c.substr(0,2),16), parseInt(c.substr(2,2),16), parseInt(c.substr(4,2),16)];
    };
    const [r1,g1,b1] = hex(c1);
    const [r2,g2,b2] = hex(c2);
    const r = Math.round(r1 + (r2-r1)*factor);
    const g = Math.round(g1 + (g2-g1)*factor);
    const b = Math.round(b1 + (b2-b1)*factor);
    return `rgb(${r},${g},${b})`;
}

function resetGraphZoom() { if (graphNetwork) graphNetwork.fit(); }
function togglePhysics() { if (graphNetwork) { const p = graphNetwork.physics.physicsEnabled; graphNetwork.setOptions({physics:{enabled:!p}}); } }

// ── Error Handling ──
function showError(msg) {
    const el = document.createElement('div');
    el.className = 'error-banner';
    el.innerHTML = `<h3>⚠️ Error</h3><p>${msg}</p>`;
    el.style.position = 'fixed';
    el.style.top = '20px';
    el.style.left = '50%';
    el.style.transform = 'translateX(-50%)';
    el.style.zIndex = '1000';
    el.style.maxWidth = '500px';
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 4000);
}

function showErrorResult(data) {
    // Hide normal result elements
    Array.from(resultsSection.children).forEach(c => c.style.display = 'none');
    
    // Remove any previous error banner
    const prevError = resultsSection.querySelector('.analysis-error');
    if (prevError) prevError.remove();

    // Add new error banner
    const errDiv = document.createElement('div');
    errDiv.className = 'error-banner analysis-error';
    errDiv.innerHTML = `
        <h3>⚠️ Analysis Failed</h3>
        <p>${data.error || 'Unknown error occurred during analysis.'}</p>
    `;
    resultsSection.appendChild(errDiv);
    resultsSection.classList.add('visible');
}

// ── Health check on load ──
fetch(API_BASE + '/api/health')
    .then(r => r.json())
    .then(d => console.log('✅ Backend connected:', d))
    .catch(() => console.warn('⚠️ Backend not reachable'));
