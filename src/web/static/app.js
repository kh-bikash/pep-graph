/**
 * PEP-Graph Frontend Application
 * Interactive D3 Graph Explorer, Evolution Timeline & Pre-RFC Dossier Analyzer
 */

// Application State
const state = {
    currentView: 'explorer',
    graphData: null,
    timelineData: null,
    selectedNode: null
};

// Colors mapping matching CSS and entity types
const typeColors = {
    'proposal': '#3B82F6',
    'mechanism': '#10B981',
    'invariant': '#F59E0B',
    'objection': '#EF4444',
    'rejected_alternative': '#8B5CF6',
    'tradeoff': '#EC4899',
    'Proposal': '#3B82F6',
    'Mechanism': '#10B981',
    'Invariant': '#F59E0B',
    'Objection': '#EF4444',
    'RejectedAlternative': '#8B5CF6',
    'TradeOff': '#EC4899'
};

// DOM Elements
const elements = {
    tabs: document.querySelectorAll('.tab-btn'),
    views: document.querySelectorAll('.view-section'),
    stats: {
        peps: document.getElementById('stat-peps'),
        relations: document.getElementById('stat-relations'),
        entities: document.getElementById('stat-entities')
    },
    explorer: {
        container: document.getElementById('graph-container'),
        tooltip: document.getElementById('graph-tooltip'),
        filters: document.querySelectorAll('#entity-filters input'),
        detailsPanel: document.getElementById('node-details'),
        detailEmpty: document.querySelector('.details-empty'),
        detailContent: document.querySelector('.details-content'),
        detailTitle: document.getElementById('detail-title'),
        detailType: document.getElementById('detail-type'),
        detailDesc: document.getElementById('detail-description'),
        detailProps: document.getElementById('detail-props')
    },
    analyzer: {
        input: document.getElementById('idea-input'),
        btn: document.getElementById('analyze-btn'),
        btnText: document.querySelector('.btn-text'),
        btnLoader: document.querySelector('.btn-loader'),
        prompts: document.querySelectorAll('.prompt-btn'),
        results: document.getElementById('analyzer-results'),
        resultsEmpty: document.querySelector('.results-empty'),
        dossier: document.querySelector('.dossier-content')
    }
};

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initAnalyzer();
    
    // Load initial data
    fetchStats();
    loadGraphData();
});

// --- Navigation ---

function initNavigation() {
    elements.tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const viewName = tab.dataset.view;
            switchView(viewName);
        });
    });
}

function switchView(viewName) {
    if (state.currentView === viewName) return;
    
    // Update tabs
    elements.tabs.forEach(t => t.classList.remove('active'));
    const targetTab = document.querySelector(`.tab-btn[data-view="${viewName}"]`);
    if (targetTab) targetTab.classList.add('active');
    
    // Update views
    elements.views.forEach(v => v.classList.remove('active'));
    const targetView = document.getElementById(`view-${viewName}`);
    if (targetView) targetView.classList.add('active');
    
    state.currentView = viewName;
    
    // Trigger view-specific logic if needed
    if (viewName === 'timeline' && !state.timelineData) {
        loadTimelineData();
    }
}

// --- API Calls ---

async function fetchStats() {
    try {
        const res = await fetch('/api/stats');
        if (!res.ok) throw new Error('Failed to fetch stats');
        const data = await res.json();
        
        if (elements.stats.peps) {
            elements.stats.peps.textContent = data.pep_count || (data.entity_type_counts && data.entity_type_counts.proposal) || 16;
        }
        if (elements.stats.relations) {
            elements.stats.relations.textContent = data.relationship_count || data.edge_count || 149;
        }
        if (elements.stats.entities) {
            elements.stats.entities.textContent = data.entity_count || data.node_count || 106;
        }
    } catch (err) {
        console.error('Stats error:', err);
    }
}

async function loadGraphData() {
    try {
        const res = await fetch('/api/graph');
        if (!res.ok) throw new Error('Failed to fetch graph data');
        const data = await res.json();
        state.graphData = data;
        renderGraph();
    } catch (err) {
        console.error('Graph error:', err);
        showToast('Error loading knowledge graph', 'error');
    }
}

async function loadTimelineData() {
    try {
        const res = await fetch('/api/timeline');
        if (!res.ok) throw new Error('Failed to fetch timeline data');
        const data = await res.json();
        state.timelineData = data;
        renderTimeline();
    } catch (err) {
        console.error('Timeline error:', err);
        showToast('Error loading timeline', 'error');
    }
}

// --- Knowledge Explorer (D3 Graph) ---

let simulation, svg, g, link, node, label;

function normalizeType(t) {
    if (!t) return 'unknown';
    const s = String(t).toLowerCase().replace(/[^a-z0-9_]/g, '');
    if (s === 'proposal' || s === 'proposals') return 'proposal';
    if (s === 'mechanism' || s === 'mechanisms') return 'mechanism';
    if (s === 'invariant' || s === 'invariants') return 'invariant';
    if (s === 'objection' || s === 'objections') return 'objection';
    if (s.includes('rejected')) return 'rejected_alternative';
    if (s.includes('tradeoff')) return 'tradeoff';
    return s;
}

function renderGraph() {
    if (!state.graphData || !state.graphData.nodes) return;
    
    const container = elements.explorer.container;
    if (!container) return;
    
    const width = container.clientWidth || 800;
    const height = container.clientHeight || 600;
    
    container.innerHTML = '';
    
    svg = d3.select(container).append('svg')
        .attr('width', '100%')
        .attr('height', '100%')
        .attr('viewBox', [0, 0, width, height]);
        
    // Arrow markers
    svg.append('defs').append('marker')
        .attr('id', 'arrow')
        .attr('viewBox', '0 -5 10 10')
        .attr('refX', 22)
        .attr('refY', 0)
        .attr('markerWidth', 6)
        .attr('markerHeight', 6)
        .attr('orient', 'auto')
        .append('path')
        .attr('fill', '#64748B')
        .attr('d', 'M0,-5L10,0L0,5');

    g = svg.append('g');
    
    // Zoom behavior
    const zoom = d3.zoom()
        .scaleExtent([0.1, 4])
        .on('zoom', (e) => g.attr('transform', e.transform));
    svg.call(zoom);
    
    updateGraph();
    
    // Filter listeners
    elements.explorer.filters.forEach(checkbox => {
        checkbox.addEventListener('change', updateGraph);
    });
}

function getActiveFilters() {
    return Array.from(elements.explorer.filters)
        .filter(cb => cb.checked)
        .map(cb => normalizeType(cb.value));
}

function updateGraph() {
    if (!state.graphData || !state.graphData.nodes) return;

    const activeTypes = new Set(getActiveFilters());
    const rawEdges = state.graphData.edges || state.graphData.links || [];
    
    const filteredNodes = state.graphData.nodes.filter(n => activeTypes.has(normalizeType(n.type)));
    const nodeIds = new Set(filteredNodes.map(n => n.id));
    
    const filteredLinks = rawEdges
        .map(e => ({
            source: typeof e.source === 'object' ? e.source.id : (e.source_id || e.source),
            target: typeof e.target === 'object' ? e.target.id : (e.target_id || e.target),
            relation: e.relation,
            metadata: e.metadata || {}
        }))
        .filter(e => nodeIds.has(e.source) && nodeIds.has(e.target));
    
    // Re-initialize forces
    if (simulation) simulation.stop();
    
    const container = elements.explorer.container;
    const width = container.clientWidth || 800;
    const height = container.clientHeight || 600;
    
    simulation = d3.forceSimulation(filteredNodes)
        .force('link', d3.forceLink(filteredLinks).id(d => d.id).distance(90))
        .force('charge', d3.forceManyBody().strength(-240))
        .force('center', d3.forceCenter(width / 2, height / 2))
        .force('collide', d3.forceCollide().radius(d => Math.sqrt(d.connections || 1) * 3 + 12));

    // Clear previous elements
    g.selectAll('*').remove();
    
    // Links
    link = g.append('g')
        .attr('stroke', '#475569')
        .attr('stroke-opacity', 0.6)
        .selectAll('line')
        .data(filteredLinks)
        .join('line')
        .attr('stroke-width', 1.5)
        .attr('marker-end', 'url(#arrow)');

    // Nodes
    node = g.append('g')
        .selectAll('circle')
        .data(filteredNodes)
        .join('circle')
        .attr('r', d => {
            const baseRadius = (d.type === 'proposal' || d.type === 'Proposal') ? 9 : 6;
            return baseRadius + Math.min(8, Math.sqrt(d.connections || 1) * 2);
        })
        .attr('fill', d => typeColors[normalizeType(d.type)] || '#3B82F6')
        .attr('stroke', '#0F172A')
        .attr('stroke-width', 2)
        .call(drag(simulation))
        .on('click', handleNodeClick)
        .on('mouseover', handleNodeHover)
        .on('mouseout', handleNodeOut);

    // Labels for prominent nodes (Proposals & Invariants)
    label = g.append('g')
        .selectAll('text')
        .data(filteredNodes.filter(d => ['proposal', 'invariant'].includes(normalizeType(d.type))))
        .join('text')
        .attr('font-size', '10px')
        .attr('fill', '#94A3B8')
        .attr('dx', 12)
        .attr('dy', 4)
        .text(d => d.title ? `PEP ${d.pep_number}` : (d.name || d.id));
        
    simulation.on('tick', () => {
        link
            .attr('x1', d => d.source.x)
            .attr('y1', d => d.source.y)
            .attr('x2', d => d.target.x)
            .attr('y2', d => d.target.y);

        node
            .attr('cx', d => d.x)
            .attr('cy', d => d.y);

        label
            .attr('x', d => d.x)
            .attr('y', d => d.y);
    });
}

function drag(simulation) {
    function dragstarted(event) {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        event.subject.fx = event.subject.x;
        event.subject.fy = event.subject.y;
    }
    
    function dragged(event) {
        event.subject.fx = event.x;
        event.subject.fy = event.y;
    }
    
    function dragended(event) {
        if (!event.active) simulation.alphaTarget(0);
        event.subject.fx = null;
        event.subject.fy = null;
    }
    
    return d3.drag()
        .on('start', dragstarted)
        .on('drag', dragged)
        .on('end', dragended);
}

function handleNodeHover(event, d) {
    const tooltip = elements.explorer.tooltip;
    if (!tooltip) return;
    
    const displayName = d.title ? `PEP ${d.pep_number}: ${d.title}` : (d.name || d.id);
    const color = typeColors[normalizeType(d.type)] || '#fff';
    
    tooltip.innerHTML = `<strong>${displayName}</strong><br><span style="color:${color};text-transform:capitalize">${normalizeType(d.type).replace('_', ' ')}</span>`;
    tooltip.style.left = (event.pageX + 12) + 'px';
    tooltip.style.top = (event.pageY + 12) + 'px';
    tooltip.classList.remove('hidden');
    
    // Highlight edges and connected nodes
    link.style('stroke', l => (l.source.id === d.id || l.target.id === d.id ? '#F1F5F9' : '#334155'))
        .style('stroke-opacity', l => (l.source.id === d.id || l.target.id === d.id ? 1 : 0.15));
    node.style('opacity', n => (n.id === d.id || isConnected(d, n) ? 1 : 0.25));
}

function isConnected(a, b) {
    if (!link) return false;
    return link.data().some(l => 
        (l.source.id === a.id && l.target.id === b.id) ||
        (l.source.id === b.id && l.target.id === a.id)
    );
}

function handleNodeOut() {
    if (elements.explorer.tooltip) {
        elements.explorer.tooltip.classList.add('hidden');
    }
    if (link) link.style('stroke', '#475569').style('stroke-opacity', 0.6);
    if (node) node.style('opacity', 1);
}

function handleNodeClick(event, d) {
    state.selectedNode = d;
    updateDetailsPanel(d);
}

function updateDetailsPanel(d) {
    elements.explorer.detailEmpty.classList.add('hidden');
    elements.explorer.detailContent.classList.remove('hidden');
    
    const normType = normalizeType(d.type);
    const color = typeColors[normType] || '#3B82F6';
    
    elements.explorer.detailTitle.textContent = d.title ? `PEP ${d.pep_number}: ${d.title}` : (d.name || d.id);
    elements.explorer.detailType.textContent = normType.replace('_', ' ');
    elements.explorer.detailType.className = 'badge';
    elements.explorer.detailType.style.backgroundColor = `${color}20`;
    elements.explorer.detailType.style.color = color;
    elements.explorer.detailType.style.border = `1px solid ${color}`;
    
    elements.explorer.detailDesc.textContent = d.description || d.abstract || d.rationale || 'No description available.';
    
    const excludedKeys = ['id', 'name', 'type', 'title', 'description', 'abstract', 'rationale', 'index', 'x', 'y', 'vx', 'vy', 'fx', 'fy', 'connections'];
    const propsHtml = Object.entries(d).map(([key, val]) => {
        if (excludedKeys.includes(key)) return '';
        if (val == null || val === '' || (Array.isArray(val) && val.length === 0)) return '';
        const displayVal = Array.isArray(val) ? val.join(', ') : (typeof val === 'object' ? JSON.stringify(val) : val);
        return `<li><strong>${key.replace(/_/g, ' ')}</strong> ${displayVal}</li>`;
    }).join('');
    
    elements.explorer.detailProps.innerHTML = propsHtml || '<li>No additional properties</li>';
}

// --- Evolution Timeline ---

function renderTimeline() {
    if (!state.timelineData) return;
    const track = document.getElementById('timeline-track');
    const bands = document.getElementById('era-bands');
    if (!track) return;
    
    track.innerHTML = '';
    if (bands) bands.innerHTML = '';
    
    const eras = state.timelineData.eras || [];
    
    eras.forEach(era => {
        // Era band
        if (bands) {
            const bandEl = document.createElement('div');
            bandEl.className = 'era-band';
            bandEl.style.flex = `${Math.max(1, era.peps.length)}`;
            bandEl.innerHTML = `<span class="era-label">${era.label}</span>`;
            bands.appendChild(bandEl);
        }
        
        // PEP Cards in Era
        era.peps.forEach(pep => {
            const yearGroup = document.createElement('div');
            yearGroup.className = 'timeline-year-group';
            
            const card = document.createElement('div');
            card.className = 'timeline-card';
            card.innerHTML = `
                <span class="year-label">${pep.year}</span>
                <h4>PEP ${pep.pep_number}</h4>
                <p title="${pep.title}">${pep.title}</p>
                <div style="margin-top:0.4rem;font-size:0.75rem;color:var(--color-primary)">
                    ${(pep.mechanisms && pep.mechanisms.length) ? pep.mechanisms.slice(0, 2).join(', ') : pep.status}
                </div>
            `;
            
            card.addEventListener('click', () => {
                // Switch to explorer and focus node
                switchView('explorer');
                const targetNode = state.graphData && state.graphData.nodes.find(n => n.pep_number === pep.pep_number);
                if (targetNode) {
                    updateDetailsPanel(targetNode);
                }
            });
            
            yearGroup.appendChild(card);
            track.appendChild(yearGroup);
        });
    });
}

// --- Idea Analyzer ---

function initAnalyzer() {
    elements.analyzer.prompts.forEach(btn => {
        btn.addEventListener('click', () => {
            elements.analyzer.input.value = btn.dataset.prompt;
        });
    });
    
    elements.analyzer.btn.addEventListener('click', analyzeIdea);
}

async function analyzeIdea() {
    const text = elements.analyzer.input.value.trim();
    if (!text) {
        showToast('Please enter an idea to analyze', 'error');
        return;
    }
    
    // UI Loading state
    elements.analyzer.btnText.classList.add('hidden');
    elements.analyzer.btnLoader.classList.remove('hidden');
    elements.analyzer.btn.disabled = true;
    
    try {
        const res = await fetch('/api/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ input_text: text })
        });
        
        if (!res.ok) throw new Error('Analysis failed');
        const dossier = await res.json();
        renderDossier(dossier);
    } catch (err) {
        console.error(err);
        showToast('Failed to analyze idea. See console.', 'error');
    } finally {
        elements.analyzer.btnText.classList.remove('hidden');
        elements.analyzer.btnLoader.classList.add('hidden');
        elements.analyzer.btn.disabled = false;
    }
}

function renderDossier(data) {
    elements.analyzer.resultsEmpty.classList.add('hidden');
    const container = elements.analyzer.dossier;
    container.classList.remove('hidden');
    
    const assessment = (data.feasibility_assessment || data.feasibility || 'ASSESSED').toUpperCase();
    let badgeClass = 'badge-novel';
    if (assessment.includes('REJECTED')) badgeClass = 'badge-rejected';
    else if (assessment.includes('INVARIANT')) badgeClass = 'badge-invariant';
    else if (assessment.includes('PRECEDENT')) badgeClass = 'badge-mechanism';
    
    let html = `
        <div class="dossier-header">
            <div>
                <h3 style="font-size:1.25rem">Pre-RFC Impact Dossier</h3>
                <p class="text-secondary" style="font-size:0.875rem">Feasibility & Historical Precedent Analysis</p>
            </div>
            <span class="badge ${badgeClass}" style="font-size:0.85rem;padding:0.35rem 0.75rem">${assessment}</span>
        </div>
    `;
    
    // Helper to create collapsible accordion cards
    const createSection = (title, content, isOpen = true) => `
        <div class="accordion ${isOpen ? 'open' : ''}">
            <div class="accordion-header" onclick="this.parentElement.classList.toggle('open')">
                <span>${title}</span>
                <span class="accordion-icon">▼</span>
            </div>
            <div class="accordion-content">${content}</div>
        </div>
    `;
    
    // Matched Concepts
    if (data.matched_concepts && data.matched_concepts.length) {
        const conceptsHtml = `<div style="display:flex;flex-wrap:wrap;gap:0.5rem">` + 
            data.matched_concepts.map(c => `<span class="badge" style="background:var(--bg-elevated);color:var(--text-primary);border:1px solid rgba(255,255,255,0.1)">${c}</span>`).join('') +
            `</div>`;
        html += createSection('Matched Knowledge Concepts', conceptsHtml, true);
    }
    
    // Related PEPs
    if (data.related_peps && data.related_peps.length) {
        const pepsHtml = data.related_peps.map(p => {
            const pepNum = p.pep_number || p.number;
            const score = Math.round((p.relevance_score || 0) * 100);
            return `
                <div class="rel-card">
                    <div class="rel-header">
                        <strong>PEP ${pepNum} — ${p.title || ''}</strong>
                        <span style="font-family:var(--font-mono);font-size:0.85rem;color:var(--color-primary)">Score: ${score}%</span>
                    </div>
                    <div class="text-secondary" style="font-size:0.875rem;margin-bottom:0.25rem">${p.relationship || p.reasoning || ''}</div>
                    <div class="score-bar-bg">
                        <div class="score-bar" style="width: ${score}%"></div>
                    </div>
                </div>
            `;
        }).join('');
        html += createSection('Related Historical PEPs', pepsHtml, true);
    }
    
    // Invariant Tensions
    const tensions = data.invariant_tensions || data.tensions || [];
    if (tensions.length) {
        const tensionsHtml = tensions.map(t => {
            const sev = (t.severity || 'medium').toLowerCase();
            return `
                <div class="tension-card severity-${sev}">
                    <div style="display:flex;justify-content:space-between">
                        <strong>${t.invariant_name}</strong>
                        <span class="badge" style="text-transform:uppercase;font-size:0.75rem">${sev} tension</span>
                    </div>
                    <p class="text-secondary" style="font-size:0.875rem; margin-top:0.4rem">${t.tension_description || t.description || ''}</p>
                    ${(t.historical_examples && t.historical_examples.length) ? `<div style="font-size:0.75rem;color:var(--text-secondary);margin-top:0.25rem">Historical PEPs: ${t.historical_examples.map(e => 'PEP ' + e).join(', ')}</div>` : ''}
                </div>
            `;
        }).join('');
        html += createSection('Design Invariant Tensions', tensionsHtml, true);
    }
    
    // Past Objections
    if (data.past_objections && data.past_objections.length) {
        const objectionsHtml = data.past_objections.map(o => `
            <div class="obj-card" style="border-left: 3px solid var(--color-warning)">
                <div style="display:flex;justify-content:space-between;margin-bottom:0.35rem">
                    <strong>PEP ${o.source_pep} Objection</strong>
                    <span class="badge" style="background:rgba(245,158,11,0.15);color:var(--color-warning)">${o.resolution || 'historical'}</span>
                </div>
                <p style="font-size:0.875rem;color:var(--text-secondary)">${o.description}</p>
                ${o.relevance ? `<div style="font-size:0.75rem;color:var(--color-primary);margin-top:0.35rem">Relevance: ${o.relevance}</div>` : ''}
            </div>
        `).join('');
        html += createSection('Historical Objections to Consider', objectionsHtml, false);
    }
    
    // Rejected Precedents
    if (data.rejected_precedents && data.rejected_precedents.length) {
        const precedentsHtml = data.rejected_precedents.map(r => `
            <div class="obj-card" style="border-left: 3px solid var(--color-danger)">
                <div style="display:flex;justify-content:space-between;margin-bottom:0.35rem">
                    <strong>PEP ${r.source_pep} Rejected Idea</strong>
                    <span class="badge" style="background:rgba(239,68,68,0.15);color:var(--color-danger)">Rejected</span>
                </div>
                <p style="font-size:0.875rem;color:var(--text-secondary)"><strong>Description:</strong> ${r.description}</p>
                ${r.reason ? `<p style="font-size:0.85rem;color:var(--text-secondary);margin-top:0.25rem"><strong>Reason:</strong> ${r.reason}</p>` : ''}
            </div>
        `).join('');
        html += createSection('Rejected Precedents', precedentsHtml, false);
    }
    
    // Must Address Checklist
    if (data.must_address && data.must_address.length) {
        const listHtml = `<ul class="checklist">` + 
            data.must_address.map(item => `<li>${item}</li>`).join('') + 
            `</ul>`;
        html += createSection('Must-Address Checklist Before Proposing', listHtml, true);
    }
    
    // Suggested Reading
    if (data.suggested_reading && data.suggested_reading.length) {
        const readingHtml = `<ul style="list-style:disc;padding-left:1.5rem;font-size:0.875rem;color:var(--text-secondary)">` +
            data.suggested_reading.map(r => `<li style="margin-bottom:0.35rem">${r}</li>`).join('') +
            `</ul>`;
        html += createSection('Suggested Reading', readingHtml, true);
    }
    
    container.innerHTML = html;
}

// --- Utilities ---

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    
    if (type === 'error') toast.style.borderLeftColor = 'var(--color-danger)';
    
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}
