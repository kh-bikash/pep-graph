# PEP-Graph: Python Concurrency Evolution Knowledge Engine

PEP-Graph is a specialized system that transforms Python Enhancement Proposals (PEPs) into a structured knowledge graph, reasons over this historical knowledge when a developer describes a new language idea, and produces a comprehensive Pre-RFC Impact Dossier.

## What the Project Does

When proposing new ideas for the Python language, especially around concurrency and async programming, developers often unknowingly suggest concepts that have been discussed, rejected, or implemented differently in the past. PEP-Graph acts as an intelligent assistant for this process. It ingests PEPs, builds an in-memory knowledge graph of concepts, relationships, and design invariants, and uses this graph to analyze new language ideas to help developers understand the historical context and potential conflicts of their proposals.

## Project Structure

```
pep-graph/
├── cli.py                          # CLI entry point
├── requirements.txt                # Dependencies (flask, requests)
├── data/
│   ├── raw_peps/                   # Cached PEP source files
│   └── knowledge_state.json        # Serialized knowledge graph
├── src/
│   ├── collector/pep_fetcher.py    # PEP download & caching
│   ├── parser/pep_parser.py        # Custom RST parser
│   ├── parser/section_analyzer.py  # Entity extraction rules
│   ├── graph/schema.py             # Entity & relationship definitions
│   ├── graph/knowledge_graph.py    # In-memory graph with queries
│   ├── graph/graph_builder.py      # Pipeline orchestrator
│   ├── reasoning/input_analyzer.py # New input concept matching
│   ├── reasoning/precedent_finder.py    # Historical precedent search
│   ├── reasoning/invariant_checker.py   # Design invariant analysis
│   ├── reasoning/dossier_generator.py   # Dossier assembly
│   └── web/                        # Flask app + frontend
├── tests/                          # Unit tests
├── approach.md                     # Design rationale
└── README.md                       # This file
```

## Installation

Ensure you have Python 3.10+ installed.

```bash
pip install -r requirements.txt
```

## Knowledge State Management

The system uses a serialized knowledge graph to avoid re-parsing PEPs on every run.

```bash
# Build from scratch (fetches PEPs from GitHub and generates the graph)
python cli.py build

# Note: A pre-built knowledge graph is included at:
# data/knowledge_state.json
```

## Usage and Interfaces

PEP-Graph provides a Command Line Interface (CLI) and a Web UI for interacting with the knowledge engine.

```bash
# CLI: Analyze a new idea and generate a Pre-RFC Impact Dossier
python cli.py analyze "I want to add implicit async detection"

# CLI: Explore a specific PEP's relationships in the graph
python cli.py explore 492

# CLI: View the evolution timeline of concurrency in Python
python cli.py timeline

# CLI: View knowledge graph statistics
python cli.py stats

# Web UI: Launch the interactive web interface
python cli.py serve
# Then visit http://localhost:5000 in your browser
```

## System Output: The Pre-RFC Impact Dossier

When analyzing a new idea, the reasoning engine outputs a **Pre-RFC Impact Dossier**. This dossier provides an immediate feasibility assessment and crucial historical context. It includes:

*   **Matched Concepts:** Which existing concepts from the knowledge graph relate to your idea.
*   **Feasibility Assessment:** Categorization as novel, precedented, previously rejected, or conflicting with design invariants.
*   **Related PEPs:** Relevant PEPs with relevance scores.
*   **Evolution Timeline:** How related concepts developed historically.
*   **Design Invariant Tensions:** Which fundamental Python principles the idea might challenge.
*   **Past Objections:** Relevant objections raised in previous PEP discussions.
*   **Rejected Precedents:** Similar ideas that were tried and rejected before.
*   **Must-Address Checklist:** Specific issues that need to be addressed before writing a formal proposal.
*   **Suggested Reading:** A curated list of PEPs to study.

### Example Output

```text
> python cli.py analyze "I want implicit await for coroutines"

=== Pre-RFC Impact Dossier ===
Concept: Implicit Await
Feasibility: conflicts_with_invariant

Tensions:
- Explicit is better than implicit (PEP 20)
- Visible execution suspension (PEP 492)

Rejected Precedents:
- Concept: implicit yields/suspension points (Discussed in PEP 3156 / PEP 492)
  Reason: Makes it impossible to reason about when context switches happen.

Must Address:
- How will users identify where execution yields to the event loop?
- How does this interact with synchronous code calling async code?

Suggested Reading:
- PEP 492 (Coroutines with async and await syntax)
- PEP 3156 (Asynchronous IO Support Rebooted)
```

## Technology Stack

*   **Language:** Python 3.10+
*   **Web Framework:** Flask
*   **HTTP Client:** requests
*   **Architecture:** No external NLP libraries or LLM APIs are used. All entity extraction and reasoning rules are implemented using custom parsers and algorithms.

## Knowledge Graph Statistics

The current included knowledge graph models:
*   **106** nodes
*   **149** edges
*   **16** key PEPs
*   **50** language mechanisms
*   **12** distinct relationship types
