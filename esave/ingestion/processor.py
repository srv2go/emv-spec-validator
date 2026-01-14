"""
Document Processor

Handles document parsing, chunking, and embedding generation.
"""

import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from loguru import logger


class DocumentProcessor:
    """
    Processes documents for ingestion into the knowledge base.
    
    Supports:
    - PDF documents
    - Word documents (.docx)
    - Text files (.txt, .md)
    - XML files
    """
    
    def __init__(
        self,
        chunk_size: int = 1024,
        chunk_overlap: int = 128,
        embedding_model=None
    ):
        """
        Initialize the document processor.
        
        Args:
            chunk_size: Maximum chunk size in characters
            chunk_overlap: Overlap between chunks
            embedding_model: Optional embedding model for generating embeddings
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embedding_model = embedding_model
        
        logger.debug(f"Document processor initialized (chunk_size={chunk_size})")
    
    def process(
        self,
        file_path: Path,
        document_type=None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Process a document file.
        
        Args:
            file_path: Path to the document
            document_type: Type of document
            metadata: Optional additional metadata
            
        Returns:
            Document object with chunks
        """
        from esave.core.models import Document, DocumentMetadata, DocumentType, Chunk
        
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")
        
        logger.info(f"Processing document: {file_path.name}")
        
        # Extract content based on file type
        suffix = file_path.suffix.lower()
        
        if suffix == ".pdf":
            content, page_count = self._extract_pdf(file_path)
        elif suffix in [".docx", ".doc"]:
            content, page_count = self._extract_docx(file_path)
        elif suffix in [".txt", ".md"]:
            content, page_count = self._extract_text(file_path)
        elif suffix == ".xml":
            content, page_count = self._extract_xml(file_path)
        else:
            raise ValueError(f"Unsupported file type: {suffix}")
        
        # Create document metadata
        doc_metadata = DocumentMetadata(
            title=metadata.get("title", file_path.stem) if metadata else file_path.stem,
            version=metadata.get("version") if metadata else None,
            document_type=document_type or DocumentType.SPECIFICATION,
            page_count=page_count,
            word_count=len(content.split()),
            tags=metadata.get("tags", []) if metadata else []
        )
        
        # Calculate checksum
        checksum = hashlib.md5(content.encode()).hexdigest()
        
        # Create chunks
        chunks = self._create_chunks(content, str(uuid.uuid4()))
        
        # Generate embeddings if model available
        if self.embedding_model and chunks:
            logger.debug(f"Generating embeddings for {len(chunks)} chunks")
            failed_chunks = []
            
            for i, chunk in enumerate(chunks):
                try:
                    chunk.embedding = self.embedding_model.embed(chunk.content)
                except Exception as e:
                    failed_chunks.append((i, chunk.id, str(e)[:100]))
                    # Try with a simplified version of the content
                    try:
                        # Extract just alphanumeric words
                        import re
                        simple_content = ' '.join(re.findall(r'\b\w+\b', chunk.content))[:2000]
                        if simple_content and len(simple_content) > 50:
                            chunk.embedding = self.embedding_model.embed(simple_content)
                            logger.debug(f"Chunk {i} embedded with simplified content")
                        else:
                            logger.warning(f"Skipping chunk {i} - cannot embed")
                    except Exception as e2:
                        logger.warning(f"Failed to embed chunk {chunk.id} even with simplification: {e2}")
            
            if failed_chunks:
                logger.warning(
                    f"Failed to embed {len(failed_chunks)}/{len(chunks)} chunks. "
                    f"First failure: chunk {failed_chunks[0][0]}"
                )
        
        # Create document
        document = Document(
            file_path=file_path,
            file_name=file_path.name,
            file_type=suffix,
            content=content,
            chunks=chunks,
            metadata=doc_metadata,
            checksum=checksum
        )
        
        logger.info(f"Document processed: {len(chunks)} chunks, {doc_metadata.word_count} words")
        
        return document
    
    def _extract_pdf(self, file_path: Path) -> tuple[str, int]:
        """Extract text from PDF."""
        try:
            import pypdf
            
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                pages = []
                
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        pages.append(text)
                
                return "\n\n".join(pages), len(reader.pages)
                
        except ImportError:
            logger.warning("pypdf not installed, trying pdfplumber")
            
            try:
                import pdfplumber
                
                with pdfplumber.open(file_path) as pdf:
                    pages = []
                    for page in pdf.pages:
                        text = page.extract_text()
                        if text:
                            pages.append(text)
                    
                    return "\n\n".join(pages), len(pdf.pages)
                    
            except ImportError:
                raise ImportError(
                    "No PDF library available. Install with: "
                    "pip install pypdf or pip install pdfplumber"
                )
    
    def _extract_docx(self, file_path: Path) -> tuple[str, int]:
        """Extract text from Word document."""
        try:
            from docx import Document as DocxDocument
            
            doc = DocxDocument(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            
            # Estimate page count (rough approximation)
            total_chars = sum(len(p) for p in paragraphs)
            page_count = max(1, total_chars // 3000)
            
            return "\n\n".join(paragraphs), page_count
            
        except ImportError:
            raise ImportError(
                "python-docx not installed. Install with: pip install python-docx"
            )
    
    def _extract_text(self, file_path: Path) -> tuple[str, int]:
        """Extract text from plain text file."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        
        # Estimate page count
        page_count = max(1, len(content) // 3000)
        
        return content, page_count
    
    def _extract_xml(self, file_path: Path) -> tuple[str, int]:
        """Extract text from XML file."""
        try:
            import xml.etree.ElementTree as ET
            
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            # Extract all text content
            texts = []
            for elem in root.iter():
                if elem.text and elem.text.strip():
                    texts.append(elem.text.strip())
                if elem.tail and elem.tail.strip():
                    texts.append(elem.tail.strip())
            
            content = "\n".join(texts)
            page_count = max(1, len(content) // 3000)
            
            return content, page_count
            
        except Exception as e:
            logger.warning(f"XML parsing failed, treating as text: {e}")
            return self._extract_text(file_path)
    
    def _create_chunks(
        self,
        content: str,
        document_id: str
    ) -> List:
        """
        Create chunks from document content.
        
        Uses semantic chunking with section awareness.
        """
        from esave.core.models import Chunk
        
        chunks = []
        
        # Try to split by sections first
        sections = self._identify_sections(content)
        
        if sections:
            # Chunk each section separately
            chunk_index = 0
            for section_title, section_content in sections:
                section_chunks = self._chunk_text(section_content)
                
                for chunk_text in section_chunks:
                    # Sanitize chunk text before creating
                    clean_text = self._sanitize_text(chunk_text)
                    if clean_text:  # Only add non-empty chunks
                        chunks.append(Chunk(
                            document_id=document_id,
                            content=clean_text,
                            chunk_index=chunk_index,
                            section_title=section_title,
                            metadata={"section": section_title}
                        ))
                        chunk_index += 1
        else:
            # Simple chunking
            text_chunks = self._chunk_text(content)
            
            chunk_index = 0
            for chunk_text in text_chunks:
                # Sanitize chunk text before creating
                clean_text = self._sanitize_text(chunk_text)
                if clean_text:  # Only add non-empty chunks
                    chunks.append(Chunk(
                        document_id=document_id,
                        content=clean_text,
                        chunk_index=chunk_index,
                        metadata={}
                    ))
                    chunk_index += 1
        
        return chunks
    
    def _sanitize_text(self, text: str) -> str:
        """
        Sanitize text for embedding.
        
        Removes problematic characters that cause Ollama 500 errors.
        """
        if not text:
            return ""
        
        # Remove null bytes
        text = text.replace('\x00', '')
        
        # Remove other control characters (keep newlines and tabs)
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t\r')
        
        # Normalize whitespace
        text = '\r\n'.join(line for line in text.split('\r\n'))
        text = '\n'.join(line for line in text.split('\n'))
        
        # Remove excessive whitespace
        import re
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r'[ \t]{3,}', '  ', text)
        
        # Strip leading/trailing whitespace
        text = text.strip()
        
        # Ensure minimum content
        if len(text) < 10:
            return ""
        
        # Truncate very long chunks (Ollama has limits)
        max_chars = 6000
        if len(text) > max_chars:
            # Try to truncate at sentence boundary
            truncated = text[:max_chars]
            last_period = truncated.rfind('.')
            if last_period > max_chars * 0.8:
                text = truncated[:last_period + 1]
            else:
                text = truncated + "..."
        
        return text
    
    def _identify_sections(self, content: str) -> List[tuple[str, str]]:
        """Identify document sections."""
        sections = []
        
        # Pattern for section headers (numbered or titled)
        section_patterns = [
            r'^(\d+(?:\.\d+)*)\s+([A-Z][^\n]+)',  # Numbered sections
            r'^(#+)\s+([^\n]+)',  # Markdown headers
            r'^([A-Z][A-Z\s]+)$'  # All-caps headers
        ]
        
        lines = content.split("\n")
        current_section = "Introduction"
        current_content = []
        
        for line in lines:
            is_header = False
            
            for pattern in section_patterns:
                match = re.match(pattern, line.strip())
                if match:
                    # Save previous section
                    if current_content:
                        sections.append((current_section, "\n".join(current_content)))
                    
                    # Start new section
                    if len(match.groups()) >= 2:
                        current_section = f"{match.group(1)} {match.group(2)}"
                    else:
                        current_section = match.group(1)
                    
                    current_content = []
                    is_header = True
                    break
            
            if not is_header:
                current_content.append(line)
        
        # Add final section
        if current_content:
            sections.append((current_section, "\n".join(current_content)))
        
        return sections if len(sections) > 1 else []
    
    def _chunk_text(self, text: str) -> List[str]:
        """Split text into chunks with overlap."""
        chunks = []
        
        # Clean text
        text = re.sub(r'\s+', ' ', text).strip()
        
        if len(text) <= self.chunk_size:
            return [text] if text else []
        
        # Split by sentences for better semantic boundaries
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        current_chunk = []
        current_length = 0
        
        for sentence in sentences:
            sentence_length = len(sentence)
            
            if current_length + sentence_length > self.chunk_size and current_chunk:
                # Save current chunk
                chunks.append(" ".join(current_chunk))
                
                # Start new chunk with overlap
                overlap_start = max(0, len(current_chunk) - 2)
                current_chunk = current_chunk[overlap_start:]
                current_length = sum(len(s) for s in current_chunk) + len(current_chunk)
            
            current_chunk.append(sentence)
            current_length += sentence_length + 1
        
        # Add final chunk
        if current_chunk:
            chunks.append(" ".join(current_chunk))
        
        return chunks
    
    def process_directory(
        self,
        directory_path: Path,
        document_type=None,
        recursive: bool = True
    ) -> List:
        """Process all documents in a directory."""
        directory_path = Path(directory_path)
        documents = []
        
        # Supported extensions
        extensions = [".pdf", ".docx", ".doc", ".txt", ".md", ".xml"]
        
        # Get files
        files = []
        for ext in extensions:
            if recursive:
                files.extend(directory_path.rglob(f"*{ext}"))
            else:
                files.extend(directory_path.glob(f"*{ext}"))
        
        logger.info(f"Found {len(files)} documents in {directory_path}")
        
        for file_path in files:
            try:
                doc = self.process(file_path, document_type)
                documents.append(doc)
            except Exception as e:
                logger.error(f"Failed to process {file_path}: {e}")
        
        return documents
