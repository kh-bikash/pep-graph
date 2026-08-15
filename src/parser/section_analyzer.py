"""
Analyzes parsed PEP sections to extract structured entities.
"""

import re
from typing import List, Tuple
from src.parser.pep_parser import PEPDocument
from src.graph.schema import (
    LanguageMechanism, DesignInvariant, TechnicalObjection,
    RejectedAlternative, TradeOff
)

def extract_mechanisms(doc: PEPDocument) -> List[LanguageMechanism]:
    """Extract language mechanisms introduced by this PEP."""
    mechanisms = []
    
    # Hand-authored mapping for concurrency PEPs
    known_mechanisms = {
        255: [
            LanguageMechanism("yield statement", "syntax", "Introduces yield keyword for generators", 255),
            LanguageMechanism("generator functions", "syntax", "Functions that use yield to produce a series of values", 255),
            LanguageMechanism("generator iterator protocol", "protocol", "Protocol for iterating over generators", 255)
        ],
        342: [
            LanguageMechanism("generator.send()", "protocol", "Send values into a generator", 342),
            LanguageMechanism("generator.throw()", "protocol", "Throw exception inside generator", 342),
            LanguageMechanism("generator.close()", "protocol", "Terminate generator", 342),
            LanguageMechanism("yield as expression", "syntax", "yield can be used as an expression yielding a value", 342)
        ],
        380: [
            LanguageMechanism("yield from expression", "syntax", "Syntax to delegate to a subgenerator", 380),
            LanguageMechanism("generator delegation", "protocol", "Delegating operations to a subgenerator", 380),
            LanguageMechanism("return value from generators", "syntax", "Allow generators to return a value", 380)
        ],
        3148: [
            LanguageMechanism("concurrent.futures module", "module", "Module for executing computations concurrently", 3148),
            LanguageMechanism("ThreadPoolExecutor", "module", "Executor using a pool of threads", 3148),
            LanguageMechanism("ProcessPoolExecutor", "module", "Executor using a pool of processes", 3148),
            LanguageMechanism("Future object", "module", "Encapsulates the asynchronous execution of a callable", 3148)
        ],
        3156: [
            LanguageMechanism("asyncio module", "module", "Asynchronous I/O, event loop, coroutines and tasks", 3156),
            LanguageMechanism("event loop abstraction", "protocol", "Abstraction for async event loops", 3156),
            LanguageMechanism("transports and protocols", "protocol", "Networking abstractions", 3156),
            LanguageMechanism("asyncio.Task", "module", "Schedule coroutines concurrently", 3156),
            LanguageMechanism("asyncio.Future", "module", "Future object for asyncio", 3156)
        ],
        492: [
            LanguageMechanism("async def", "syntax", "Define native coroutine", 492),
            LanguageMechanism("await expression", "syntax", "Await an awaitable object", 492),
            LanguageMechanism("async for", "syntax", "Asynchronous iteration", 492),
            LanguageMechanism("async with", "syntax", "Asynchronous context managers", 492),
            LanguageMechanism("native coroutine type", "protocol", "Distinct type for coroutines", 492),
            LanguageMechanism("__aiter__", "protocol", "Async iterator protocol", 492),
            LanguageMechanism("__anext__", "protocol", "Async iterator protocol", 492),
            LanguageMechanism("__aenter__", "protocol", "Async context manager protocol", 492),
            LanguageMechanism("__aexit__", "protocol", "Async context manager protocol", 492)
        ],
        525: [
            LanguageMechanism("async generator functions", "syntax", "Yield inside async def", 525),
            LanguageMechanism("sys.set_asyncgen_hooks", "module", "Hooks for async generator finalization", 525)
        ],
        530: [
            LanguageMechanism("async comprehensions", "syntax", "async for in comprehensions", 530)
        ],
        567: [
            LanguageMechanism("contextvars module", "module", "Context variables", 567),
            LanguageMechanism("ContextVar", "module", "Context variable type", 567),
            LanguageMechanism("Context", "module", "Context mapping", 567),
            LanguageMechanism("copy_context()", "module", "Copy current context", 567)
        ],
        3153: [
            LanguageMechanism("asynchronous IO", "module", "Asynchronous IO abstraction (superseded)", 3153)
        ],
        3152: [
            LanguageMechanism("cofunctions", "syntax", "Rejected alternative to async/await", 3152)
        ],
        554: [
            LanguageMechanism("interpreters module", "module", "Multiple interpreters in the same process", 554),
            LanguageMechanism("Interpreter class", "module", "Interpreter instance", 554),
            LanguageMechanism("inter-interpreter channels", "module", "Communication between interpreters", 554)
        ],
        684: [
            LanguageMechanism("per-interpreter GIL", "runtime_change", "A GIL per interpreter", 684),
            LanguageMechanism("PyInterpreterState isolation", "runtime_change", "Isolation of interpreter state", 684)
        ],
        703: [
            LanguageMechanism("free-threaded CPython", "runtime_change", "Running without the GIL", 703),
            LanguageMechanism("biased reference counting", "runtime_change", "Refcounting optimization for free-threading", 703),
            LanguageMechanism("immortal objects", "runtime_change", "Objects that are never deallocated", 703)
        ],
        654: [
            LanguageMechanism("ExceptionGroup", "module", "Group multiple exceptions together", 654),
            LanguageMechanism("BaseExceptionGroup", "module", "Group multiple base exceptions together", 654),
            LanguageMechanism("except* syntax", "syntax", "Handle exception groups", 654)
        ],
        678: [
            LanguageMechanism("Exception.add_note()", "protocol", "Attach arbitrary notes to exceptions", 678),
            LanguageMechanism("exception enrichment", "protocol", "Enriching exceptions with additional context", 678)
        ]
    }
    
    if doc.pep_number in known_mechanisms:
        mechanisms.extend(known_mechanisms[doc.pep_number])
        
    return mechanisms

def extract_invariants(doc: PEPDocument) -> List[Tuple[DesignInvariant, str]]:
    """Extract design invariants and the PEP's relationship to them."""
    invariants = []
    
    sections_to_scan = ['Rationale', 'Backwards Compatibility', 'Motivation']
    text_to_scan = " ".join([doc.sections.get(s, '') for s in sections_to_scan if s in doc.sections]).lower()
    
    # Hand-authored invariant detection
    invariant_keywords = {
        "Backwards Compatibility": ["backwards compatible", "backward compatibility", "not break existing"],
        "Explicit is Better": ["explicit is better", "explicit"],
        "Readability": ["readability", "readable"],
        "C API Stability": ["c api", "abi stability", "abi"],
        "Performance": ["performance", "speed", "overhead"],
        "Simplicity": ["simplicity", "simple", "zen of python"]
    }
    
    for invariant_name, keywords in invariant_keywords.items():
        if any(keyword in text_to_scan for keyword in keywords):
            inv = DesignInvariant(name=invariant_name, description=f"Protecting {invariant_name}")
            
            relationship = "defends"
            if "break backwards compatibility" in text_to_scan or "violates" in text_to_scan:
                 relationship = "violates"
            
            invariants.append((inv, relationship))
            
    return invariants

def extract_objections(doc: PEPDocument) -> List[TechnicalObjection]:
    """Extract technical objections from the PEP."""
    objections = []
    sections = ['Rejected Ideas', 'Rejected Alternatives', 'Rationale', 'Open Issues']
    
    for sec_name in sections:
        content = doc.sections.get(sec_name, '')
        if not content:
            continue
            
        # Split by empty lines to get paragraphs
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        for para in paragraphs:
            # Basic check to see if it looks like an objection or point
            if len(para) > 30 and ("not" in para or "issue" in para or "problem" in para or "rejected" in para):
                objections.append(TechnicalObjection(
                    description=para[:500],
                    source_pep=doc.pep_number,
                    source_section=sec_name,
                    resolution="rejected" # default
                ))
    return objections

def extract_rejected_alternatives(doc: PEPDocument) -> List[RejectedAlternative]:
    """Extract rejected design alternatives."""
    alternatives = []
    sections = ['Rejected Ideas', 'Rejected Alternatives', 'Alternative Proposals']
    
    for sec_name in sections:
        content = doc.sections.get(sec_name, '')
        if not content:
            continue
            
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        for para in paragraphs:
            if len(para) > 30:
                alternatives.append(RejectedAlternative(
                    description=para[:500],
                    reason="Rejected in " + sec_name,
                    source_pep=doc.pep_number
                ))
                
    return alternatives

def extract_tradeoffs(doc: PEPDocument) -> List[TradeOff]:
    """Extract tradeoffs mentioned in the PEP."""
    tradeoffs = []
    sections = ['Rationale', 'Backwards Compatibility', 'Motivation']
    
    tradeoff_keywords = ['trade-off', 'tradeoff', 'at the cost of', 'versus', 'vs.', 'balance between', 'tension']
    
    for sec_name in sections:
        content = doc.sections.get(sec_name, '')
        if not content:
            continue
            
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        for para in paragraphs:
            lower_para = para.lower()
            if any(keyword in lower_para for keyword in tradeoff_keywords):
                tradeoffs.append(TradeOff(
                    dimension_a="Dimension A",
                    dimension_b="Dimension B",
                    description=para[:500],
                    source_pep=doc.pep_number
                ))
                
    return tradeoffs

def classify_pep_references(doc: PEPDocument) -> List[Tuple[int, str]]:
    """Determine the relationship type for cross-referenced PEPs."""
    relationships = []
    
    text = "\n".join(doc.sections.values()).lower()
    
    for ref_num in doc.cross_references:
        # Check header fields first
        if ref_num in doc.replaces or ref_num in doc.superseded_by:
            relationships.append((ref_num, "SUPERSEDES"))
            continue
            
        pattern = re.compile(rf'.{{0,50}}pep[- ]?0*{ref_num}.{{0,50}}', re.IGNORECASE)
        match = pattern.search(text)
        
        rel_type = "REFERENCES"
        if match:
            context = match.group(0).lower()
            if any(word in context for word in ['extends', 'builds on', 'based on']):
                rel_type = "EXTENDS"
            elif any(word in context for word in ['requires', 'depends']):
                rel_type = "DEPENDS_ON"
            elif any(word in context for word in ['overcomes', 'solves', 'addresses limitation']):
                rel_type = "OVERCOMES_LIMITATION"
                
        relationships.append((ref_num, rel_type))
        
    return relationships

def determine_era(pep_number: int, year: int) -> str:
    """Determine the concurrency era for a given PEP."""
    eras = {
        255: 'generators',
        342: 'generators',
        380: 'coroutines',
        3152: 'coroutines',
        3148: 'asyncio',
        3153: 'asyncio',
        3156: 'asyncio',
        492: 'async_native',
        525: 'async_native',
        530: 'async_native',
        567: 'async_native',
        654: 'structured_concurrency',
        678: 'structured_concurrency',
        554: 'free_threading',
        684: 'free_threading',
        703: 'free_threading'
    }
    
    return eras.get(pep_number, 'unknown')
