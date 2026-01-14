# ESAVE Architecture: POC vs Production

## Executive Summary

The POC implementation uses simplified text-only processing suitable for rapid prototyping.
Production implementation requires **hybrid storage** and **multi-modal processing** to handle
the complex content in payment specifications.

---

## Content Types in Payment Specifications

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    EMV SPECIFICATION CONTENT                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │   TABLES     │  │  DIAGRAMS    │  │    TEXT      │  │    CODE      │    │
│  │              │  │              │  │              │  │              │    │
│  │ • TLV Tags   │  │ • Flow charts│  │ • Prose      │  │ • APDU seq   │    │
│  │ • Bit maps   │  │ • State M/C  │  │ • Reqs       │  │ • TLV encode │    │
│  │ • APDU fmt   │  │ • Sequence   │  │ • Cross-refs │  │ • Crypto     │    │
│  │ • Error codes│  │ • Architecture│ │ • Sections   │  │ • Examples   │    │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘    │
│         │                 │                 │                 │            │
│         ▼                 ▼                 ▼                 ▼            │
│  ┌──────────────────────────────────────────────────────────────────┐      │
│  │                     PROCESSING LAYER                             │      │
│  └──────────────────────────────────────────────────────────────────┘      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## POC Approach (Current)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         POC ARCHITECTURE                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  PDF Document                                                               │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────┐                                                           │
│  │ pypdf/      │ ──── Text Extraction (loses table structure, diagrams)    │
│  │ pdfplumber  │                                                           │
│  └─────────────┘                                                           │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────┐                                                           │
│  │ Simple      │ ──── Arbitrary splits (may break tables mid-row)          │
│  │ Chunking    │                                                           │
│  └─────────────┘                                                           │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────┐                                                           │
│  │ nomic-embed │ ──── Text-only embeddings (768 dims)                      │
│  └─────────────┘                                                           │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────┐                                                           │
│  │ ChromaDB    │ ──── Vector storage only                                  │
│  └─────────────┘                                                           │
│                                                                             │
│  LIMITATIONS:                                                               │
│  ✗ Tables become garbled text                                              │
│  ✗ Diagrams completely lost                                                │
│  ✗ Cross-references broken                                                 │
│  ✗ Can't query "What is tag 9F26?"                                         │
│  ✗ Can't navigate section hierarchy                                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Production Approach (Enhanced)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PRODUCTION ARCHITECTURE                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  PDF Document                                                               │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────────────────────────────────────────────────────────┐       │
│  │              ENHANCED DOCUMENT PROCESSOR                         │       │
│  ├─────────────────────────────────────────────────────────────────┤       │
│  │                                                                   │       │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐        │       │
│  │  │  Table    │ │  Diagram  │ │  Section  │ │   Code    │        │       │
│  │  │ Extractor │ │ Detector  │ │  Parser   │ │  Parser   │        │       │
│  │  └─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────┬─────┘        │       │
│  │        │             │             │             │               │       │
│  │        ▼             ▼             ▼             ▼               │       │
│  │  ┌─────────────────────────────────────────────────────┐        │       │
│  │  │         CONTENT TYPE ROUTER                          │        │       │
│  │  └─────────────────────────────────────────────────────┘        │       │
│  │                                                                   │       │
│  └─────────────────────────────────────────────────────────────────┘       │
│       │                 │                 │                 │               │
│       ▼                 ▼                 ▼                 ▼               │
│  ┌─────────┐      ┌─────────┐      ┌─────────┐      ┌─────────┐           │
│  │ Tables  │      │ Diagrams│      │  Text   │      │  Graph  │           │
│  │ (JSON)  │      │ (Desc.) │      │ Chunks  │      │  Edges  │           │
│  └────┬────┘      └────┬────┘      └────┬────┘      └────┬────┘           │
│       │                │                │                │                 │
│       ▼                ▼                ▼                ▼                 │
│  ┌─────────────────────────────────────────────────────────────────┐       │
│  │                     HYBRID STORAGE                               │       │
│  ├─────────────────────────────────────────────────────────────────┤       │
│  │                                                                   │       │
│  │  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐        │       │
│  │  │   SQLite      │  │   ChromaDB    │  │   NetworkX    │        │       │
│  │  │               │  │               │  │               │        │       │
│  │  │ • TLV Tags    │  │ • Text chunks │  │ • Sections    │        │       │
│  │  │ • Tables      │  │ • Embeddings  │  │ • Cross-refs  │        │       │
│  │  │ • Requirements│  │ • Semantic    │  │ • Hierarchy   │        │       │
│  │  │ • Diagrams    │  │   search      │  │ • Navigation  │        │       │
│  │  │ • FTS Index   │  │               │  │               │        │       │
│  │  └───────────────┘  └───────────────┘  └───────────────┘        │       │
│  │                                                                   │       │
│  └─────────────────────────────────────────────────────────────────┘       │
│                                                                             │
│  CAPABILITIES:                                                              │
│  ✓ "What is tag 9F26?" → SQLite lookup → "Application Cryptogram"         │
│  ✓ "Explain ARQC" → Vector search → Semantic results                      │
│  ✓ "Show cryptogram flow diagram" → Diagram with description              │
│  ✓ "List all SHALL requirements" → Structured query                       │
│  ✓ "What sections reference 4.3.2?" → Graph traversal                     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Query Examples: POC vs Production

### Query: "What is tag 9F26?"

**POC Response:**
```
Based on the documents, 9F26 appears in several contexts...
[Vague, may hallucinate format/length]
```

**Production Response:**
```json
{
  "tag": "9F26",
  "name": "Application Cryptogram",
  "format": "Binary",
  "length": "8 bytes",
  "description": "Cryptogram returned by ICC in response to GENERATE AC",
  "source": "EMV Book 3, Table 33"
}
```

### Query: "Show the transaction flow"

**POC Response:**
```
The transaction flow includes application selection, card reading...
[Text description, no visual reference]
```

**Production Response:**
```
[Diagram Reference: Figure 4.1 - EMV Transaction Flow]
Type: Flow diagram
Description: Shows the complete transaction flow from card insertion 
through application selection, ODA, CVM, terminal action analysis, 
and cryptogram generation.

Related sections: 4.1, 4.2, 4.3
```

---

## Component Comparison

| Component | POC | Production |
|-----------|-----|------------|
| **PDF Extraction** | pypdf (text only) | pdfplumber + layout analysis |
| **Table Handling** | Broken into text | Preserved as JSON structure |
| **Diagram Handling** | Lost | Description extracted + image reference |
| **Chunking** | Fixed-size splits | Section-aware semantic chunks |
| **Embedding Model** | nomic-embed-text (768d) | Multi-modal or specialized |
| **Storage** | ChromaDB only | SQLite + ChromaDB + NetworkX |
| **TLV Lookup** | Semantic search (slow) | Direct lookup (instant) |
| **Cross-references** | Lost | Graph traversal |
| **Requirements** | Mixed with text | Separate, queryable |

---

## Implementation Roadmap

### Phase 1: Enhanced Processing (Current Enhancement)
- [x] `EnhancedDocumentProcessor` with table extraction
- [x] `HybridStore` with SQLite + vectors + graph
- [x] TLV tag extraction and lookup
- [x] Section hierarchy parsing

### Phase 2: Vision Integration (Future)
- [ ] Add vision model for diagram understanding
- [ ] Generate descriptions for flow charts
- [ ] Extract text from diagram images
- [ ] Connect diagrams to related sections

### Phase 3: Advanced Retrieval (Future)
- [ ] Hybrid search combining SQL + vectors + graph
- [ ] Re-ranking with cross-encoder
- [ ] Query expansion for EMV terminology
- [ ] Contextual retrieval with parent chunks

### Phase 4: Validation Agents (Future)
- [ ] Agent for table comparison
- [ ] Agent for flow diagram validation
- [ ] Agent for requirement coverage
- [ ] Agent for cross-reference checking

---

## Usage

### Basic (POC Mode)
```python
from esave.ingestion.processor import DocumentProcessor

processor = DocumentProcessor()
document = processor.process("emv_book3.pdf")
# Text chunks only
```

### Enhanced (Production Mode)
```python
from esave.ingestion.enhanced_processor import EnhancedDocumentProcessor
from esave.rag.hybrid_store import HybridStore

processor = EnhancedDocumentProcessor(
    extract_tables=True,
    extract_diagrams=True
)
store = HybridStore()

document = processor.process("emv_book3.pdf")
store.add_document(document)

# Now you can:
store.lookup_tag("9F26")  # Direct lookup
store.search_tables("cryptogram")  # Table search
store.get_mandatory_requirements()  # Requirement query
store.get_related_sections("doc_id", "4.3.2")  # Graph traversal
store.hybrid_search("ARQC generation")  # Combined search
```

---

## Recommendations for Payment Specifications

1. **Always use Enhanced Processing** for production
2. **Pre-process EMV books** into the hybrid store
3. **Build TLV tag database** from all spec tables
4. **Index diagrams** with descriptions
5. **Map cross-references** for navigation
6. **Separate mandatory requirements** for compliance checking

---

*This document describes the architectural differences between POC and production approaches for processing payment specifications.*
