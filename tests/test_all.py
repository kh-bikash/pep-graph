import unittest
from src.parser.pep_parser import parse_pep, PEPDocument
from src.graph.schema import Proposal, LanguageMechanism, Edge, RelationType, TechnicalObjection
from src.graph.knowledge_graph import KnowledgeGraph
from src.parser.section_analyzer import extract_mechanisms, determine_era
from src.reasoning.dossier_generator import DossierGenerator

class TestPEPParser(unittest.TestCase):
    def test_parse_pep_headers(self):
        content = """PEP: 492
Title: Coroutines with async and await syntax
Author: Yury Selivanov <yselivanov at sprymix.com>
Status: Final
Type: Standards Track
Created: 09-Apr-2015
Python-Version: 3.5

Some text..."""
        doc = parse_pep(content)
        self.assertEqual(doc.pep_number, 492)
        self.assertEqual(doc.title, "Coroutines with async and await syntax")
        self.assertEqual(doc.status, "Final")
        self.assertIn("Yury Selivanov <yselivanov at sprymix.com>", doc.authors)
        self.assertEqual(doc.python_version, "3.5")

    def test_parse_pep_sections(self):
        content = """PEP: 123
Title: Test

Abstract
========
This is abstract.

Motivation
----------
This is motivation.
"""
        doc = parse_pep(content)
        self.assertIn("Abstract", doc.sections)
        self.assertIn("Motivation", doc.sections)
        self.assertEqual(doc.sections["Abstract"], "This is abstract.")

    def test_cross_reference_extraction(self):
        content = """PEP: 123
Title: Test

See PEP 492, also PEP-342 and :pep:`255`."""
        doc = parse_pep(content)
        self.assertIn(492, doc.cross_references)
        self.assertIn(342, doc.cross_references)
        self.assertIn(255, doc.cross_references)

class TestSchema(unittest.TestCase):
    def test_proposal_id(self):
        p = Proposal(pep_number=492, title="Test", status="Final", authors=[])
        self.assertEqual(p.id, "pep_492")

    def test_mechanism_id_deterministic(self):
        m1 = LanguageMechanism(name="async def", mechanism_type="syntax")
        m2 = LanguageMechanism(name="Async Def", mechanism_type="syntax")
        self.assertEqual(m1.id, m2.id)

    def test_edge_serialization(self):
        edge = Edge(source_id="pep_1", target_id="pep_2", relation=RelationType.DEPENDS_ON, metadata={"weight": 1.0})
        d = edge.to_dict()
        edge2 = Edge.from_dict(d)
        self.assertEqual(edge.source_id, edge2.source_id)
        self.assertEqual(edge.target_id, edge2.target_id)
        self.assertEqual(edge.relation, edge2.relation)
        self.assertEqual(edge.metadata, edge2.metadata)

class TestKnowledgeGraph(unittest.TestCase):
    def test_add_and_get_node(self):
        kg = KnowledgeGraph()
        p = Proposal(pep_number=492, title="Coroutines", status="Final", authors=[])
        kg.add_node(p)
        retrieved = kg.get_node("pep_492")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.title, "Coroutines")

    def test_add_edge(self):
        kg = KnowledgeGraph()
        p1 = Proposal(pep_number=1, title="1", status="Final", authors=[])
        p2 = Proposal(pep_number=2, title="2", status="Final", authors=[])
        kg.add_node(p1)
        kg.add_node(p2)
        kg.add_edge(p1.id, p2.id, RelationType.SUPERSEDES)
        
        edges = kg.get_edges(source_id=p1.id)
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0].target_id, p2.id)

    def test_get_nodes_by_type(self):
        kg = KnowledgeGraph()
        kg.add_node(Proposal(pep_number=1, title="1", status="Final", authors=[]))
        kg.add_node(LanguageMechanism(name="TestMech", mechanism_type="syntax"))
        
        proposals = kg.get_nodes_by_type("proposal")
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0].pep_number, 1)

    def test_search_vocabulary(self):
        kg = KnowledgeGraph()
        kg.add_node(LanguageMechanism(name="async magic", mechanism_type="syntax"))
        scores = kg.search_vocabulary(["async"])
        self.assertTrue(len(scores) > 0)
        
    def test_serialize_deserialize(self):
        kg = KnowledgeGraph()
        p = Proposal(pep_number=100, title="Test", status="Draft", authors=[])
        kg.add_node(p)
        
        data = kg.serialize()
        kg2 = KnowledgeGraph.deserialize(data)
        
        p2 = kg2.get_node("pep_100")
        self.assertIsNotNone(p2)
        self.assertEqual(p2.title, "Test")

class TestSectionAnalyzer(unittest.TestCase):
    def test_extract_mechanisms(self):
        doc = PEPDocument(
            pep_number=492, title="Coroutines", authors=[], status="Final",
            pep_type="", python_version="", created_date="", replaces=[],
            superseded_by=[], requires=[], resolution="", sections={}
        )
        mechanisms = extract_mechanisms(doc)
        names = [m.name for m in mechanisms]
        self.assertIn("async def", names)
        self.assertIn("await expression", names)

    def test_determine_era(self):
        self.assertEqual(determine_era(255, 2001), "generators")
        self.assertEqual(determine_era(492, 2015), "async_native")

class TestReasoning(unittest.TestCase):
    def test_dossier_generation(self):
        kg = KnowledgeGraph()
        
        gil_pep = Proposal(pep_number=703, title="Making the Global Interpreter Lock Optional in CPython", status="Accepted", authors=[])
        gil_pep.era = "free_threading"
        kg.add_node(gil_pep)
        
        mech = LanguageMechanism(name="free-threaded CPython", mechanism_type="runtime_change")
        mech.description = "Running without the GIL"
        kg.add_node(mech)
        
        kg.add_edge(gil_pep.id, mech.id, RelationType.INTRODUCES)
        
        dg = DossierGenerator(kg)
        dossier = dg.generate("I want to remove the GIL and make CPython free-threaded")
        
        self.assertTrue(len(dossier.matched_concepts) > 0)
        self.assertTrue(len(dossier.related_peps) > 0)
        self.assertEqual(dossier.related_peps[0].pep_number, 703)

if __name__ == '__main__':
    unittest.main()
