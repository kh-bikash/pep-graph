"""
Flask web application — API layer for PEP-Graph.

Serves the static frontend and exposes REST endpoints for:
- Graph data retrieval
- Timeline data
- New idea analysis (the core reasoning endpoint)
- PEP detail queries
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

# Ensure project root is on the path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.graph.knowledge_graph import KnowledgeGraph
from src.graph.schema import Proposal, RelationType
from src.reasoning.dossier_generator import DossierGenerator

# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app(graph: KnowledgeGraph | None = None) -> Flask:
    """Create and configure the Flask application.

    Parameters
    ----------
    graph : KnowledgeGraph, optional
        A pre-built knowledge graph.  If *None* the app attempts to load
        from ``data/knowledge_state.json``.
    """
    static_dir = Path(__file__).parent / "static"
    app = Flask(__name__, static_folder=str(static_dir), static_url_path="/static")

    # Load or reuse the knowledge graph --------------------------------
    if graph is None:
        state_path = PROJECT_ROOT / "data" / "knowledge_state.json"
        if state_path.exists():
            graph = KnowledgeGraph.load(str(state_path))
            print(f"[PEP-Graph] Loaded knowledge graph from {state_path}")
        else:
            print(f"[PEP-Graph] WARNING — {state_path} not found. "
                  "Run `python cli.py build` first.")
            graph = KnowledgeGraph()

    dossier_gen = DossierGenerator(graph)

    # ------------------------------------------------------------------
    # Static frontend
    # ------------------------------------------------------------------

    @app.route("/")
    def index():
        return send_from_directory(str(static_dir), "index.html")

    # ------------------------------------------------------------------
    # API endpoints
    # ------------------------------------------------------------------

    @app.route("/api/graph")
    def api_graph():
        """Return the full knowledge graph for D3.js visualization."""
        data = graph.serialize()
        # Reshape for D3: nodes list + links list
        nodes = []
        for n in data["nodes"]:
            node = {
                "id": n["id"],
                "type": n["type"],
                **n["properties"],
            }
            # Count connections for sizing
            outgoing = len(graph.get_neighbors(n["id"], direction="outgoing"))
            incoming = len(graph.get_neighbors(n["id"], direction="incoming"))
            node["connections"] = outgoing + incoming
            nodes.append(node)

        links = []
        for e in data["edges"]:
            links.append({
                "source": e["source_id"],
                "target": e["target_id"],
                "relation": e["relation"],
                "metadata": e.get("metadata", {}),
            })

        return jsonify({"nodes": nodes, "links": links, "edges": links})

    @app.route("/api/stats")
    def api_stats():
        """Return graph statistics."""
        s = graph.stats()
        s["pep_count"] = s.get("entity_type_counts", {}).get("proposal", 0)
        s["entity_count"] = s.get("node_count", len(graph.nodes))
        s["relationship_count"] = s.get("edge_count", len(graph.edges))
        return jsonify(s)

    @app.route("/api/pep/<int:pep_number>")
    def api_pep(pep_number: int):
        """Return details for a single PEP and its relationships."""
        pep_id = f"pep_{pep_number}"
        node = graph.get_node(pep_id)
        if node is None:
            return jsonify({"error": f"PEP {pep_number} not found"}), 404

        # Gather all relationships
        outgoing = graph.get_neighbors(pep_id, direction="outgoing")
        incoming = graph.get_neighbors(pep_id, direction="incoming")

        relationships = []
        for neighbor_id, edge in outgoing:
            neighbor = graph.get_node(neighbor_id)
            relationships.append({
                "direction": "outgoing",
                "relation": edge.relation.value,
                "target_id": neighbor_id,
                "target_type": neighbor.entity_type if neighbor else "unknown",
                "target_name": _node_display_name(neighbor),
                "metadata": edge.metadata,
            })
        for neighbor_id, edge in incoming:
            neighbor = graph.get_node(neighbor_id)
            relationships.append({
                "direction": "incoming",
                "relation": edge.relation.value,
                "source_id": neighbor_id,
                "source_type": neighbor.entity_type if neighbor else "unknown",
                "source_name": _node_display_name(neighbor),
                "metadata": edge.metadata,
            })

        from dataclasses import asdict
        return jsonify({
            "pep": {
                "id": pep_id,
                "type": "proposal",
                **asdict(node),
            },
            "relationships": relationships,
        })

    @app.route("/api/timeline")
    def api_timeline():
        """Return chronological timeline data grouped by era."""
        proposals = graph.get_nodes_by_type("proposal")
        proposals.sort(key=lambda p: (p.year, p.pep_number))

        eras = {}
        era_order = [
            "generators", "coroutines", "asyncio",
            "async_native", "structured_concurrency", "free_threading",
        ]
        era_labels = {
            "generators": "Generators",
            "coroutines": "Coroutines",
            "asyncio": "Async IO",
            "async_native": "Native Async",
            "structured_concurrency": "Structured Concurrency",
            "free_threading": "Free Threading",
        }

        for p in proposals:
            era = p.era or "other"
            if era not in eras:
                eras[era] = {
                    "era": era,
                    "label": era_labels.get(era, era.replace("_", " ").title()),
                    "peps": [],
                }
            # Find mechanisms introduced by this PEP
            mechanisms = []
            for neighbor_id, edge in graph.get_neighbors(p.id, direction="outgoing"):
                if edge.relation == RelationType.INTRODUCES:
                    mech = graph.get_node(neighbor_id)
                    if mech:
                        mechanisms.append(mech.name)

            eras[era]["peps"].append({
                "pep_number": p.pep_number,
                "title": p.title,
                "year": p.year,
                "status": p.status,
                "mechanisms": mechanisms,
            })

        # Build connections between PEPs
        connections = []
        evolution_types = {
            RelationType.SUPERSEDES, RelationType.EXTENDS,
            RelationType.OVERCOMES_LIMITATION, RelationType.DEPENDS_ON,
        }
        for edge in graph.edges:
            if edge.relation in evolution_types:
                src = graph.get_node(edge.source_id)
                tgt = graph.get_node(edge.target_id)
                if (src and tgt and
                        getattr(src, "entity_type", "") == "proposal" and
                        getattr(tgt, "entity_type", "") == "proposal"):
                    connections.append({
                        "source": edge.source_id,
                        "target": edge.target_id,
                        "relation": edge.relation.value,
                    })

        ordered_eras = [eras[e] for e in era_order if e in eras]
        # Add any eras not in our predefined order
        for e in eras:
            if e not in era_order:
                ordered_eras.append(eras[e])

        return jsonify({
            "eras": ordered_eras,
            "connections": connections,
        })

    @app.route("/api/analyze", methods=["POST"])
    def api_analyze():
        """Accept a new idea and produce a Pre-RFC Impact Dossier."""
        body = request.get_json(force=True, silent=True) or {}
        input_text = body.get("input_text", "").strip()
        if not input_text:
            return jsonify({"error": "input_text is required"}), 400

        try:
            dossier = dossier_gen.generate(input_text)
            return jsonify(dossier.to_dict())
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    return app


def _node_display_name(node) -> str:
    """Return a human-readable display name for any entity node."""
    if node is None:
        return "Unknown"
    if hasattr(node, "title"):
        return node.title
    if hasattr(node, "name"):
        return node.name
    if hasattr(node, "description"):
        desc = node.description
        return desc[:80] + "..." if len(desc) > 80 else desc
    return str(node.id)


# ---------------------------------------------------------------------------
# Direct run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True, port=5000)
