"""
Graph Builder — orchestrates the full pipeline to build the knowledge graph.

This module is the integration layer: it fetches PEP documents, parses them,
runs section analysis, and assembles the knowledge graph with both extracted
and hand-curated relationships.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

from src.collector.pep_fetcher import fetch_all_peps, CONCURRENCY_PEPS
from src.parser.pep_parser import parse_pep, PEPDocument
from src.parser.section_analyzer import (
    extract_mechanisms, extract_invariants, extract_objections,
    extract_rejected_alternatives, extract_tradeoffs, classify_pep_references,
    determine_era,
)
from src.graph.schema import (
    Proposal, LanguageMechanism, DesignInvariant,
    TechnicalObjection, RejectedAlternative, TradeOff,
    Edge, RelationType,
)
from src.graph.knowledge_graph import KnowledgeGraph


# Map string relationship labels (from section_analyzer) to RelationType enum
_REL_STRING_MAP: Dict[str, RelationType] = {
    "SUPERSEDES": RelationType.SUPERSEDES,
    "EXTENDS": RelationType.EXTENDS,
    "DEPENDS_ON": RelationType.DEPENDS_ON,
    "OVERCOMES_LIMITATION": RelationType.OVERCOMES_LIMITATION,
    "REFERENCES": RelationType.REFERENCES,
}


def _extract_year(created_date: str) -> int:
    """Extract a 4-digit year from a PEP Created header like '09-Apr-2015'."""
    match = re.search(r"(\d{4})", created_date)
    return int(match.group(1)) if match else 0


def _extract_abstract(doc: PEPDocument) -> str:
    """Pull the Abstract section text, falling back to empty string."""
    for key in ("Abstract", "abstract"):
        if key in doc.sections:
            return doc.sections[key][:600]
    return ""


class GraphBuilder:
    """Orchestrates: fetch → parse → analyze → build graph."""

    def __init__(self, cache_dir: str = "data/raw_peps"):
        self.cache_dir = cache_dir

    # ------------------------------------------------------------------
    # Main pipeline
    # ------------------------------------------------------------------

    def build(self) -> KnowledgeGraph:
        """Run the full knowledge-graph construction pipeline."""
        graph = KnowledgeGraph()

        # 1. Fetch raw PEP content ----------------------------------------
        print("  Fetching PEP documents...")
        pep_contents = fetch_all_peps(CONCURRENCY_PEPS, cache_dir=self.cache_dir)
        print(f"  Fetched {len(pep_contents)} PEPs")

        # 2. Parse each PEP -----------------------------------------------
        parsed_docs: Dict[int, PEPDocument] = {}
        for pep_num, content in pep_contents.items():
            doc = parse_pep(content)
            # If the parser couldn't extract pep_number from headers, use key
            if doc.pep_number == 0:
                doc.pep_number = pep_num
            parsed_docs[doc.pep_number] = doc

        print(f"  Parsed {len(parsed_docs)} PEP documents")

        # 3. For each PEP: extract entities, build Proposal, add to graph --
        for pep_num, doc in parsed_docs.items():
            year = _extract_year(doc.created_date)
            era = determine_era(pep_num, year)
            abstract = _extract_abstract(doc)

            # --- Proposal node ---
            proposal = Proposal(
                pep_number=pep_num,
                title=doc.title,
                status=doc.status,
                authors=doc.authors,
                pep_type=doc.pep_type,
                python_version=doc.python_version,
                year=year,
                created_date=doc.created_date,
                era=era,
                abstract=abstract,
                replaces=doc.replaces,
                superseded_by=doc.superseded_by,
                requires=doc.requires,
                resolution=doc.resolution,
            )
            graph.add_node(proposal)

            # --- Mechanisms ---
            for mech in extract_mechanisms(doc):
                graph.add_node(mech)
                graph.add_edge(proposal.id, mech.id, RelationType.INTRODUCES)

            # --- Invariants (returns List[Tuple[DesignInvariant, str]]) ---
            for inv, rel_label in extract_invariants(doc):
                graph.add_node(inv)
                rel = RelationType.VIOLATES if rel_label == "violates" else RelationType.DEFENDS
                graph.add_edge(proposal.id, inv.id, rel)

            # --- Objections ---
            for obj in extract_objections(doc):
                graph.add_node(obj)
                graph.add_edge(obj.id, proposal.id, RelationType.RAISES_OBJECTION)

            # --- Rejected Alternatives ---
            for rej in extract_rejected_alternatives(doc):
                graph.add_node(rej)
                graph.add_edge(rej.id, proposal.id, RelationType.REJECTED_IN)

            # --- TradeOffs ---
            for tradeoff in extract_tradeoffs(doc):
                graph.add_node(tradeoff)
                # Link tradeoff to the proposal's mechanisms
                for mech_id_edge in graph.get_edges(source_id=proposal.id, relation=RelationType.INTRODUCES):
                    graph.add_edge(mech_id_edge.target_id, tradeoff.id, RelationType.CREATES_TRADEOFF)
                    break  # link to first mechanism only

        # 4. Cross-PEP reference edges ------------------------------------
        for pep_num, doc in parsed_docs.items():
            refs = classify_pep_references(doc)
            source_id = f"pep_{pep_num}"
            for ref_pep, rel_string in refs:
                target_id = f"pep_{ref_pep}"
                if graph.has_node(target_id):
                    rel_type = _REL_STRING_MAP.get(rel_string, RelationType.REFERENCES)
                    # Avoid duplicate edges
                    if not graph.has_edge(source_id, target_id, rel_type):
                        graph.add_edge(source_id, target_id, rel_type)

        # 5. Hand-curated domain relationships -----------------------------
        self._add_curated_relationships(graph)

        stats = graph.stats()
        print(f"  Built graph: {stats['node_count']} nodes, {stats['edge_count']} edges")
        return graph

    # ------------------------------------------------------------------
    # Hand-curated domain knowledge
    # ------------------------------------------------------------------

    def _add_curated_relationships(self, graph: KnowledgeGraph) -> None:
        """Add hand-authored relationships encoding deep domain understanding.

        These relationships capture evolutionary connections that cannot
        be reliably extracted by keyword matching alone.
        """

        # PEP → PEP structural edges
        curated_pep_edges = [
            # EXTENDS — builds on the foundation laid by an earlier PEP
            (342, 255, RelationType.EXTENDS),     # Enhanced generators build on simple generators
            (380, 342, RelationType.EXTENDS),     # yield from builds on generator.send()
            (3156, 380, RelationType.EXTENDS),    # asyncio uses yield-from coroutines
            (3156, 3148, RelationType.EXTENDS),   # asyncio.Future modeled after c.futures.Future
            (525, 492, RelationType.EXTENDS),     # async generators combine async + yield
            (525, 255, RelationType.EXTENDS),     # async generators extend generator protocol
            (530, 525, RelationType.EXTENDS),     # async comprehensions build on async generators
            (530, 492, RelationType.EXTENDS),     # async comprehensions use async for
            (567, 492, RelationType.EXTENDS),     # context vars needed for async task-local storage
            (678, 654, RelationType.EXTENDS),     # exception notes complement exception groups

            # SUPERSEDES — replaces an earlier approach
            (3156, 3153, RelationType.SUPERSEDES),  # asyncio replaced earlier async IO proposal

            # OVERCOMES_LIMITATION — solves a problem identified in an earlier PEP
            (492, 3156, RelationType.OVERCOMES_LIMITATION),   # async/await replaced @coroutine + yield from
            (492, 3152, RelationType.OVERCOMES_LIMITATION),   # async/await chosen over cofunctions
            (654, 492, RelationType.OVERCOMES_LIMITATION),    # ExceptionGroups solve concurrent error handling
            (684, 554, RelationType.OVERCOMES_LIMITATION),    # per-interpreter GIL enables real parallelism
            (703, 684, RelationType.OVERCOMES_LIMITATION),    # free-threading goes beyond per-interpreter GIL
        ]

        for source_pep, target_pep, rel in curated_pep_edges:
            src = f"pep_{source_pep}"
            tgt = f"pep_{target_pep}"
            if graph.has_node(src) and graph.has_node(tgt):
                if not graph.has_edge(src, tgt, rel):
                    graph.add_edge(src, tgt, rel)

        # PEP 3152 as a rejected alternative to PEP 492
        if graph.has_node("pep_3152") and graph.has_node("pep_492"):
            if not graph.has_edge("pep_3152", "pep_492", RelationType.REJECTED_IN):
                graph.add_edge("pep_3152", "pep_492", RelationType.REJECTED_IN)

        # ENABLES edges between mechanisms --------------------------------
        enable_pairs = [
            ("yield statement", "generator.send()"),
            ("generator.send()", "yield from expression"),
            ("yield from expression", "event loop abstraction"),
            ("event loop abstraction", "async def"),
            ("async def", "async generator functions"),
            ("async generator functions", "async comprehensions"),
            ("native coroutine type", "ExceptionGroup"),
            ("per-interpreter GIL", "free-threaded CPython"),
            ("concurrent.futures module", "asyncio module"),
            ("asyncio module", "async def"),
        ]

        def _find_mechanism_id(name: str) -> str:
            """Find a mechanism node whose name contains the given string."""
            for node in graph.get_nodes_by_type("mechanism"):
                if name.lower() in node.name.lower():
                    return node.id
            return ""

        for src_name, tgt_name in enable_pairs:
            src_id = _find_mechanism_id(src_name)
            tgt_id = _find_mechanism_id(tgt_name)
            if src_id and tgt_id:
                if not graph.has_edge(src_id, tgt_id, RelationType.ENABLES):
                    graph.add_edge(src_id, tgt_id, RelationType.ENABLES)

    # ------------------------------------------------------------------
    # Convenience
    # ------------------------------------------------------------------

    def build_and_save(self, output_path: str = "data/knowledge_state.json") -> KnowledgeGraph:
        """Build the graph and persist to JSON."""
        graph = self.build()
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        graph.save(output_path)
        print(f"  Saved knowledge state to {output_path}")
        return graph
