"""
Dossier Generator — combines all reasoning components to produce
the final Pre-RFC Impact Dossier.

This is the top-level orchestrator: it runs input analysis,
precedent search, invariant checking, and objection matching,
then synthesizes the results into a single actionable document.
"""

from __future__ import annotations

from typing import List

from src.graph.schema import PreRFCDossier
from src.graph.knowledge_graph import KnowledgeGraph
from src.reasoning.input_analyzer import InputAnalyzer
from src.reasoning.precedent_finder import PrecedentFinder
from src.reasoning.invariant_checker import InvariantChecker


def _truncate(text: str, max_len: int = 120) -> str:
    """Truncate text to max_len characters, adding ellipsis if needed."""
    text = text.replace("\n", " ").strip()
    if len(text) > max_len:
        return text[:max_len].rstrip() + "..."
    return text


class DossierGenerator:
    """Combines all reasoning components to produce the final Pre-RFC Impact Dossier."""

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph
        self.input_analyzer = InputAnalyzer(graph)
        self.precedent_finder = PrecedentFinder(graph)
        self.invariant_checker = InvariantChecker(graph)

    def generate(self, input_text: str) -> PreRFCDossier:
        """Generate a complete Pre-RFC Impact Dossier for a proposed idea."""

        # 1. Analyze input
        analysis = self.input_analyzer.analyze(input_text)

        # 2. Find precedents
        precedent_report = self.precedent_finder.find_precedents(analysis)

        # 3. Check invariants
        tensions = self.invariant_checker.check_invariants(analysis)

        # 4. Find past objections — keep only the most relevant
        all_objections = self.invariant_checker.find_past_objections(analysis)
        objections = all_objections[:8]  # cap at 8 most relevant

        # 5. Determine feasibility assessment
        feasibility_assessment = "novel"
        if precedent_report.rejected_precedents:
            feasibility_assessment = "previously_rejected"
        elif any(t.severity == "high" for t in tensions):
            feasibility_assessment = "conflicts_with_invariant"
        elif precedent_report.related_peps:
            feasibility_assessment = "precedented"

        # 6. Normalize relevance scores to 0.0–1.0 range
        if precedent_report.related_peps:
            max_score = max(rp.relevance_score for rp in precedent_report.related_peps)
            if max_score > 0:
                for rp in precedent_report.related_peps:
                    rp.relevance_score = round(
                        min(1.0, rp.relevance_score / max_score), 2
                    )

        # 7. Generate must_address list (concise, actionable items)
        must_address: List[str] = []

        for tension in tensions:
            if tension.severity in ("high", "medium"):
                must_address.append(
                    f"Address how your proposal handles the '{tension.invariant_name}' "
                    f"design principle, which {len(tension.historical_examples)} past PEPs "
                    f"have had to defend."
                )

        for rejected in precedent_report.rejected_precedents[:5]:
            must_address.append(
                f"Explain how your approach differs from the rejected alternative "
                f"in PEP {rejected.source_pep}: {_truncate(rejected.description, 100)}"
            )

        for obj in objections[:5]:
            must_address.append(
                f"Respond to historical objection from PEP {obj.source_pep}: "
                f"{_truncate(obj.description, 100)}"
            )

        # Deduplicate
        seen = set()
        unique_must_address = []
        for item in must_address:
            key = item[:60]
            if key not in seen:
                seen.add(key)
                unique_must_address.append(item)
        must_address = unique_must_address[:10]  # cap at 10 items

        # 8. Generate suggested_reading list
        suggested_reading = []
        for related in precedent_report.related_peps[:5]:
            suggested_reading.append(
                f"PEP {related.pep_number}: {related.title}"
            )

        # 9. Extract top concept names (human-readable)
        matched_concept_names = []
        for node_id, _score in analysis.top_concepts:
            node = self.graph.get_node(node_id)
            if node:
                name = getattr(node, "name", None) or getattr(node, "title", None)
                if name:
                    matched_concept_names.append(name)
                # Skip nodes without meaningful names

        # 10. Construct Dossier
        return PreRFCDossier(
            proposed_idea=input_text,
            matched_concepts=matched_concept_names,
            related_peps=precedent_report.related_peps,
            evolution_timeline=precedent_report.evolution_timeline,
            invariant_tensions=tensions,
            past_objections=objections,
            rejected_precedents=precedent_report.rejected_precedents,
            feasibility_assessment=feasibility_assessment,
            must_address=must_address,
            suggested_reading=suggested_reading,
        )

    def generate_dict(self, input_text: str) -> dict:
        """Generate dossier and return as dictionary for JSON serialization."""
        dossier = self.generate(input_text)
        return dossier.to_dict()
