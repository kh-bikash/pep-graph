"""
Knowledge Graph Schema — Entity and Relationship definitions.

This module defines the core ontology for modeling Python's concurrency
evolution: the entity types that represent concepts in PEP documents,
and the typed relationships that connect them into a navigable knowledge graph.

Design rationale:
- Entities are plain dataclasses (no ORM, no framework) for zero-dependency
  serialization and inspection.
- Every entity carries a deterministic `id` derived from its content so that
  the same concept always maps to the same node regardless of insertion order.
- Relationship types are an explicit enum — if a connection cannot be expressed
  through one of these types, it does not belong in the graph.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import List, Optional, Dict, Any


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _stable_id(prefix: str, *parts: str) -> str:
    """Generate a deterministic node ID from a prefix and content parts."""
    raw = "|".join(str(p).lower().strip() for p in parts)
    short_hash = hashlib.sha256(raw.encode()).hexdigest()[:10]
    return f"{prefix}_{short_hash}"


def _slugify(text: str) -> str:
    """Turn a human-readable name into a lowercase slug."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


# ---------------------------------------------------------------------------
# Entity types
# ---------------------------------------------------------------------------

@dataclass
class Proposal:
    """A Python Enhancement Proposal (PEP)."""
    pep_number: int
    title: str
    status: str                       # Final | Rejected | Superseded | Accepted | Draft | Withdrawn
    authors: List[str]
    pep_type: str = ""                # Standards Track | Informational | Process
    python_version: str = ""
    year: int = 0
    created_date: str = ""
    era: str = ""                     # generators | coroutines | asyncio | async_native | free_threading | structured_concurrency
    abstract: str = ""
    replaces: List[int] = field(default_factory=list)
    superseded_by: List[int] = field(default_factory=list)
    requires: List[int] = field(default_factory=list)
    resolution: str = ""

    @property
    def id(self) -> str:
        return f"pep_{self.pep_number}"

    @property
    def entity_type(self) -> str:
        return "proposal"


@dataclass
class LanguageMechanism:
    """A concrete language feature, syntax form, API, or runtime change."""
    name: str                         # e.g., "yield from expression"
    mechanism_type: str               # syntax | builtin | module | protocol | runtime_change
    description: str = ""
    introduced_in: Optional[int] = None   # PEP number that introduced it

    @property
    def id(self) -> str:
        return _stable_id("mech", self.name)

    @property
    def entity_type(self) -> str:
        return "mechanism"


@dataclass
class DesignInvariant:
    """A core design principle that Python protects across proposals."""
    name: str                         # e.g., "Backwards Compatibility"
    description: str = ""

    @property
    def id(self) -> str:
        return _stable_id("inv", self.name)

    @property
    def entity_type(self) -> str:
        return "invariant"


@dataclass
class TechnicalObjection:
    """A specific argument or concern raised during a PEP's discussion."""
    description: str
    source_pep: int = 0               # Which PEP discussion it arose in
    source_section: str = ""          # Which section (e.g., "Rejected Ideas")
    resolution: str = ""              # accepted | rejected | mitigated | deferred | unresolved

    @property
    def id(self) -> str:
        return _stable_id("obj", self.description[:80])

    @property
    def entity_type(self) -> str:
        return "objection"


@dataclass
class RejectedAlternative:
    """A design alternative that was explicitly considered and rejected."""
    description: str
    reason: str = ""
    source_pep: int = 0

    @property
    def id(self) -> str:
        return _stable_id("rej", self.description[:80])

    @property
    def entity_type(self) -> str:
        return "rejected_alternative"


@dataclass
class TradeOff:
    """A tension between two competing design goals."""
    dimension_a: str                  # e.g., "Syntax Brevity"
    dimension_b: str                  # e.g., "Grammar Ambiguity"
    description: str = ""
    source_pep: int = 0

    @property
    def id(self) -> str:
        return _stable_id("tradeoff", self.dimension_a, self.dimension_b)

    @property
    def entity_type(self) -> str:
        return "tradeoff"


# Convenience: all entity classes in one tuple for isinstance checks
ENTITY_CLASSES = (Proposal, LanguageMechanism, DesignInvariant,
                  TechnicalObjection, RejectedAlternative, TradeOff)

# ---------------------------------------------------------------------------
# Relationship types
# ---------------------------------------------------------------------------

class RelationType(Enum):
    """Typed edges that connect entities in the knowledge graph.

    Each value documents the expected (source_type → target_type) directionality.
    """
    # PEP → PEP
    SUPERSEDES = "supersedes"                   # PEP A replaces PEP B
    EXTENDS = "extends"                         # PEP A builds on PEP B's foundation
    DEPENDS_ON = "depends_on"                   # PEP A requires PEP B
    OVERCOMES_LIMITATION = "overcomes"          # PEP A solves a problem identified in PEP B
    REFERENCES = "references"                   # General cross-reference

    # PEP → LanguageMechanism
    INTRODUCES = "introduces"                   # PEP introduces a new mechanism

    # PEP → DesignInvariant
    DEFENDS = "defends"                         # PEP explicitly protects this principle
    VIOLATES = "violates"                       # PEP challenges / breaks this principle

    # TechnicalObjection → PEP
    RAISES_OBJECTION = "raises_objection"       # Objection raised against a PEP

    # RejectedAlternative → PEP
    REJECTED_IN = "rejected_in"                 # Alternative was rejected in this PEP's process

    # LanguageMechanism → TradeOff
    CREATES_TRADEOFF = "creates_tradeoff"       # Mechanism introduces a tradeoff

    # LanguageMechanism → LanguageMechanism
    ENABLES = "enables"                         # Mechanism A makes Mechanism B possible


# ---------------------------------------------------------------------------
# Edge dataclass
# ---------------------------------------------------------------------------

@dataclass
class Edge:
    """A directed, typed relationship between two entities."""
    source_id: str
    target_id: str
    relation: RelationType
    metadata: Dict[str, Any] = field(default_factory=dict)
    # metadata can carry: context (str), weight (float), section (str)

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "relation": self.relation.value,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Edge":
        return cls(
            source_id=d["source_id"],
            target_id=d["target_id"],
            relation=RelationType(d["relation"]),
            metadata=d.get("metadata", {}),
        )


# ---------------------------------------------------------------------------
# Pre-RFC Dossier output schema
# ---------------------------------------------------------------------------

@dataclass
class RelatedPEP:
    """A PEP found to be relevant to a new proposal input."""
    pep_number: int
    title: str
    status: str
    relevance_score: float            # 0.0 – 1.0
    relationship: str                 # why it is relevant
    era: str = ""

@dataclass
class InvariantTension:
    """A design invariant that a proposed idea may challenge."""
    invariant_name: str
    invariant_description: str
    tension_description: str
    historical_examples: List[str]    # PEP numbers that faced this tension
    severity: str = ""                # low | medium | high

@dataclass
class PastObjection:
    """A historical objection that may apply to a new proposal."""
    description: str
    source_pep: int
    resolution: str
    relevance: str                    # why this objection applies to the new idea

@dataclass
class RejectedPrecedent:
    """A previously rejected alternative similar to the new proposal."""
    description: str
    reason: str
    source_pep: int
    similarity: str                   # how it resembles the new idea

@dataclass
class TimelineEntry:
    """A single entry in the evolution timeline."""
    year: int
    pep_number: int
    title: str
    mechanism: str
    significance: str

@dataclass
class PreRFCDossier:
    """The structured output produced when a developer submits a new idea.

    This is the primary deliverable of the reasoning engine — a document
    that tells the developer exactly what they would face when proposing
    their idea as a PEP.
    """
    # Input
    proposed_idea: str
    matched_concepts: List[str]

    # Historical context
    related_peps: List[RelatedPEP] = field(default_factory=list)
    evolution_timeline: List[TimelineEntry] = field(default_factory=list)

    # Risk analysis
    invariant_tensions: List[InvariantTension] = field(default_factory=list)
    past_objections: List[PastObjection] = field(default_factory=list)
    rejected_precedents: List[RejectedPrecedent] = field(default_factory=list)

    # Actionable output
    feasibility_assessment: str = ""    # novel | precedented | previously_rejected | conflicts_with_invariant
    must_address: List[str] = field(default_factory=list)
    suggested_reading: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Serialize the entire dossier to a plain dict for JSON output."""
        return {
            "proposed_idea": self.proposed_idea,
            "matched_concepts": self.matched_concepts,
            "related_peps": [asdict(p) for p in self.related_peps],
            "evolution_timeline": [asdict(e) for e in self.evolution_timeline],
            "invariant_tensions": [asdict(t) for t in self.invariant_tensions],
            "past_objections": [asdict(o) for o in self.past_objections],
            "rejected_precedents": [asdict(r) for r in self.rejected_precedents],
            "feasibility_assessment": self.feasibility_assessment,
            "must_address": self.must_address,
            "suggested_reading": self.suggested_reading,
        }
