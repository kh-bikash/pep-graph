import json
import re
from collections import deque
from datetime import datetime
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import asdict

from src.graph.schema import (
    Proposal, LanguageMechanism, DesignInvariant,
    TechnicalObjection, RejectedAlternative, TradeOff,
    Edge, RelationType, ENTITY_CLASSES
)

class KnowledgeGraph:
    """The in-memory knowledge graph for PEP evolution data."""

    def __init__(self):
        self.nodes: Dict[str, Any] = {}
        self.edges: List[Edge] = []
        self.adjacency: Dict[str, List[Edge]] = {}
        self.reverse_adjacency: Dict[str, List[Edge]] = {}
        self.vocabulary_index: Dict[str, Set[str]] = {}

    def _index_text(self, node_id: str, text: str):
        if not text:
            return
        terms = re.findall(r'\b[a-z0-9]+\b', text.lower())
        for term in terms:
            if term not in self.vocabulary_index:
                self.vocabulary_index[term] = set()
            self.vocabulary_index[term].add(node_id)

    def add_node(self, entity: Any):
        """Adds any entity type, uses entity.id as key."""
        node_id = entity.id
        self.nodes[node_id] = entity
        self.adjacency.setdefault(node_id, [])
        self.reverse_adjacency.setdefault(node_id, [])

        # Index text fields
        if hasattr(entity, 'name'):
            self._index_text(node_id, getattr(entity, 'name', ''))
        if hasattr(entity, 'title'):
            self._index_text(node_id, getattr(entity, 'title', ''))
        if hasattr(entity, 'description'):
            self._index_text(node_id, getattr(entity, 'description', ''))
        if hasattr(entity, 'abstract'):
            self._index_text(node_id, getattr(entity, 'abstract', ''))
        if hasattr(entity, 'reason'):
            self._index_text(node_id, getattr(entity, 'reason', ''))

    def get_node(self, node_id: str) -> Optional[Any]:
        return self.nodes.get(node_id)

    def get_nodes_by_type(self, entity_type: str) -> List[Any]:
        return [node for node in self.nodes.values() if getattr(node, 'entity_type', '') == entity_type]

    def has_node(self, node_id: str) -> bool:
        return node_id in self.nodes

    def add_edge(self, source_id: str, target_id: str, relation: RelationType, metadata: dict = None):
        """Creates and stores an Edge."""
        if not self.has_node(source_id) or not self.has_node(target_id):
            return
        metadata = metadata or {}
        edge = Edge(source_id=source_id, target_id=target_id, relation=relation, metadata=metadata)
        self.edges.append(edge)
        self.adjacency[source_id].append(edge)
        self.reverse_adjacency[target_id].append(edge)

    def get_edges(self, source_id: Optional[str] = None, target_id: Optional[str] = None, relation: Optional[RelationType] = None) -> List[Edge]:
        """Filtered edge query."""
        results = self.edges
        if source_id:
            results = [e for e in results if e.source_id == source_id]
        if target_id:
            results = [e for e in results if e.target_id == target_id]
        if relation:
            results = [e for e in results if e.relation == relation]
        return results

    def get_neighbors(self, node_id: str, relation_type: Optional[RelationType] = None, direction: str = 'outgoing') -> List[Tuple[str, Edge]]:
        """Returns (neighbor_id, edge) pairs."""
        neighbors = []
        if direction in ('outgoing', 'both'):
            for edge in self.adjacency.get(node_id, []):
                if not relation_type or edge.relation == relation_type:
                    neighbors.append((edge.target_id, edge))
        if direction in ('incoming', 'both'):
            for edge in self.reverse_adjacency.get(node_id, []):
                if not relation_type or edge.relation == relation_type:
                    neighbors.append((edge.source_id, edge))
        return neighbors

    def has_edge(self, source_id: str, target_id: str, relation: RelationType) -> bool:
        return any(e for e in self.adjacency.get(source_id, []) if e.target_id == target_id and e.relation == relation)

    def get_evolution_chain(self, pep_number: int) -> List[Proposal]:
        """BFS traversal following SUPERSEDES/EXTENDS/OVERCOMES_LIMITATION edges to trace how a concept evolved."""
        pep_id = f"pep_{pep_number}"
        if not self.has_node(pep_id):
            return []
        
        visited = {pep_id}
        queue = deque([pep_id])
        chain = []
        
        relations = {RelationType.SUPERSEDES, RelationType.EXTENDS, RelationType.OVERCOMES_LIMITATION}
        
        while queue:
            current_id = queue.popleft()
            node = self.get_node(current_id)
            if getattr(node, 'entity_type', '') == 'proposal':
                chain.append(node)
                
            for edge in self.adjacency.get(current_id, []):
                if edge.relation in relations and edge.target_id not in visited:
                    visited.add(edge.target_id)
                    queue.append(edge.target_id)
            for edge in self.reverse_adjacency.get(current_id, []):
                if edge.relation in relations and edge.source_id not in visited:
                    visited.add(edge.source_id)
                    queue.append(edge.source_id)

        # Sort chronologically by PEP number
        return sorted([n for n in chain if isinstance(n, Proposal)], key=lambda p: p.pep_number)

    def get_invariant_tensions(self, pep_id: str) -> Dict[str, str]:
        """returns {invariant_name: 'defends'|'violates'} for a PEP"""
        tensions = {}
        for edge in self.adjacency.get(pep_id, []):
            if edge.relation in (RelationType.DEFENDS, RelationType.VIOLATES):
                node = self.get_node(edge.target_id)
                if node and getattr(node, 'entity_type', '') == 'invariant':
                    tensions[node.name] = edge.relation.value
        return tensions

    def get_mechanism_peps(self, mechanism_id: str) -> List[Proposal]:
        """Which PEPs relate to a mechanism."""
        peps = []
        for edge in self.reverse_adjacency.get(mechanism_id, []):
            if edge.relation == RelationType.INTRODUCES:
                node = self.get_node(edge.source_id)
                if node and getattr(node, 'entity_type', '') == 'proposal':
                    peps.append(node)
        return peps

    def get_related_peps(self, pep_id: str, max_depth: int = 2) -> List[Tuple[str, int, str]]:
        """BFS to find related PEPs within N hops."""
        if not self.has_node(pep_id):
            return []
            
        visited = {pep_id}
        queue = deque([(pep_id, 0, "")])
        results = []
        
        while queue:
            current_id, depth, path = queue.popleft()
            if depth > 0:
                node = self.get_node(current_id)
                if node and getattr(node, 'entity_type', '') == 'proposal':
                    results.append((current_id, depth, path))
            
            if depth < max_depth:
                # Check outgoing
                for edge in self.adjacency.get(current_id, []):
                    if edge.target_id not in visited:
                        visited.add(edge.target_id)
                        queue.append((edge.target_id, depth + 1, f"{path}->{edge.relation.value}" if path else edge.relation.value))
                # Check incoming
                for edge in self.reverse_adjacency.get(current_id, []):
                    if edge.source_id not in visited:
                        visited.add(edge.source_id)
                        queue.append((edge.source_id, depth + 1, f"{path}<-{edge.relation.value}" if path else edge.relation.value))
                        
        return results

    def get_subgraph(self, node_ids: Set[str]) -> dict:
        """Extract nodes and edges that connect the given nodes."""
        sub_nodes = {nid: asdict(self.nodes[nid]) for nid in node_ids if nid in self.nodes}
        sub_nodes_with_type = []
        for nid, node_dict in sub_nodes.items():
            node = self.nodes[nid]
            node_dict['type'] = node.entity_type
            sub_nodes_with_type.append({'id': nid, 'type': node.entity_type, 'properties': node_dict})
            
        sub_edges = [e.to_dict() for e in self.edges if e.source_id in node_ids and e.target_id in node_ids]
        return {
            'nodes': sub_nodes_with_type,
            'edges': sub_edges
        }

    def search_vocabulary(self, terms: List[str]) -> Dict[str, float]:
        """Given search terms, return node_ids with relevance scores."""
        scores = {}
        for term in terms:
            term = term.lower()
            if term in self.vocabulary_index:
                for node_id in self.vocabulary_index[term]:
                    scores[node_id] = scores.get(node_id, 0.0) + 1.0
        return scores

    def stats(self) -> dict:
        entity_counts = {}
        era_counts = {}
        for node in self.nodes.values():
            etype = getattr(node, 'entity_type', 'unknown')
            entity_counts[etype] = entity_counts.get(etype, 0) + 1
            if etype == 'proposal':
                era = getattr(node, 'era', 'unknown')
                if era:
                    era_counts[era] = era_counts.get(era, 0) + 1
                    
        rel_counts = {}
        for edge in self.edges:
            rtype = edge.relation.value
            rel_counts[rtype] = rel_counts.get(rtype, 0) + 1

        return {
            'node_count': len(self.nodes),
            'edge_count': len(self.edges),
            'entity_type_counts': entity_counts,
            'relationship_type_counts': rel_counts,
            'era_distribution': era_counts,
            'vocabulary_size': len(self.vocabulary_index)
        }

    def serialize(self) -> dict:
        """Returns the full graph as a JSON-serializable dict."""
        nodes_list = []
        for node_id, node in self.nodes.items():
            nodes_list.append({
                'id': node_id,
                'type': node.entity_type,
                'properties': asdict(node)
            })
            
        return {
            'metadata': {
                'node_count': len(self.nodes),
                'edge_count': len(self.edges),
                'entity_type_counts': self.stats()['entity_type_counts'],
                'built_at': datetime.utcnow().isoformat()
            },
            'nodes': nodes_list,
            'edges': [e.to_dict() for e in self.edges],
            'vocabulary_index': {k: list(v) for k, v in self.vocabulary_index.items()}
        }

    def save(self, filepath: str):
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.serialize(), f, indent=2)

    @classmethod
    def deserialize(cls, data: dict) -> 'KnowledgeGraph':
        graph = cls()
        
        # Map both class name and entity_type property to the class
        class_map = {}
        for cls in ENTITY_CLASSES:
            class_map[cls.__name__] = cls
            # Also create a temporary instance to get entity_type property
        # Direct mapping from entity_type values
        entity_type_map = {
            'proposal': Proposal,
            'mechanism': LanguageMechanism,
            'invariant': DesignInvariant,
            'objection': TechnicalObjection,
            'rejected_alternative': RejectedAlternative,
            'tradeoff': TradeOff,
        }
        class_map.update(entity_type_map)
        
        for node_data in data.get('nodes', []):
            node_type = node_data['type']
            properties = node_data['properties']
            if node_type in class_map:
                entity = class_map[node_type](**properties)
                graph.add_node(entity)
                
        for edge_data in data.get('edges', []):
            edge = Edge.from_dict(edge_data)
            graph.edges.append(edge)
            graph.adjacency.setdefault(edge.source_id, []).append(edge)
            graph.reverse_adjacency.setdefault(edge.target_id, []).append(edge)
            
        for term, node_ids in data.get('vocabulary_index', {}).items():
            graph.vocabulary_index[term] = set(node_ids)
            
        return graph

    @classmethod
    def load(cls, filepath: str) -> 'KnowledgeGraph':
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls.deserialize(data)
