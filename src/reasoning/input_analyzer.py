import re
from dataclasses import dataclass
from typing import List, Dict, Tuple, Set

from src.graph.knowledge_graph import KnowledgeGraph

@dataclass
class AnalysisResult:
    input_text: str
    normalized_terms: List[str]
    matched_node_ids: Dict[str, float]
    matched_mechanisms: List[str]
    matched_invariants: List[str]
    matched_peps: List[str]
    top_concepts: List[Tuple[str, float]]

class InputAnalyzer:
    """Analyzes natural language input and maps it to concepts in the knowledge graph."""
    
    STOP_WORDS: Set[str] = {
        'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from', 'has', 'he',
        'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the', 'to', 'was', 'were', 'will', 'with',
        'i', 'you', 'we', 'they', 'this', 'but', 'or', 'not', 'what', 'all', 'any', 'can', 'do'
    }
    
    CONCEPT_SYNONYMS: Dict[str, List[str]] = {
        'async': ['async', 'await', 'asynchronous', 'coroutine', 'asyncio'],
        'thread': ['thread', 'threading', 'concurrent', 'parallel', 'gil', 'lock'],
        'generator': ['generator', 'yield', 'iteration', 'lazy'],
        'exception': ['exception', 'error', 'except', 'raise', 'traceback'],
        'performance': ['performance', 'speed', 'fast', 'slow', 'overhead', 'latency'],
        'syntax': ['syntax', 'keyword', 'expression', 'statement', 'grammar'],
        'type': ['type', 'typing', 'hint', 'annotation', 'mypy'],
        'memory': ['memory', 'allocation', 'garbage', 'collection', 'gc', 'leak'],
    }

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph

    def _tokenize_and_normalize(self, text: str) -> List[str]:
        """Tokenize the input text."""
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        return [word.strip() for word in text.split() if word.strip()]

    def _stem(self, word: str) -> str:
        """Apply simple suffix stripping."""
        suffixes = [
            'ing', 'ed', 'tion', 'ness', 'ly', 'er', 'est', 'ment',
            'able', 'ible', 'ous', 'ive', 'ful', 'less', 'ize', 'ise', 'ity'
        ]
        # Sort suffixes by length descending to match longest first
        suffixes.sort(key=len, reverse=True)
        for suffix in suffixes:
            if word.endswith(suffix) and len(word) > len(suffix) + 2:
                return word[:-len(suffix)]
        return word

    def analyze(self, input_text: str) -> AnalysisResult:
        """Analyze the input text and return matched concepts."""
        tokens = self._tokenize_and_normalize(input_text)
        stemmed_tokens = [self._stem(t) for t in tokens]
        
        filtered_terms = [t for t in stemmed_tokens if t not in self.STOP_WORDS]
        original_filtered = [t for t in tokens if t not in self.STOP_WORDS]
        
        # Expand synonyms
        expanded_terms = set(filtered_terms + original_filtered)
        for term in list(expanded_terms):
            for key, syns in self.CONCEPT_SYNONYMS.items():
                if term in syns:
                    expanded_terms.update(syns)
                    
        expanded_terms_list = list(expanded_terms)
        
        # Search vocabulary
        matched_nodes = self.graph.search_vocabulary(expanded_terms_list)
        
        # Also do exact/substring match on mechanisms and invariants
        mechanisms = self.graph.get_nodes_by_type("mechanism")
        invariants = self.graph.get_nodes_by_type("invariant")
        
        input_lower = input_text.lower()
        for mech in mechanisms:
            if mech.name.lower() in input_lower:
                matched_nodes[mech.id] = matched_nodes.get(mech.id, 0.0) + 1.0
                
        for inv in invariants:
            if inv.name.lower() in input_lower:
                matched_nodes[inv.id] = matched_nodes.get(inv.id, 0.0) + 1.0
                
        # Categorize matches
        matched_mechanisms = []
        matched_invariants = []
        matched_peps = []
        
        for node_id, score in matched_nodes.items():
            if score > 0:
                node = self.graph.get_node(node_id)
                if not node:
                    continue
                
                if node.entity_type == "mechanism":
                    matched_mechanisms.append(node_id)
                elif node.entity_type == "invariant":
                    matched_invariants.append(node_id)
                elif node.entity_type == "proposal":
                    matched_peps.append(node_id)
                    
        # Sort matched nodes by score
        top_concepts = sorted(matched_nodes.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return AnalysisResult(
            input_text=input_text,
            normalized_terms=expanded_terms_list,
            matched_node_ids=matched_nodes,
            matched_mechanisms=matched_mechanisms,
            matched_invariants=matched_invariants,
            matched_peps=matched_peps,
            top_concepts=top_concepts
        )
