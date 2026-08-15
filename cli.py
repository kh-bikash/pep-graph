#!/usr/bin/env python3
"""
PEP-Graph CLI — Command-line interface for building, exploring,
and querying the Python concurrency evolution knowledge graph.

Usage
-----
  python cli.py build           Build the knowledge graph from PEP data
  python cli.py analyze "..."   Analyze a new language proposal idea
  python cli.py explore 492     Show PEP 492's relationships
  python cli.py timeline        Print the evolution timeline
  python cli.py stats           Print graph statistics
  python cli.py serve           Launch the web interface
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

# Force UTF-8 stdout on Windows
import io
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Ensure project root is importable
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

KNOWLEDGE_STATE_PATH = PROJECT_ROOT / "data" / "knowledge_state.json"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _bold(text: str) -> str:
    return f"\033[1m{text}\033[0m"


def _color(text: str, code: int) -> str:
    return f"\033[{code}m{text}\033[0m"


def _green(t: str) -> str:
    return _color(t, 32)


def _yellow(t: str) -> str:
    return _color(t, 33)


def _red(t: str) -> str:
    return _color(t, 31)


def _cyan(t: str) -> str:
    return _color(t, 36)


def _blue(t: str) -> str:
    return _color(t, 34)


def _load_graph():
    """Load the knowledge graph from disk."""
    from src.graph.knowledge_graph import KnowledgeGraph

    if not KNOWLEDGE_STATE_PATH.exists():
        print(_red("ERROR: Knowledge graph not found at "
                    f"{KNOWLEDGE_STATE_PATH}"))
        print("Run  python cli.py build  first.")
        sys.exit(1)

    return KnowledgeGraph.load(str(KNOWLEDGE_STATE_PATH))


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_build(args: argparse.Namespace) -> None:
    """Build the knowledge graph from PEP data."""
    from src.graph.graph_builder import GraphBuilder

    print(_bold("PEP-Graph — Building Knowledge Graph"))
    print("=" * 50)

    builder = GraphBuilder(cache_dir=str(PROJECT_ROOT / "data" / "raw_peps"))
    graph = builder.build_and_save(
        output_path=str(KNOWLEDGE_STATE_PATH),
    )

    stats = graph.stats()
    print()
    print(_green("[OK] Knowledge graph built successfully!"))
    print(f"  Nodes:  {stats['node_count']}")
    print(f"  Edges:  {stats['edge_count']}")
    print(f"  Saved:  {KNOWLEDGE_STATE_PATH}")

    # Print entity type breakdown
    print()
    print(_bold("Entity breakdown:"))
    for etype, count in sorted(stats.get("entity_type_counts", {}).items()):
        print(f"  {etype:25s} {count}")


def cmd_analyze(args: argparse.Namespace) -> None:
    """Analyze a proposed language idea."""
    from src.reasoning.dossier_generator import DossierGenerator

    input_text = args.idea
    if not input_text:
        print(_red("ERROR: Please provide an idea to analyze."))
        print('Usage: python cli.py analyze "I want to propose ..."')
        sys.exit(1)

    graph = _load_graph()
    generator = DossierGenerator(graph)

    print(_bold("PEP-Graph — Pre-RFC Impact Dossier"))
    print("=" * 60)
    print()
    print(_bold("Proposed Idea:"))
    print(textwrap.fill(input_text, width=60, initial_indent="  ",
                        subsequent_indent="  "))
    print()

    dossier = generator.generate(input_text)

    # Matched Concepts
    print(_bold("Matched Concepts:"))
    if dossier.matched_concepts:
        for concept in dossier.matched_concepts:
            print(f"  • {concept}")
    else:
        print("  (none)")
    print()

    # Feasibility Assessment
    assessment = dossier.feasibility_assessment.upper()
    color_fn = {
        "NOVEL": _green,
        "PRECEDENTED": _cyan,
        "PREVIOUSLY_REJECTED": _red,
        "CONFLICTS_WITH_INVARIANT": _yellow,
    }.get(assessment, str)
    print(_bold("Feasibility Assessment:"), color_fn(assessment))
    print()

    # Related PEPs
    if dossier.related_peps:
        print(_bold("Related PEPs:"))
        for rp in dossier.related_peps:
            score_bar = "█" * int(rp.relevance_score * 20)
            print(f"  PEP {rp.pep_number:>5}  {score_bar:<20s}  "
                  f"{rp.relevance_score:.2f}  {rp.title}")
            print(f"           {_cyan(rp.relationship)}")
        print()

    # Evolution Timeline
    if dossier.evolution_timeline:
        print(_bold("Evolution Timeline:"))
        for entry in dossier.evolution_timeline:
            print(f"  {entry.year}  PEP {entry.pep_number:>5}  "
                  f"{entry.title}")
            print(f"         └─ {entry.significance}")
        print()

    # Invariant Tensions
    if dossier.invariant_tensions:
        print(_bold("[!] Invariant Tensions:"))
        for tension in dossier.invariant_tensions:
            severity_fn = {"high": _red, "medium": _yellow, "low": _green
                           }.get(tension.severity, str)
            print(f"  [{severity_fn(tension.severity.upper())}] "
                  f"{tension.invariant_name}")
            print(f"    {tension.tension_description}")
            if tension.historical_examples:
                examples = ", ".join(f"PEP {e}" for e in
                                     tension.historical_examples)
                print(f"    Historical: {examples}")
        print()

    # Past Objections
    if dossier.past_objections:
        print(_bold("Past Objections:"))
        for obj in dossier.past_objections:
            resolution_fn = {"rejected": _green, "accepted": _red,
                             "mitigated": _yellow}.get(obj.resolution, str)
            print(f"  • [{resolution_fn(obj.resolution)}] "
                  f"(PEP {obj.source_pep})")
            print(f"    {textwrap.fill(obj.description, width=56, subsequent_indent='    ')}")
            print(f"    Relevance: {obj.relevance}")
        print()

    # Rejected Precedents
    if dossier.rejected_precedents:
        print(_bold("[X] Rejected Precedents:"))
        for rp in dossier.rejected_precedents:
            print(f"  • PEP {rp.source_pep}: {rp.description[:80]}")
            print(f"    Reason: {rp.reason[:80]}")
            print(f"    Similarity: {rp.similarity}")
        print()

    # Must Address
    if dossier.must_address:
        print(_bold("[v] Must Address Before Proposing:"))
        for i, item in enumerate(dossier.must_address, 1):
            print(f"  {i}. {textwrap.fill(item, width=56, subsequent_indent='     ')}")
        print()

    # Suggested Reading
    if dossier.suggested_reading:
        print(_bold("[>] Suggested Reading:"))
        for pep_ref in dossier.suggested_reading:
            print(f"  • {pep_ref}")
        print()


def cmd_explore(args: argparse.Namespace) -> None:
    """Show a PEP's relationships in the knowledge graph."""
    graph = _load_graph()
    pep_id = f"pep_{args.pep_number}"
    node = graph.get_node(pep_id)

    if node is None:
        print(_red(f"PEP {args.pep_number} not found in knowledge graph."))
        available = [n.pep_number for n in graph.get_nodes_by_type("proposal")]
        available.sort()
        print(f"Available: {', '.join(str(p) for p in available)}")
        sys.exit(1)

    print(_bold(f"PEP {node.pep_number} — {node.title}"))
    print("=" * 60)
    print(f"  Status:  {node.status}")
    print(f"  Authors: {', '.join(node.authors)}")
    print(f"  Python:  {node.python_version}")
    print(f"  Year:    {node.year}")
    print(f"  Era:     {node.era}")
    if node.abstract:
        print()
        print(_bold("Abstract:"))
        print(textwrap.fill(node.abstract, width=60, initial_indent="  ",
                            subsequent_indent="  "))
    print()

    # Outgoing relationships
    outgoing = graph.get_neighbors(pep_id, direction="outgoing")
    if outgoing:
        print(_bold("Outgoing Relationships:"))
        for neighbor_id, edge in outgoing:
            neighbor = graph.get_node(neighbor_id)
            name = _node_name(neighbor)
            print(f"  ──[{_cyan(edge.relation.value)}]──▶ "
                  f"{name} ({neighbor.entity_type if neighbor else '?'})")
        print()

    # Incoming relationships
    incoming = graph.get_neighbors(pep_id, direction="incoming")
    if incoming:
        print(_bold("Incoming Relationships:"))
        for neighbor_id, edge in incoming:
            neighbor = graph.get_node(neighbor_id)
            name = _node_name(neighbor)
            print(f"  ◀──[{_cyan(edge.relation.value)}]── "
                  f"{name} ({neighbor.entity_type if neighbor else '?'})")
        print()


def cmd_timeline(args: argparse.Namespace) -> None:
    """Print the evolution timeline of Python concurrency."""
    graph = _load_graph()
    proposals = graph.get_nodes_by_type("proposal")
    proposals.sort(key=lambda p: (p.year, p.pep_number))

    era_labels = {
        "generators": "[*] Generators",
        "coroutines": "[*] Coroutines",
        "asyncio": "[*] Async IO",
        "async_native": "[*] Native Async",
        "structured_concurrency": "[*] Structured Concurrency",
        "free_threading": "[*] Free Threading",
    }

    print(_bold("PEP-Graph — Python Concurrency Evolution Timeline"))
    print("=" * 60)

    current_era = None
    for p in proposals:
        era = p.era or "other"
        if era != current_era:
            current_era = era
            label = era_labels.get(era, era.replace("_", " ").title())
            print()
            print(_bold(f"  ─── {label} ───"))

        status_color = {
            "Final": _green,
            "Accepted": _cyan,
            "Rejected": _red,
            "Superseded": _yellow,
            "Draft": _blue,
        }.get(p.status, str)

        print(f"  {p.year}  PEP {p.pep_number:>5}  "
              f"[{status_color(p.status):>8s}]  {p.title}")

    print()


def cmd_stats(args: argparse.Namespace) -> None:
    """Print graph statistics."""
    graph = _load_graph()
    stats = graph.stats()

    print(_bold("PEP-Graph — Knowledge Graph Statistics"))
    print("=" * 50)
    print(f"  Total nodes:  {stats['node_count']}")
    print(f"  Total edges:  {stats['edge_count']}")
    print()

    print(_bold("  Entity Types:"))
    for etype, count in sorted(stats.get("entity_type_counts", {}).items()):
        print(f"    {etype:30s} {count}")
    print()

    if "relationship_type_counts" in stats:
        print(_bold("  Relationship Types:"))
        for rtype, count in sorted(
            stats.get("relationship_type_counts", {}).items()
        ):
            print(f"    {rtype:30s} {count}")
    print()


def cmd_serve(args: argparse.Namespace) -> None:
    """Launch the web interface."""
    from src.web.app import create_app

    graph = _load_graph()
    app = create_app(graph)

    port = args.port
    print(_bold(f"PEP-Graph — Web Interface"))
    print(f"  Starting server on http://localhost:{port}")
    print(f"  Press Ctrl+C to stop")
    print()

    app.run(debug=False, port=port, host="0.0.0.0")


def _node_name(node) -> str:
    """Return a display name for any entity node."""
    if node is None:
        return "Unknown"
    if hasattr(node, "title"):
        return f"PEP {node.pep_number}: {node.title}"
    if hasattr(node, "name"):
        return node.name
    if hasattr(node, "description"):
        return node.description[:60]
    return str(getattr(node, "id", "?"))


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="pep-graph",
        description="PEP-Graph: Python Concurrency Evolution Knowledge Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python cli.py build
              python cli.py analyze "I want to add implicit async to Python"
              python cli.py explore 492
              python cli.py timeline
              python cli.py stats
              python cli.py serve --port 8080
        """),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # build
    subparsers.add_parser("build", help="Build the knowledge graph from PEPs")

    # analyze
    p_analyze = subparsers.add_parser(
        "analyze", help="Analyze a proposed language idea",
    )
    p_analyze.add_argument("idea", type=str, help="The proposed idea to analyze")

    # explore
    p_explore = subparsers.add_parser(
        "explore", help="Explore a PEP's relationships",
    )
    p_explore.add_argument("pep_number", type=int, help="PEP number to explore")

    # timeline
    subparsers.add_parser("timeline", help="Print the evolution timeline")

    # stats
    subparsers.add_parser("stats", help="Print graph statistics")

    # serve
    p_serve = subparsers.add_parser("serve", help="Launch the web interface")
    p_serve.add_argument("--port", type=int, default=5000,
                         help="Port to run on (default: 5000)")

    args = parser.parse_args()

    commands = {
        "build": cmd_build,
        "analyze": cmd_analyze,
        "explore": cmd_explore,
        "timeline": cmd_timeline,
        "stats": cmd_stats,
        "serve": cmd_serve,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()
