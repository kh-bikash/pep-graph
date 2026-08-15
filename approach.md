# PEP-Graph: Architectural Approach & Design Decisions

## 1. Domain & Data Scope

I scoped the system around the 20-year evolution of Python's concurrency model (16 foundational PEPs from 2001 to 2023: PEPs 255, 342, 380, 3148, 3156, 3152, 3153, 492, 525, 530, 567, 554, 684, 703, 654, and 678).

I prioritized depth over breadth. Concurrency in Python is not a collection of isolated features; it is a strict, causal evolutionary chain:
- **Simple Generators (PEP 255)** introduced single-direction `yield`.
- **Enhanced Generators (PEP 342)** turned generators into coroutines via `.send()`, `.throw()`, and `.close()`.
- **Subgenerator Delegation (PEP 380)** introduced `yield from` to refactor generator pipelines.
- **The `asyncio` ecosystem (PEP 3156)** demonstrated the need for dedicated syntax, leading to **Native Coroutines (PEP 492)** (`async def` / `await`).
- **Structured Concurrency (PEP 654/678)** solved multi-task error propagation (`ExceptionGroup` / `except*`).
- **Free-Threading & Subinterpreters (PEPs 554, 684, 703)** attacked the GIL directly.

Concurrency is Python's most heavily debated architectural space. Decisions here constantly collide with fundamental language invariants (e.g., readability, explicit suspension points, C-API compatibility). Modeling this focused subset allowed me to capture the causal *why* behind Python's syntax, rather than building a shallow search engine across hundreds of unrelated PEPs.

---

## 2. Graph Ontology: Entities and Relationships

A flat document store or vector embedding cannot capture directionality, rejection reasons, or architectural tensions. I structured the knowledge graph around **6 node types** and **12 directed edge types**.

### Node Types
1. **`Proposal`**: The PEP document itself, holding core metadata (status, authors, year, era, abstract).
2. **`LanguageMechanism`**: Concrete language constructs (`async def`, `await`, `yield from`, `TaskGroup`, `biased reference counting`). This separates the *document* from the *feature*.
3. **`DesignInvariant`**: First-class boundary constraints of Python's design philosophy (e.g., *"Explicit is better than implicit"*, *"Visible execution suspension"*, *"C-API backward compatibility"*).
   - *Why first-class nodes?* Invariants are shared constraints across decades. Making them nodes allows multiple PEPs across different eras to link to the same invariant via `DEFENDS` or `VIOLATES` edges.
4. **`TechnicalObjection`**: Concrete historical counterarguments raised during review (e.g., context switch ambiguity, reference counting overhead).
5. **`RejectedAlternative`**: Discarded designs and syntax (e.g., `cofunctions` in PEP 3152, implicit yields in PEP 492).
   - *Why separate from objections?* An objection points out a flaw in the *accepted* path; a rejected alternative is an entirely different branch that was killed. This distinction is critical for catching "zombie ideas" (proposals repeatedly suggested by newcomers that were discarded years ago).
6. **`TradeOff`**: Explicit architectural compromises documented in PEP rationales (e.g., single-thread performance degradation vs multi-core scalability in PEP 703).

### Directed Relationship Types
- **`INTRODUCES`** (`Proposal` → `LanguageMechanism`): The primary mechanism introduced by a PEP.
- **`ENABLES`** (`LanguageMechanism` → `LanguageMechanism`): Runtime and syntactic dependency (e.g., generator iteration protocol enables `yield from`).
- **`EXTENDS`** (`Proposal` → `Proposal`): Structural addition to an existing mechanism (e.g., PEP 525 Async Generators extends PEP 492).
- **`OVERCOMES_LIMITATION`** (`Proposal` → `Proposal`): Explicit problem-solution edge (e.g., PEP 492 overcomes the ambiguity of generator-based coroutines from PEP 342/380).
- **`DEFENDS` / `VIOLATES`** (`Proposal` / `Mechanism` → `DesignInvariant`): Represents design alignment or tension.
- **`RAISES_OBJECTION`** (`TechnicalObjection` → `Proposal`): Links historical concerns to specific proposals.
- **`REJECTED_IN`** (`RejectedAlternative` → `Proposal`): Attaches discarded alternatives to the PEP where they were evaluated.
- **`SUPERSEDES`**, **`DEPENDS_ON`**, **`REFERENCES`**, **`CREATES_TRADEOFF`**.

The resulting graph models **106 nodes** and **149 edges**.

---

## 3. Knowledge Construction Pipeline & Tradeoffs

The build pipeline (`GraphBuilder`) runs in four stages: Fetch → Parse → Analyze → Index.

```
[Raw PEPs (.rst)] ──▶ [Custom RST Parser] ──▶ [Section Analyzer] ──▶ [Graph + Inverted Index]
```

### Custom Parsing Over Generic NLP
I wrote a custom parser (`pep_parser.py`) tailored to RFC 822 headers and ReStructuredText sections. PEPs have a rigorous formal structure: standard headers (`PEP`, `Title`, `Status`, `Requires`, `Replaces`), standard section boundaries (`Abstract`, `Rationale`, `Rejected Ideas`, `Backwards Compatibility`), and standard inline formatting (`:pep:` roles). 

Exploiting this structure deterministically gives significantly higher precision than treating PEPs as unstructured blobs:
- Rejected alternatives are extracted specifically from the `"Rejected Ideas"` section.
- Technical objections are parsed directly from `"Rationale"` and `"Discussion"` sections.
- Explicit PEP cross-references are captured with exact numeric IDs.

### Hybrid Knowledge Modeling: Precision vs. Automation
I used a hybrid strategy:
1. **Curated Domain Grounding**: Core mechanism taxonomies, invariant definitions, and known rejected alternatives are formally modeled in Python dataclasses (`schema.py`).
2. **Automated Graph Extraction & Indexing**: PEP header metadata, cross-reference edges, section text extraction, era classification, and an 830+ term inverted vocabulary index are constructed programmatically during `python cli.py build`.

*Engineering Rationale*: In language architecture, 100% precision on historical facts is far more valuable than broad, noisy automated extraction. Automated entity extraction on complex technical text frequently conflates terms (e.g., confusing general "asynchronous" prose with the `async` keyword token). Grounding the core ontology manually while automating relationship traversal and text indexing gives clean, reliable graph reasoning without hallucinations.

---

## 4. Reasoning Engine: Evaluating New Language Proposals

When a user submits an idea (e.g., *"I want implicit async execution so we don't have to write await everywhere"*), the system executes a 5-step reasoning pipeline:

```
[User Input Text]
       │
       ▼
1. InputAnalyzer       ──▶ Tokenize, stem, remove stop words, expand synonyms.
       │                   Lookup anchor nodes in 830+ term inverted index.
       ▼
2. PrecedentFinder     ──▶ Graph traversals (BFS/DFS) from anchor nodes.
       │                   Trace ancestor/descendant PEP chains & linked rejected alternatives.
       ▼
3. InvariantChecker    ──▶ Detect keyword tensions with DesignInvariant nodes.
       │                   Compute severity scores (High / Medium / Low).
       ▼
4. ObjectionMatcher    ──▶ Match historical objections against input concepts.
       │
       ▼
5. DossierGenerator    ──▶ Synthesize findings into the Pre-RFC Impact Dossier:
                           - Matched Concepts & Feasibility Assessment
                           - Related PEPs with relevance scores
                           - Invariant Tensions & Historical Objections
                           - Must-Address Checklist & Suggested Reading
```

### Step-by-Step Execution Trace:
1. **Input Normalization**: The input is normalized, stemmed, and expanded (`"implicit"` → `["implicit", "automatic", "transparent"]`, `"await"` → `["await", "coroutine", "async def"]`).
2. **Anchor Identification**: The inverted index matches tokens against graph nodes, identifying **PEP 492** and the mechanism **`await expression`** as primary anchors.
3. **Graph Traversal**: `PrecedentFinder` walks incoming and outgoing edges from PEP 492, surfacing related PEPs (PEP 3156, PEP 530) and discovering that *implicit suspension* was an explicitly rejected alternative in PEP 492.
4. **Invariant Checking**: The engine checks for tensions with `DesignInvariant` nodes. The phrase *"implicit async"* triggers a High-severity tension with **PEP 20 ("Explicit is better than implicit")** and **Visible execution suspension**.
5. **Dossier Assembly**: The `DossierGenerator` classifies feasibility as `PREVIOUSLY_REJECTED` / `CONFLICTS_WITH_INVARIANT` and formats the final structured report.

---

## 5. What I Would Build Next

If extending this system further, I would prioritize:

1. **Discussion Thread Ingestion (`python-dev` / Discourse)**: PEPs represent the final consensus, but the actual architectural battle happens on mailing lists. Ingesting Discourse threads (`discuss.python.org`) would capture real-time arguments, sentiment shifts, and developer pushback during the draft phase.
2. **Temporal Edge Validity**: Adding timestamps to relationships would allow the engine to reason about *shifting community consensus*. For instance, why removing the GIL was considered impractical in 2010 (PEP 3156 era) but was accepted in 2023 (PEP 703).
3. **Cross-Language RFC Analysis**: Indexing RFCs from Rust, Go, and JavaScript into parallel knowledge graphs. This would enable comparative queries (e.g., *"How does Python's approach to structured concurrency compare to Rust's async model, and what invariants caused the divergence?"*).
