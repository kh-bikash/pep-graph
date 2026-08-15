from typing import List, Set, Dict

from src.graph.schema import RelatedPEP, TimelineEntry, RejectedPrecedent, RelationType, Proposal
from src.graph.knowledge_graph import KnowledgeGraph
from src.reasoning.input_analyzer import AnalysisResult
from dataclasses import dataclass

@dataclass
class PrecedentReport:
    related_peps: List[RelatedPEP]
    evolution_timeline: List[TimelineEntry]
    rejected_precedents: List[RejectedPrecedent]

class PrecedentFinder:
    """Finds historical precedents for a proposed idea."""
    
    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph

    def find_precedents(self, analysis: AnalysisResult) -> PrecedentReport:
        related_peps: List[RelatedPEP] = []
        evolution_timeline: List[TimelineEntry] = []
        rejected_precedents: List[RejectedPrecedent] = []
        
        seen_peps: Set[str] = set()
        
        # 1. Process matched PEPs directly
        for pep_id in analysis.matched_peps:
            pep = self.graph.get_node(pep_id)
            if not pep or not isinstance(pep, Proposal) or pep.id in seen_peps:
                continue
            
            seen_peps.add(pep.id)
            score = analysis.matched_node_ids.get(pep.id, 0.5)
            
            related_peps.append(RelatedPEP(
                pep_number=pep.pep_number,
                title=pep.title,
                status=pep.status,
                relevance_score=score,
                relationship="Direct term match",
                era=pep.era
            ))
            
            # Trace evolution chain
            chain = self.graph.get_evolution_chain(pep.pep_number)
            for chain_pep in chain:
                # Avoid duplicates in timeline
                if not any(t.pep_number == chain_pep.pep_number for t in evolution_timeline):
                    evolution_timeline.append(TimelineEntry(
                        year=chain_pep.year,
                        pep_number=chain_pep.pep_number,
                        title=chain_pep.title,
                        mechanism="Evolution",
                        significance="Part of evolution chain"
                    ))
                    
        # 2. Process mechanisms to find introducing PEPs
        for mech_id in analysis.matched_mechanisms:
            edges = self.graph.get_edges(target_id=mech_id, relation=RelationType.INTRODUCES)
            for edge in edges:
                pep = self.graph.get_node(edge.source_id)
                if pep and isinstance(pep, Proposal) and pep.id not in seen_peps:
                    seen_peps.add(pep.id)
                    related_peps.append(RelatedPEP(
                        pep_number=pep.pep_number,
                        title=pep.title,
                        status=pep.status,
                        relevance_score=analysis.matched_node_ids.get(mech_id, 0.5),
                        relationship=f"Introduced matched mechanism",
                        era=pep.era
                    ))
                    
        # 3. Find rejected precedents
        for node_id in list(analysis.matched_node_ids.keys()):
            edges = self.graph.get_edges(source_id=node_id, relation=RelationType.REJECTED_IN)
            for edge in edges:
                rej_node = self.graph.get_node(node_id)
                pep_node = self.graph.get_node(edge.target_id)
                
                if rej_node and pep_node and isinstance(pep_node, Proposal):
                    rejected_precedents.append(RejectedPrecedent(
                        description=getattr(rej_node, 'description', 'Unknown'),
                        reason=getattr(rej_node, 'reason', ''),
                        source_pep=pep_node.pep_number,
                        similarity="Matched terms in rejected alternative"
                    ))
                    
        # Sort related PEPs by score descending
        related_peps.sort(key=lambda x: x.relevance_score, reverse=True)
        
        # Sort timeline by year
        evolution_timeline.sort(key=lambda x: x.year)
        
        return PrecedentReport(
            related_peps=related_peps,
            evolution_timeline=evolution_timeline,
            rejected_precedents=rejected_precedents
        )
