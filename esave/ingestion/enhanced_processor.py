"""
Enhanced Document Processor for Payment Specifications

Production-grade processor that handles:
- Complex tables (TLV definitions, bit mappings)
- Flow diagrams (extracts descriptions, preserves references)
- Hierarchical structure (sections, requirements)
- Cross-references between sections
- Code/data examples (APDU sequences, TLV encoding)

This processor creates a multi-modal representation:
- Structured data (tables) → JSON for precise querying
- Text content → Chunks for semantic search
- Diagrams → Descriptions + image references
- Relationships → Graph edges for navigation
"""

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from loguru import logger


class ContentType(Enum):
    """Types of content found in payment specifications."""
    TEXT = "text"
    TABLE = "table"
    DIAGRAM = "diagram"
    CODE = "code"
    REQUIREMENT = "requirement"
    DEFINITION = "definition"
    CROSS_REFERENCE = "cross_reference"


@dataclass
class TableCell:
    """A cell in a table."""
    row: int
    col: int
    content: str
    is_header: bool = False
    colspan: int = 1
    rowspan: int = 1


@dataclass
class ExtractedTable:
    """A table extracted from a document with full structure."""
    id: str
    title: str
    headers: List[str]
    rows: List[List[str]]
    raw_cells: List[TableCell]
    context: str  # Text before/after table
    page: int
    table_type: str  # "tlv_tags", "bit_mapping", "apdu", "general"
    
    def to_markdown(self) -> str:
        """Convert table to markdown for embedding."""
        lines = []
        if self.title:
            lines.append(f"### {self.title}")
        
        if self.headers:
            lines.append("| " + " | ".join(self.headers) + " |")
            lines.append("| " + " | ".join(["---"] * len(self.headers)) + " |")
        
        for row in self.rows:
            lines.append("| " + " | ".join(row) + " |")
        
        return "\n".join(lines)
    
    def to_structured(self) -> Dict:
        """Convert to structured JSON for precise querying."""
        return {
            "id": self.id,
            "title": self.title,
            "type": self.table_type,
            "headers": self.headers,
            "rows": self.rows,
            "row_count": len(self.rows),
            "searchable_text": self.to_searchable_text()
        }
    
    def to_searchable_text(self) -> str:
        """Create searchable text representation."""
        parts = [self.title, self.context]
        parts.extend(self.headers)
        for row in self.rows:
            parts.extend(row)
        return " ".join(filter(None, parts))


@dataclass
class ExtractedDiagram:
    """A diagram/figure extracted from a document."""
    id: str
    title: str
    caption: str
    page: int
    diagram_type: str  # "flow", "sequence", "state_machine", "architecture"
    description: str  # AI-generated or extracted description
    elements: List[str]  # Extracted text elements from diagram
    references: List[str]  # Sections/figures it references
    
    def to_text(self) -> str:
        """Convert diagram to text for embedding."""
        parts = [
            f"[DIAGRAM: {self.title}]",
            f"Type: {self.diagram_type}",
            f"Caption: {self.caption}",
            f"Description: {self.description}",
        ]
        if self.elements:
            parts.append(f"Elements: {', '.join(self.elements)}")
        return "\n".join(parts)


@dataclass
class ExtractedRequirement:
    """A requirement extracted with its hierarchy."""
    id: str
    requirement_id: str  # e.g., "REQ-4.3.2.1"
    text: str
    level: int  # Hierarchy level (1=chapter, 2=section, etc.)
    parent_id: Optional[str]
    children_ids: List[str]
    cross_references: List[str]  # References to other sections
    keywords: List[str]  # EMV keywords (SHALL, MUST, MAY)
    
    @property
    def is_mandatory(self) -> bool:
        return any(kw in self.text.upper() for kw in ["SHALL", "MUST", "REQUIRED"])


@dataclass 
class EnhancedChunk:
    """Enhanced chunk with rich metadata."""
    id: str
    document_id: str
    content: str
    content_type: ContentType
    chunk_index: int
    
    # Structural metadata
    section_hierarchy: List[str]  # ["4. Security", "4.3 Cryptograms", "4.3.2 ARQC"]
    page_start: int
    page_end: int
    
    # Semantic metadata
    keywords: List[str]
    entities: List[str]  # EMV entities (ARQC, TVR, AIP, etc.)
    
    # Relationships
    cross_references: List[str]
    related_tables: List[str]
    related_diagrams: List[str]
    
    # For retrieval
    embedding: Optional[List[float]] = None
    
    # Structured content (for tables/code)
    structured_data: Optional[Dict] = None


@dataclass
class EnhancedDocument:
    """Document with full structural representation."""
    id: str
    file_path: Path
    file_name: str
    title: str
    version: str
    
    # Content
    chunks: List[EnhancedChunk]
    tables: List[ExtractedTable]
    diagrams: List[ExtractedDiagram]
    requirements: List[ExtractedRequirement]
    
    # Structure
    sections: Dict[str, str]  # section_id -> title
    section_hierarchy: Dict[str, List[str]]  # parent -> children
    
    # Cross-references graph
    references: List[Tuple[str, str, str]]  # (source, target, type)
    
    # Metadata
    word_count: int
    page_count: int
    table_count: int
    diagram_count: int


class EnhancedDocumentProcessor:
    """
    Production-grade document processor for payment specifications.
    
    Features:
    - Table extraction with structure preservation
    - Diagram detection and description
    - Hierarchical section parsing
    - Cross-reference extraction
    - EMV entity recognition
    - Multi-modal output (text chunks + structured data)
    """
    
    # EMV-specific patterns
    EMV_ENTITIES = [
        "ARQC", "ARPC", "TC", "AAC", "ATC", "AIP", "AFL", "TVR", "TSI", "CVR",
        "CVM", "CVV", "CVC", "PAN", "PSN", "AID", "RID", "PIX", "PDOL", "CDOL",
        "DDOL", "TDOL", "IAC", "TAC", "GAC", "GPO", "DDA", "SDA", "CDA", "fDDA",
        "ODA", "PIN", "MAC", "APDU", "TLV", "BER", "FCI", "ADF", "PSE", "PPSE"
    ]
    
    TLV_TAG_PATTERN = re.compile(r'\b([0-9A-F]{2}|[0-9A-F]{4}|9F[0-9A-F]{2}|DF[0-9A-F]{2})\b')
    SECTION_PATTERN = re.compile(r'^(\d+(?:\.\d+)*)\s+(.+)$', re.MULTILINE)
    REQUIREMENT_KEYWORDS = ["SHALL", "MUST", "SHOULD", "MAY", "REQUIRED", "OPTIONAL"]
    
    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        extract_tables: bool = True,
        extract_diagrams: bool = True,
        use_vision_model: bool = False,
        embedding_model=None
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.extract_tables = extract_tables
        self.extract_diagrams = extract_diagrams
        self.use_vision_model = use_vision_model
        self.embedding_model = embedding_model
        
        logger.info("Enhanced Document Processor initialized")
    
    def process(
        self,
        file_path: Path,
        metadata: Optional[Dict] = None
    ) -> EnhancedDocument:
        """
        Process a document with full structure extraction.
        """
        file_path = Path(file_path)
        logger.info(f"Processing document: {file_path.name}")
        
        # Extract raw content based on file type
        suffix = file_path.suffix.lower()
        
        if suffix == ".pdf":
            content, pages, tables, diagrams = self._extract_pdf_enhanced(file_path)
        elif suffix in [".md", ".txt"]:
            content = file_path.read_text(encoding="utf-8")
            pages = [{"page": 1, "content": content}]
            tables = self._extract_tables_from_text(content)
            diagrams = []
        else:
            raise ValueError(f"Unsupported file type: {suffix}")
        
        # Parse document structure
        sections = self._parse_sections(content)
        requirements = self._extract_requirements(content, sections)
        cross_refs = self._extract_cross_references(content)
        
        # Create enhanced chunks
        chunks = self._create_enhanced_chunks(
            content=content,
            pages=pages,
            sections=sections,
            tables=tables,
            diagrams=diagrams
        )
        
        # Generate embeddings
        if self.embedding_model:
            self._generate_embeddings(chunks)
        
        # Build document
        document = EnhancedDocument(
            id=str(uuid.uuid4()),
            file_path=file_path,
            file_name=file_path.name,
            title=metadata.get("title", file_path.stem) if metadata else file_path.stem,
            version=metadata.get("version", "1.0") if metadata else "1.0",
            chunks=chunks,
            tables=tables,
            diagrams=diagrams,
            requirements=requirements,
            sections={s["id"]: s["title"] for s in sections},
            section_hierarchy=self._build_section_hierarchy(sections),
            references=cross_refs,
            word_count=len(content.split()),
            page_count=len(pages),
            table_count=len(tables),
            diagram_count=len(diagrams)
        )
        
        logger.info(
            f"Document processed: {len(chunks)} chunks, "
            f"{len(tables)} tables, {len(diagrams)} diagrams, "
            f"{len(requirements)} requirements"
        )
        
        return document
    
    def _extract_pdf_enhanced(
        self,
        file_path: Path
    ) -> Tuple[str, List[Dict], List[ExtractedTable], List[ExtractedDiagram]]:
        """
        Extract content from PDF with table and diagram detection.
        """
        tables = []
        diagrams = []
        pages = []
        
        try:
            # Try pdfplumber for better table extraction
            import pdfplumber
            
            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    page_content = {
                        "page": page_num + 1,
                        "content": page.extract_text() or ""
                    }
                    pages.append(page_content)
                    
                    # Extract tables with structure
                    if self.extract_tables:
                        page_tables = page.extract_tables()
                        for i, table_data in enumerate(page_tables or []):
                            if table_data and len(table_data) > 1:
                                table = self._parse_table(
                                    table_data,
                                    page_num + 1,
                                    i,
                                    page_content["content"]
                                )
                                if table:
                                    tables.append(table)
                    
                    # Detect diagrams (images/figures)
                    if self.extract_diagrams:
                        for img in page.images:
                            diagram = self._extract_diagram_info(
                                img, page_num + 1, page_content["content"]
                            )
                            if diagram:
                                diagrams.append(diagram)
            
            full_content = "\n\n".join(p["content"] for p in pages)
            return full_content, pages, tables, diagrams
            
        except ImportError:
            logger.warning("pdfplumber not available, falling back to basic extraction")
            return self._extract_pdf_basic(file_path)
    
    def _extract_pdf_basic(self, file_path: Path) -> Tuple[str, List, List, List]:
        """Basic PDF extraction fallback."""
        try:
            import pypdf
            
            pages = []
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                for i, page in enumerate(reader.pages):
                    text = page.extract_text() or ""
                    pages.append({"page": i + 1, "content": text})
            
            content = "\n\n".join(p["content"] for p in pages)
            tables = self._extract_tables_from_text(content)
            
            return content, pages, tables, []
            
        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            raise
    
    def _parse_table(
        self,
        table_data: List[List],
        page: int,
        index: int,
        context: str
    ) -> Optional[ExtractedTable]:
        """Parse extracted table data into structured format."""
        if not table_data or len(table_data) < 2:
            return None
        
        # Clean table data
        cleaned_rows = []
        for row in table_data:
            cleaned_row = [str(cell).strip() if cell else "" for cell in row]
            if any(cleaned_row):  # Skip empty rows
                cleaned_rows.append(cleaned_row)
        
        if len(cleaned_rows) < 2:
            return None
        
        # First row is typically header
        headers = cleaned_rows[0]
        rows = cleaned_rows[1:]
        
        # Detect table type
        table_type = self._detect_table_type(headers, rows)
        
        # Extract title from context
        title = self._extract_table_title(context, page, index)
        
        return ExtractedTable(
            id=f"table_{page}_{index}",
            title=title,
            headers=headers,
            rows=rows,
            raw_cells=[],  # Could populate for complex tables
            context=context[:200] if context else "",
            page=page,
            table_type=table_type
        )
    
    def _detect_table_type(self, headers: List[str], rows: List[List[str]]) -> str:
        """Detect the type of table based on headers and content."""
        headers_lower = [h.lower() for h in headers]
        
        # TLV Tag table
        if any("tag" in h for h in headers_lower) and any("length" in h or "format" in h for h in headers_lower):
            return "tlv_tags"
        
        # Bit mapping table
        if any("bit" in h or "b1" in h or "b8" in h for h in headers_lower):
            return "bit_mapping"
        
        # APDU table
        if any("cla" in h or "ins" in h or "apdu" in h for h in headers_lower):
            return "apdu"
        
        # Check content for TLV tags
        for row in rows[:5]:
            for cell in row:
                if self.TLV_TAG_PATTERN.match(cell):
                    return "tlv_tags"
        
        return "general"
    
    def _extract_table_title(self, context: str, page: int, index: int) -> str:
        """Extract table title from surrounding context."""
        # Look for "Table X" or "Table X.Y" patterns
        table_pattern = re.compile(r'Table\s+(\d+(?:\.\d+)?)[:\s]+([^\n]+)', re.IGNORECASE)
        match = table_pattern.search(context)
        
        if match:
            return f"Table {match.group(1)}: {match.group(2).strip()}"
        
        return f"Table on page {page} ({index + 1})"
    
    def _extract_tables_from_text(self, content: str) -> List[ExtractedTable]:
        """Extract tables from markdown or text content."""
        tables = []
        
        # Markdown table pattern
        md_table_pattern = re.compile(
            r'(?:^|\n)(\|[^\n]+\|)\n(\|[-:\s|]+\|)\n((?:\|[^\n]+\|\n?)+)',
            re.MULTILINE
        )
        
        for i, match in enumerate(md_table_pattern.finditer(content)):
            header_row = match.group(1)
            data_rows = match.group(3)
            
            headers = [cell.strip() for cell in header_row.split('|')[1:-1]]
            rows = []
            for row_text in data_rows.strip().split('\n'):
                row = [cell.strip() for cell in row_text.split('|')[1:-1]]
                if row:
                    rows.append(row)
            
            if headers and rows:
                tables.append(ExtractedTable(
                    id=f"table_md_{i}",
                    title=f"Table {i + 1}",
                    headers=headers,
                    rows=rows,
                    raw_cells=[],
                    context="",
                    page=1,
                    table_type=self._detect_table_type(headers, rows)
                ))
        
        return tables
    
    def _extract_diagram_info(
        self,
        img: Dict,
        page: int,
        context: str
    ) -> Optional[ExtractedDiagram]:
        """Extract diagram information from an image."""
        # Look for figure caption in context
        figure_pattern = re.compile(
            r'Figure\s+(\d+(?:\.\d+)?)[:\s]+([^\n]+)',
            re.IGNORECASE
        )
        
        match = figure_pattern.search(context)
        
        if match:
            title = f"Figure {match.group(1)}"
            caption = match.group(2).strip()
        else:
            title = f"Figure on page {page}"
            caption = ""
        
        # Detect diagram type from caption/context
        diagram_type = self._detect_diagram_type(caption + " " + context)
        
        # Generate description (could use vision model here)
        description = self._generate_diagram_description(
            title, caption, diagram_type, context
        )
        
        return ExtractedDiagram(
            id=f"diagram_{page}_{img.get('name', 'unknown')}",
            title=title,
            caption=caption,
            page=page,
            diagram_type=diagram_type,
            description=description,
            elements=[],
            references=[]
        )
    
    def _detect_diagram_type(self, text: str) -> str:
        """Detect the type of diagram from surrounding text."""
        text_lower = text.lower()
        
        if any(kw in text_lower for kw in ["flow", "process", "step"]):
            return "flow"
        elif any(kw in text_lower for kw in ["sequence", "message", "exchange"]):
            return "sequence"
        elif any(kw in text_lower for kw in ["state", "machine", "transition"]):
            return "state_machine"
        elif any(kw in text_lower for kw in ["architecture", "component", "system"]):
            return "architecture"
        
        return "general"
    
    def _generate_diagram_description(
        self,
        title: str,
        caption: str,
        diagram_type: str,
        context: str
    ) -> str:
        """Generate a text description of the diagram."""
        # If vision model available, use it
        if self.use_vision_model:
            # TODO: Implement vision model description
            pass
        
        # Otherwise, create description from context
        description_parts = [
            f"This {diagram_type} diagram",
            f"titled '{title}'" if title else "",
            f"shows {caption}" if caption else "",
        ]
        
        # Extract any referenced elements from context
        entities = self._extract_emv_entities(context[:500])
        if entities:
            description_parts.append(f"Related entities: {', '.join(entities[:5])}")
        
        return " ".join(filter(None, description_parts))
    
    def _parse_sections(self, content: str) -> List[Dict]:
        """Parse document into hierarchical sections."""
        sections = []
        
        for match in self.SECTION_PATTERN.finditer(content):
            section_id = match.group(1)
            section_title = match.group(2).strip()
            level = section_id.count('.') + 1
            
            sections.append({
                "id": section_id,
                "title": section_title,
                "level": level,
                "start": match.start(),
                "end": match.end()
            })
        
        # Sort by position
        sections.sort(key=lambda s: s["start"])
        
        return sections
    
    def _build_section_hierarchy(self, sections: List[Dict]) -> Dict[str, List[str]]:
        """Build parent-child relationships between sections."""
        hierarchy = {}
        
        for section in sections:
            section_id = section["id"]
            parts = section_id.split(".")
            
            if len(parts) > 1:
                parent_id = ".".join(parts[:-1])
                if parent_id not in hierarchy:
                    hierarchy[parent_id] = []
                hierarchy[parent_id].append(section_id)
        
        return hierarchy
    
    def _extract_requirements(
        self,
        content: str,
        sections: List[Dict]
    ) -> List[ExtractedRequirement]:
        """Extract requirements with SHALL/MUST/MAY keywords."""
        requirements = []
        
        # Pattern for requirement sentences
        req_pattern = re.compile(
            r'([^.]*\b(SHALL|MUST|SHOULD|MAY|REQUIRED|OPTIONAL)\b[^.]*\.)',
            re.IGNORECASE
        )
        
        current_section = None
        for match in req_pattern.finditer(content):
            req_text = match.group(1).strip()
            
            # Find which section this belongs to
            for section in sections:
                if section["start"] <= match.start():
                    current_section = section
            
            requirements.append(ExtractedRequirement(
                id=str(uuid.uuid4()),
                requirement_id=f"REQ-{current_section['id'] if current_section else 'unknown'}",
                text=req_text,
                level=current_section["level"] if current_section else 1,
                parent_id=current_section["id"] if current_section else None,
                children_ids=[],
                cross_references=self._find_cross_refs_in_text(req_text),
                keywords=[kw for kw in self.REQUIREMENT_KEYWORDS if kw in req_text.upper()]
            ))
        
        return requirements
    
    def _extract_cross_references(self, content: str) -> List[Tuple[str, str, str]]:
        """Extract cross-references between sections."""
        references = []
        
        # Pattern for "see Section X.Y" or "as defined in X.Y"
        ref_pattern = re.compile(
            r'(?:see|refer to|as defined in|per)\s+(?:Section\s+)?(\d+(?:\.\d+)*)',
            re.IGNORECASE
        )
        
        # Find current section for each reference
        sections = self._parse_sections(content)
        
        for match in ref_pattern.finditer(content):
            target = match.group(1)
            
            # Find source section
            source = None
            for section in sections:
                if section["start"] <= match.start():
                    source = section["id"]
            
            if source and source != target:
                references.append((source, target, "references"))
        
        return references
    
    def _find_cross_refs_in_text(self, text: str) -> List[str]:
        """Find cross-references within a text segment."""
        refs = []
        ref_pattern = re.compile(r'(?:Section\s+)?(\d+(?:\.\d+)+)')
        
        for match in ref_pattern.finditer(text):
            refs.append(match.group(1))
        
        return refs
    
    def _extract_emv_entities(self, text: str) -> List[str]:
        """Extract EMV-specific entities from text."""
        found = []
        text_upper = text.upper()
        
        for entity in self.EMV_ENTITIES:
            if entity in text_upper:
                found.append(entity)
        
        # Also find TLV tags
        for match in self.TLV_TAG_PATTERN.finditer(text.upper()):
            tag = match.group(1)
            if tag not in found:
                found.append(tag)
        
        return found
    
    def _create_enhanced_chunks(
        self,
        content: str,
        pages: List[Dict],
        sections: List[Dict],
        tables: List[ExtractedTable],
        diagrams: List[ExtractedDiagram]
    ) -> List[EnhancedChunk]:
        """Create enhanced chunks with full metadata."""
        chunks = []
        chunk_index = 0
        
        # First, create table chunks (keep tables intact)
        for table in tables:
            table_text = table.to_markdown()
            
            chunk = EnhancedChunk(
                id=str(uuid.uuid4()),
                document_id="",  # Set later
                content=table_text,
                content_type=ContentType.TABLE,
                chunk_index=chunk_index,
                section_hierarchy=self._get_section_hierarchy_at_page(sections, table.page),
                page_start=table.page,
                page_end=table.page,
                keywords=self._extract_keywords(table_text),
                entities=self._extract_emv_entities(table_text),
                cross_references=[],
                related_tables=[table.id],
                related_diagrams=[],
                structured_data=table.to_structured()
            )
            chunks.append(chunk)
            chunk_index += 1
        
        # Create diagram chunks
        for diagram in diagrams:
            diagram_text = diagram.to_text()
            
            chunk = EnhancedChunk(
                id=str(uuid.uuid4()),
                document_id="",
                content=diagram_text,
                content_type=ContentType.DIAGRAM,
                chunk_index=chunk_index,
                section_hierarchy=self._get_section_hierarchy_at_page(sections, diagram.page),
                page_start=diagram.page,
                page_end=diagram.page,
                keywords=self._extract_keywords(diagram_text),
                entities=self._extract_emv_entities(diagram_text),
                cross_references=diagram.references,
                related_tables=[],
                related_diagrams=[diagram.id],
                structured_data=None
            )
            chunks.append(chunk)
            chunk_index += 1
        
        # Create text chunks (excluding already-processed tables)
        text_chunks = self._chunk_text_semantically(content, sections)
        
        for text_content, section_info, page_range in text_chunks:
            # Skip if this is primarily table content
            if self._is_table_content(text_content):
                continue
            
            # Sanitize text
            clean_text = self._sanitize_text(text_content)
            if not clean_text or len(clean_text) < 50:
                continue
            
            # Detect content type
            content_type = self._detect_content_type(clean_text)
            
            chunk = EnhancedChunk(
                id=str(uuid.uuid4()),
                document_id="",
                content=clean_text,
                content_type=content_type,
                chunk_index=chunk_index,
                section_hierarchy=section_info,
                page_start=page_range[0],
                page_end=page_range[1],
                keywords=self._extract_keywords(clean_text),
                entities=self._extract_emv_entities(clean_text),
                cross_references=self._find_cross_refs_in_text(clean_text),
                related_tables=self._find_related_tables(clean_text, tables),
                related_diagrams=self._find_related_diagrams(clean_text, diagrams),
                structured_data=None
            )
            chunks.append(chunk)
            chunk_index += 1
        
        return chunks
    
    def _chunk_text_semantically(
        self,
        content: str,
        sections: List[Dict]
    ) -> List[Tuple[str, List[str], Tuple[int, int]]]:
        """Chunk text based on semantic sections, not arbitrary splits."""
        chunks = []
        
        if not sections:
            # Fall back to simple chunking
            simple_chunks = self._simple_chunk(content)
            return [(c, [], (1, 1)) for c in simple_chunks]
        
        # Chunk by section, respecting hierarchy
        for i, section in enumerate(sections):
            section_start = section["end"]  # After the header
            section_end = sections[i + 1]["start"] if i + 1 < len(sections) else len(content)
            
            section_content = content[section_start:section_end].strip()
            
            if not section_content:
                continue
            
            # Build section hierarchy
            hierarchy = self._build_hierarchy_path(section, sections)
            
            # If section is too large, split it
            if len(section_content) > self.chunk_size * 2:
                sub_chunks = self._simple_chunk(section_content)
                for sub_chunk in sub_chunks:
                    chunks.append((sub_chunk, hierarchy, (1, 1)))  # Page estimation
            else:
                chunks.append((section_content, hierarchy, (1, 1)))
        
        return chunks
    
    def _build_hierarchy_path(self, section: Dict, all_sections: List[Dict]) -> List[str]:
        """Build full hierarchy path for a section."""
        path = []
        section_id = section["id"]
        
        # Add parent sections
        parts = section_id.split(".")
        for i in range(len(parts)):
            parent_id = ".".join(parts[:i+1])
            for s in all_sections:
                if s["id"] == parent_id:
                    path.append(f"{s['id']} {s['title']}")
                    break
        
        return path
    
    def _simple_chunk(self, content: str) -> List[str]:
        """Simple chunking fallback."""
        chunks = []
        
        # Split by paragraphs first
        paragraphs = content.split("\n\n")
        current_chunk = ""
        
        for para in paragraphs:
            if len(current_chunk) + len(para) < self.chunk_size:
                current_chunk += "\n\n" + para if current_chunk else para
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = para
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def _get_section_hierarchy_at_page(
        self,
        sections: List[Dict],
        page: int
    ) -> List[str]:
        """Get section hierarchy for a given page."""
        # Simplified - in production, would map page numbers properly
        if sections:
            return [f"{sections[0]['id']} {sections[0]['title']}"]
        return []
    
    def _is_table_content(self, text: str) -> bool:
        """Check if text is primarily table content."""
        lines = text.strip().split("\n")
        pipe_lines = sum(1 for line in lines if "|" in line)
        return pipe_lines > len(lines) * 0.5
    
    def _detect_content_type(self, text: str) -> ContentType:
        """Detect the type of content."""
        text_upper = text.upper()
        
        if any(kw in text_upper for kw in self.REQUIREMENT_KEYWORDS):
            return ContentType.REQUIREMENT
        
        if "```" in text or re.search(r'[A-F0-9]{8,}', text):
            return ContentType.CODE
        
        if any(entity in text_upper for entity in self.EMV_ENTITIES[:10]):
            return ContentType.DEFINITION
        
        return ContentType.TEXT
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract keywords from text."""
        keywords = []
        
        # EMV entities
        keywords.extend(self._extract_emv_entities(text))
        
        # Requirement keywords
        for kw in self.REQUIREMENT_KEYWORDS:
            if kw in text.upper():
                keywords.append(kw)
        
        return list(set(keywords))
    
    def _find_related_tables(
        self,
        text: str,
        tables: List[ExtractedTable]
    ) -> List[str]:
        """Find tables related to this text chunk."""
        related = []
        
        for table in tables:
            # Check if table is referenced
            if table.title and table.title.lower() in text.lower():
                related.append(table.id)
            elif any(header.lower() in text.lower() for header in table.headers):
                related.append(table.id)
        
        return related
    
    def _find_related_diagrams(
        self,
        text: str,
        diagrams: List[ExtractedDiagram]
    ) -> List[str]:
        """Find diagrams related to this text chunk."""
        related = []
        
        for diagram in diagrams:
            if diagram.title and diagram.title.lower() in text.lower():
                related.append(diagram.id)
        
        return related
    
    def _sanitize_text(self, text: str) -> str:
        """Sanitize text for embedding."""
        if not text:
            return ""
        
        # Remove null bytes and control characters
        text = text.replace('\x00', '')
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        
        # Normalize whitespace
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r'[ \t]{3,}', '  ', text)
        
        return text.strip()
    
    def _generate_embeddings(self, chunks: List[EnhancedChunk]):
        """Generate embeddings for all chunks."""
        logger.info(f"Generating embeddings for {len(chunks)} chunks")
        
        for i, chunk in enumerate(chunks):
            try:
                # For tables, embed both markdown and searchable text
                if chunk.content_type == ContentType.TABLE and chunk.structured_data:
                    embed_text = chunk.structured_data.get("searchable_text", chunk.content)
                else:
                    embed_text = chunk.content
                
                chunk.embedding = self.embedding_model.embed(embed_text)
                
            except Exception as e:
                logger.warning(f"Failed to embed chunk {i}: {e}")
                # Try simplified version
                try:
                    simple_text = ' '.join(re.findall(r'\b\w+\b', chunk.content))[:2000]
                    if simple_text:
                        chunk.embedding = self.embedding_model.embed(simple_text)
                except:
                    pass
