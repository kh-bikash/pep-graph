from typing import List, Dict

from src.graph.schema import InvariantTension, PastObjection, DesignInvariant, TechnicalObjection, RelationType, Proposal
from src.graph.knowledge_graph import KnowledgeGraph
from src.reasoning.input_analyzer import AnalysisResult

class InvariantChecker:
    """Checks which design invariants a proposed idea would challenge."""
    
    TENSION_KEYWORDS = {
        'Backwards Compatibility': ['break', 'change behavior', 'deprecate', 'remove', 'replace'],
        'Explicit Over Implicit': ['automatic', 'implicit', 'magic', 'infer', 'detect'],
        'C API Stability': ['c extension', 'c api', 'abi', 'native'],
        'Single-Threaded Performance': ['thread', 'parallel', 'concurrent', 'gil'],
        'Readability': ['complex syntax', 'new keyword', 'operator'],
        'Simplicity': ['complex', 'complicated', 'advanced']
    }

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph

    def check_invariants(self, analysis: AnalysisResult) -> List[InvariantTension]:
        tensions: List[InvariantTension] = []
        invariants = self.graph.get_nodes_by_type("invariant")
        
        input_lower = analysis.input_text.lower()
        
        for inv in invariants:
            if not isinstance(inv, DesignInvariant):
                continue
                
            # Check for tension keywords
            keywords = self.TENSION_KEYWORDS.get(inv.name, [])
            has_tension = False
            for kw in keywords:
                if kw in input_lower:
                    has_tension = True
                    break
                    
            if has_tension:
                # Find historical examples (PEPs that DEFENDS or VIOLATES this invariant)
                historical_peps = []
                defends_edges = self.graph.get_edges(target_id=inv.id, relation=RelationType.DEFENDS)
                violates_edges = self.graph.get_edges(target_id=inv.id, relation=RelationType.VIOLATES)
                
                for edge in defends_edges + violates_edges:
                    source_pep = self.graph.get_node(edge.source_id)
                    if source_pep and isinstance(source_pep, Proposal):
                        historical_peps.append(str(source_pep.pep_number))
                        
                severity = "high" if len(historical_peps) > 3 else "medium" if len(historical_peps) > 0 else "low"
                
                tensions.append(InvariantTension(
                    invariant_name=inv.name,
                    invariant_description=inv.description,
                    tension_description=f"Input matches keywords indicating tension with {inv.name}",
                    historical_examples=list(set(historical_peps)),
                    severity=severity
                ))
                
        return tensions

    def find_past_objections(self, analysis: AnalysisResult) -> List[PastObjection]:
        objections: List[PastObjection] = []
        all_objections = self.graph.get_nodes_by_type("objection")
        
        terms = set(analysis.normalized_terms)
        
        for obj in all_objections:
            if not isinstance(obj, TechnicalObjection):
                continue
                
            obj_lower = obj.description.lower()
            
            # Simple keyword matching for relevance
            match_count = sum(1 for term in terms if term in obj_lower)
            if match_count > 0:
                objections.append(PastObjection(
                    description=obj.description,
                    source_pep=obj.source_pep,
                    resolution=obj.resolution,
                    relevance=f"Matched {match_count} terms from input"
                ))
                
        # Sort by relevance roughly (match count could be extracted, but here we just return all matched)
        return objections
