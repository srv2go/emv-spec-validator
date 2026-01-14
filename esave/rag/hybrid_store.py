"""
Hybrid Storage for Payment Specifications

Provides optimized storage for different content types:
- Structured tables → SQLite with JSON columns (precise queries)
- Text chunks → ChromaDB vectors (semantic search)
- Relationships → NetworkX graph (navigation)
- Diagrams → Metadata store with descriptions

This enables queries like:
- "What is tag 9F26?" → Table lookup
- "Explain ARQC generation" → Semantic search
- "What sections reference cryptograms?" → Graph traversal
"""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from loguru import logger

try:
    import networkx as nx
    HAS_NETWORKX = True
except ImportError:
    HAS_NETWORKX = False
    logger.warning("networkx not installed - graph features disabled")


class HybridStore:
    """
    Hybrid storage combining relational, vector, and graph databases.
    
    Storage strategy by content type:
    - Tables: SQLite (precise queries, structure preserved)
    - Text: ChromaDB (semantic similarity search)
    - Relationships: NetworkX graph (traversal, navigation)
    - Metadata: SQLite (fast lookups)
    """
    
    def __init__(
        self,
        base_path: str = "./data",
        vector_store=None
    ):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # SQLite for structured data
        self.db_path = self.base_path / "structured_data.db"
        self._init_sqlite()
        
        # Vector store for semantic search
        self.vector_store = vector_store
        
        # Graph for relationships
        if HAS_NETWORKX:
            self.graph = nx.DiGraph()
        else:
            self.graph = None
        
        logger.info(f"Hybrid store initialized at {self.base_path}")
    
    def _init_sqlite(self):
        """Initialize SQLite database with schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Documents table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                file_name TEXT,
                title TEXT,
                version TEXT,
                page_count INTEGER,
                table_count INTEGER,
                diagram_count INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata JSON
            )
        ''')
        
        # Tables table (stores extracted tables with structure)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS spec_tables (
                id TEXT PRIMARY KEY,
                document_id TEXT,
                title TEXT,
                table_type TEXT,
                headers JSON,
                page INTEGER,
                row_count INTEGER,
                searchable_text TEXT,
                structured_data JSON,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
        ''')
        
        # Table rows (for row-level queries)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS table_rows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_id TEXT,
                row_index INTEGER,
                row_data JSON,
                searchable_text TEXT,
                FOREIGN KEY (table_id) REFERENCES spec_tables(id)
            )
        ''')
        
        # TLV Tags (specialized for EMV)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tlv_tags (
                tag TEXT PRIMARY KEY,
                name TEXT,
                description TEXT,
                format TEXT,
                length TEXT,
                source_table_id TEXT,
                source_document_id TEXT,
                FOREIGN KEY (source_table_id) REFERENCES spec_tables(id)
            )
        ''')
        
        # Diagrams table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS diagrams (
                id TEXT PRIMARY KEY,
                document_id TEXT,
                title TEXT,
                caption TEXT,
                diagram_type TEXT,
                description TEXT,
                page INTEGER,
                elements JSON,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
        ''')
        
        # Requirements table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS requirements (
                id TEXT PRIMARY KEY,
                document_id TEXT,
                requirement_id TEXT,
                text TEXT,
                level INTEGER,
                is_mandatory BOOLEAN,
                keywords JSON,
                cross_references JSON,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
        ''')
        
        # Sections table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sections (
                id TEXT PRIMARY KEY,
                document_id TEXT,
                section_number TEXT,
                title TEXT,
                level INTEGER,
                parent_section TEXT,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
        ''')
        
        # Create indexes for fast lookup
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tables_type ON spec_tables(table_type)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tables_doc ON spec_tables(document_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tags_name ON tlv_tags(name)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reqs_mandatory ON requirements(is_mandatory)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sections_doc ON sections(document_id)')
        
        # Full-text search
        cursor.execute('''
            CREATE VIRTUAL TABLE IF NOT EXISTS fts_content
            USING fts5(
                content_id,
                content_type,
                document_id,
                text,
                tokenize='porter'
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_document(self, document) -> str:
        """
        Add an enhanced document to hybrid storage.
        
        Args:
            document: EnhancedDocument object
            
        Returns:
            Document ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Insert document metadata
            cursor.execute('''
                INSERT OR REPLACE INTO documents 
                (id, file_name, title, version, page_count, table_count, diagram_count, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                document.id,
                document.file_name,
                document.title,
                document.version,
                document.page_count,
                document.table_count,
                document.diagram_count,
                json.dumps({})
            ))
            
            # Insert tables
            for table in document.tables:
                self._add_table(cursor, document.id, table)
            
            # Insert diagrams
            for diagram in document.diagrams:
                self._add_diagram(cursor, document.id, diagram)
            
            # Insert requirements
            for req in document.requirements:
                self._add_requirement(cursor, document.id, req)
            
            # Insert sections
            for section_id, title in document.sections.items():
                self._add_section(cursor, document.id, section_id, title)
            
            # Add to graph
            if self.graph is not None:
                self._add_to_graph(document)
            
            # Add chunks to vector store
            if self.vector_store:
                self._add_chunks_to_vector_store(document)
            
            conn.commit()
            logger.info(f"Document {document.id} added to hybrid store")
            
            return document.id
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to add document: {e}")
            raise
        finally:
            conn.close()
    
    def _add_table(self, cursor, document_id: str, table):
        """Add a table to SQLite."""
        # Insert table
        cursor.execute('''
            INSERT OR REPLACE INTO spec_tables
            (id, document_id, title, table_type, headers, page, row_count, searchable_text, structured_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            table.id,
            document_id,
            table.title,
            table.table_type,
            json.dumps(table.headers),
            table.page,
            len(table.rows),
            table.to_searchable_text(),
            json.dumps(table.to_structured())
        ))
        
        # Insert individual rows
        for i, row in enumerate(table.rows):
            cursor.execute('''
                INSERT INTO table_rows (table_id, row_index, row_data, searchable_text)
                VALUES (?, ?, ?, ?)
            ''', (
                table.id,
                i,
                json.dumps(row),
                ' '.join(row)
            ))
        
        # If TLV tag table, extract tags
        if table.table_type == "tlv_tags":
            self._extract_tlv_tags(cursor, table, document_id)
        
        # Add to FTS
        cursor.execute('''
            INSERT INTO fts_content (content_id, content_type, document_id, text)
            VALUES (?, ?, ?, ?)
        ''', (table.id, 'table', document_id, table.to_searchable_text()))
    
    def _extract_tlv_tags(self, cursor, table, document_id: str):
        """Extract TLV tags from a tag table."""
        # Try to identify columns
        headers_lower = [h.lower() for h in table.headers]
        
        tag_col = next((i for i, h in enumerate(headers_lower) if 'tag' in h), None)
        name_col = next((i for i, h in enumerate(headers_lower) if 'name' in h or 'description' in h), None)
        format_col = next((i for i, h in enumerate(headers_lower) if 'format' in h or 'type' in h), None)
        length_col = next((i for i, h in enumerate(headers_lower) if 'length' in h or 'len' in h), None)
        
        if tag_col is None:
            return
        
        for row in table.rows:
            if tag_col < len(row):
                tag = row[tag_col].strip().upper()
                
                # Validate tag format
                if not tag or len(tag) < 2:
                    continue
                
                name = row[name_col] if name_col is not None and name_col < len(row) else ""
                fmt = row[format_col] if format_col is not None and format_col < len(row) else ""
                length = row[length_col] if length_col is not None and length_col < len(row) else ""
                
                cursor.execute('''
                    INSERT OR REPLACE INTO tlv_tags
                    (tag, name, description, format, length, source_table_id, source_document_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (tag, name, name, fmt, length, table.id, document_id))
    
    def _add_diagram(self, cursor, document_id: str, diagram):
        """Add a diagram to SQLite."""
        cursor.execute('''
            INSERT OR REPLACE INTO diagrams
            (id, document_id, title, caption, diagram_type, description, page, elements)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            diagram.id,
            document_id,
            diagram.title,
            diagram.caption,
            diagram.diagram_type,
            diagram.description,
            diagram.page,
            json.dumps(diagram.elements)
        ))
        
        # Add to FTS
        cursor.execute('''
            INSERT INTO fts_content (content_id, content_type, document_id, text)
            VALUES (?, ?, ?, ?)
        ''', (diagram.id, 'diagram', document_id, diagram.to_text()))
    
    def _add_requirement(self, cursor, document_id: str, req):
        """Add a requirement to SQLite."""
        cursor.execute('''
            INSERT OR REPLACE INTO requirements
            (id, document_id, requirement_id, text, level, is_mandatory, keywords, cross_references)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            req.id,
            document_id,
            req.requirement_id,
            req.text,
            req.level,
            req.is_mandatory,
            json.dumps(req.keywords),
            json.dumps(req.cross_references)
        ))
        
        # Add to FTS
        cursor.execute('''
            INSERT INTO fts_content (content_id, content_type, document_id, text)
            VALUES (?, ?, ?, ?)
        ''', (req.id, 'requirement', document_id, req.text))
    
    def _add_section(self, cursor, document_id: str, section_id: str, title: str):
        """Add a section to SQLite."""
        parts = section_id.split('.')
        level = len(parts)
        parent = '.'.join(parts[:-1]) if len(parts) > 1 else None
        
        cursor.execute('''
            INSERT OR REPLACE INTO sections
            (id, document_id, section_number, title, level, parent_section)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            f"{document_id}_{section_id}",
            document_id,
            section_id,
            title,
            level,
            parent
        ))
    
    def _add_to_graph(self, document):
        """Add document structure to graph."""
        if not HAS_NETWORKX or self.graph is None:
            return
        
        # Add document node
        self.graph.add_node(
            document.id,
            type='document',
            title=document.title
        )
        
        # Add section nodes and hierarchy
        for section_id, title in document.sections.items():
            node_id = f"{document.id}_{section_id}"
            self.graph.add_node(node_id, type='section', title=title, section_id=section_id)
            
            # Connect to document
            self.graph.add_edge(document.id, node_id, relationship='contains')
            
            # Connect to parent section
            parts = section_id.split('.')
            if len(parts) > 1:
                parent_id = f"{document.id}_{'.'.join(parts[:-1])}"
                if self.graph.has_node(parent_id):
                    self.graph.add_edge(parent_id, node_id, relationship='parent_of')
        
        # Add cross-references
        for source, target, rel_type in document.references:
            source_node = f"{document.id}_{source}"
            target_node = f"{document.id}_{target}"
            
            if self.graph.has_node(source_node) and self.graph.has_node(target_node):
                self.graph.add_edge(source_node, target_node, relationship=rel_type)
    
    def _add_chunks_to_vector_store(self, document):
        """Add text chunks to vector store."""
        if not self.vector_store:
            return
        
        for chunk in document.chunks:
            if chunk.embedding:
                try:
                    self.vector_store.add_chunk(
                        chunk_id=chunk.id,
                        content=chunk.content,
                        embedding=chunk.embedding,
                        metadata={
                            'document_id': document.id,
                            'content_type': chunk.content_type.value,
                            'section_hierarchy': chunk.section_hierarchy,
                            'entities': chunk.entities,
                            'keywords': chunk.keywords
                        }
                    )
                except Exception as e:
                    logger.warning(f"Failed to add chunk to vector store: {e}")
    
    # =========================================================================
    # QUERY METHODS
    # =========================================================================
    
    def lookup_tag(self, tag: str) -> Optional[Dict]:
        """
        Look up a TLV tag by its hex value.
        
        Example: lookup_tag("9F26") -> {"name": "Application Cryptogram", ...}
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT tag, name, description, format, length, source_document_id
            FROM tlv_tags
            WHERE tag = ? OR tag = ?
        ''', (tag.upper(), tag.upper().replace(' ', '')))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'tag': row[0],
                'name': row[1],
                'description': row[2],
                'format': row[3],
                'length': row[4],
                'source_document': row[5]
            }
        return None
    
    def search_tags(self, query: str) -> List[Dict]:
        """
        Search TLV tags by name or description.
        
        Example: search_tags("cryptogram") -> [{"tag": "9F26", ...}, ...]
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT tag, name, description, format, length
            FROM tlv_tags
            WHERE name LIKE ? OR description LIKE ?
            ORDER BY tag
        ''', (f'%{query}%', f'%{query}%'))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                'tag': row[0],
                'name': row[1],
                'description': row[2],
                'format': row[3],
                'length': row[4]
            })
        
        conn.close()
        return results
    
    def get_table(self, table_id: str) -> Optional[Dict]:
        """Get a table by ID with full structure."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, title, table_type, headers, structured_data
            FROM spec_tables
            WHERE id = ?
        ''', (table_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'title': row[1],
                'type': row[2],
                'headers': json.loads(row[3]),
                'data': json.loads(row[4])
            }
        return None
    
    def search_tables(self, query: str, table_type: str = None) -> List[Dict]:
        """
        Search tables by content.
        
        Args:
            query: Search text
            table_type: Optional filter (tlv_tags, bit_mapping, apdu, general)
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if table_type:
            cursor.execute('''
                SELECT id, title, table_type, row_count
                FROM spec_tables
                WHERE searchable_text LIKE ? AND table_type = ?
            ''', (f'%{query}%', table_type))
        else:
            cursor.execute('''
                SELECT id, title, table_type, row_count
                FROM spec_tables
                WHERE searchable_text LIKE ?
            ''', (f'%{query}%',))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                'id': row[0],
                'title': row[1],
                'type': row[2],
                'row_count': row[3]
            })
        
        conn.close()
        return results
    
    def get_mandatory_requirements(self, document_id: str = None) -> List[Dict]:
        """Get all mandatory (SHALL/MUST) requirements."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if document_id:
            cursor.execute('''
                SELECT requirement_id, text, keywords
                FROM requirements
                WHERE is_mandatory = 1 AND document_id = ?
            ''', (document_id,))
        else:
            cursor.execute('''
                SELECT requirement_id, text, keywords
                FROM requirements
                WHERE is_mandatory = 1
            ''')
        
        results = []
        for row in cursor.fetchall():
            results.append({
                'id': row[0],
                'text': row[1],
                'keywords': json.loads(row[2])
            })
        
        conn.close()
        return results
    
    def get_section_children(self, document_id: str, section_id: str) -> List[Dict]:
        """Get child sections of a given section."""
        if not HAS_NETWORKX or self.graph is None:
            return []
        
        node_id = f"{document_id}_{section_id}"
        children = []
        
        for _, target, data in self.graph.out_edges(node_id, data=True):
            if data.get('relationship') == 'parent_of':
                children.append({
                    'section_id': self.graph.nodes[target].get('section_id'),
                    'title': self.graph.nodes[target].get('title')
                })
        
        return children
    
    def get_related_sections(self, document_id: str, section_id: str) -> List[Dict]:
        """Get sections that reference or are referenced by a given section."""
        if not HAS_NETWORKX or self.graph is None:
            return []
        
        node_id = f"{document_id}_{section_id}"
        related = []
        
        # Outgoing references
        for _, target, data in self.graph.out_edges(node_id, data=True):
            if data.get('relationship') == 'references':
                related.append({
                    'section_id': self.graph.nodes[target].get('section_id'),
                    'title': self.graph.nodes[target].get('title'),
                    'direction': 'references'
                })
        
        # Incoming references
        for source, _, data in self.graph.in_edges(node_id, data=True):
            if data.get('relationship') == 'references':
                related.append({
                    'section_id': self.graph.nodes[source].get('section_id'),
                    'title': self.graph.nodes[source].get('title'),
                    'direction': 'referenced_by'
                })
        
        return related
    
    def full_text_search(self, query: str, content_type: str = None) -> List[Dict]:
        """
        Full-text search across all content.
        
        Args:
            query: Search text
            content_type: Optional filter (table, diagram, requirement)
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if content_type:
            cursor.execute('''
                SELECT content_id, content_type, document_id, 
                       snippet(fts_content, 3, '<mark>', '</mark>', '...', 32) as snippet
                FROM fts_content
                WHERE text MATCH ? AND content_type = ?
                ORDER BY rank
                LIMIT 20
            ''', (query, content_type))
        else:
            cursor.execute('''
                SELECT content_id, content_type, document_id,
                       snippet(fts_content, 3, '<mark>', '</mark>', '...', 32) as snippet
                FROM fts_content
                WHERE text MATCH ?
                ORDER BY rank
                LIMIT 20
            ''', (query,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                'content_id': row[0],
                'content_type': row[1],
                'document_id': row[2],
                'snippet': row[3]
            })
        
        conn.close()
        return results
    
    def hybrid_search(
        self,
        query: str,
        top_k: int = 10,
        include_tables: bool = True,
        include_vectors: bool = True
    ) -> List[Dict]:
        """
        Combined search across structured data and vectors.
        
        This is the main search method that combines:
        - Full-text search on tables/requirements
        - Semantic search on text chunks
        - Tag lookups for EMV entities
        """
        results = []
        
        # 1. Check for TLV tag queries
        import re
        tag_pattern = re.compile(r'\b([0-9A-F]{2}|[0-9A-F]{4}|9F[0-9A-F]{2}|DF[0-9A-F]{2})\b', re.I)
        tags_in_query = tag_pattern.findall(query.upper())
        
        for tag in tags_in_query:
            tag_info = self.lookup_tag(tag)
            if tag_info:
                results.append({
                    'type': 'tag_definition',
                    'score': 1.0,  # Exact match
                    'content': tag_info
                })
        
        # 2. Full-text search on structured content
        if include_tables:
            fts_results = self.full_text_search(query)
            for res in fts_results[:5]:
                results.append({
                    'type': res['content_type'],
                    'score': 0.8,  # FTS results
                    'content': res
                })
        
        # 3. Semantic search on vectors
        if include_vectors and self.vector_store:
            try:
                vector_results = self.vector_store.search(query, top_k=top_k)
                for res in vector_results:
                    results.append({
                        'type': 'text_chunk',
                        'score': res.get('score', 0.5),
                        'content': res
                    })
            except Exception as e:
                logger.warning(f"Vector search failed: {e}")
        
        # Sort by score
        results.sort(key=lambda x: x['score'], reverse=True)
        
        return results[:top_k]
    
    def get_statistics(self) -> Dict:
        """Get storage statistics."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        stats = {}
        
        cursor.execute('SELECT COUNT(*) FROM documents')
        stats['documents'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM spec_tables')
        stats['tables'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM tlv_tags')
        stats['tlv_tags'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM diagrams')
        stats['diagrams'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM requirements')
        stats['requirements'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM requirements WHERE is_mandatory = 1')
        stats['mandatory_requirements'] = cursor.fetchone()[0]
        
        if HAS_NETWORKX and self.graph:
            stats['graph_nodes'] = self.graph.number_of_nodes()
            stats['graph_edges'] = self.graph.number_of_edges()
        
        conn.close()
        return stats
