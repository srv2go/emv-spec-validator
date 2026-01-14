"""
Graph Database Module

Manages requirement relationships using Neo4j (optional for enterprise).
Falls back to in-memory graph for POC.
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from loguru import logger


@dataclass
class RequirementNode:
    """Represents a requirement or specification element."""
    id: str
    title: str
    content: str
    source_document: str
    requirement_type: str  # mandatory, conditional, optional
    section: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Relationship:
    """Represents a relationship between requirements."""
    source_id: str
    target_id: str
    relationship_type: str  # references, depends_on, supersedes, conflicts_with, implements
    confidence: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class InMemoryGraphStore:
    """
    In-memory graph store for POC.
    
    Provides Neo4j-like functionality without external dependencies.
    """
    
    def __init__(self):
        """Initialize the in-memory graph."""
        self.nodes: Dict[str, RequirementNode] = {}
        self.relationships: List[Relationship] = []
        self._index_by_type: Dict[str, List[str]] = defaultdict(list)
        self._index_by_source: Dict[str, List[str]] = defaultdict(list)
        
        logger.debug("In-memory graph store initialized")
    
    def add_node(self, node: RequirementNode) -> str:
        """Add a requirement node."""
        self.nodes[node.id] = node
        self._index_by_type[node.requirement_type].append(node.id)
        self._index_by_source[node.source_document].append(node.id)
        return node.id
    
    def add_relationship(self, relationship: Relationship) -> None:
        """Add a relationship between nodes."""
        if relationship.source_id not in self.nodes:
            logger.warning(f"Source node {relationship.source_id} not found")
            return
        if relationship.target_id not in self.nodes:
            logger.warning(f"Target node {relationship.target_id} not found")
            return
        
        self.relationships.append(relationship)
    
    def get_node(self, node_id: str) -> Optional[RequirementNode]:
        """Get a node by ID."""
        return self.nodes.get(node_id)
    
    def get_related_nodes(
        self,
        node_id: str,
        relationship_type: Optional[str] = None,
        direction: str = "both"  # outgoing, incoming, both
    ) -> List[Tuple[RequirementNode, Relationship]]:
        """Get nodes related to a given node."""
        results = []
        
        for rel in self.relationships:
            match = False
            related_id = None
            
            if direction in ["outgoing", "both"] and rel.source_id == node_id:
                if relationship_type is None or rel.relationship_type == relationship_type:
                    match = True
                    related_id = rel.target_id
            
            if direction in ["incoming", "both"] and rel.target_id == node_id:
                if relationship_type is None or rel.relationship_type == relationship_type:
                    match = True
                    related_id = rel.source_id
            
            if match and related_id and related_id in self.nodes:
                results.append((self.nodes[related_id], rel))
        
        return results
    
    def find_path(
        self,
        start_id: str,
        end_id: str,
        max_depth: int = 5
    ) -> Optional[List[str]]:
        """Find shortest path between two nodes."""
        if start_id not in self.nodes or end_id not in self.nodes:
            return None
        
        # BFS
        visited = {start_id}
        queue = [(start_id, [start_id])]
        
        while queue:
            current, path = queue.pop(0)
            
            if current == end_id:
                return path
            
            if len(path) >= max_depth:
                continue
            
            for related, _ in self.get_related_nodes(current):
                if related.id not in visited:
                    visited.add(related.id)
                    queue.append((related.id, path + [related.id]))
        
        return None
    
    def get_dependencies(
        self,
        node_id: str,
        recursive: bool = False,
        max_depth: int = 3
    ) -> List[RequirementNode]:
        """Get all dependencies of a requirement."""
        dependencies = []
        visited = {node_id}
        
        def _get_deps(nid: str, depth: int):
            if depth > max_depth:
                return
            
            for related, rel in self.get_related_nodes(nid, "depends_on", "outgoing"):
                if related.id not in visited:
                    visited.add(related.id)
                    dependencies.append(related)
                    if recursive:
                        _get_deps(related.id, depth + 1)
        
        _get_deps(node_id, 0)
        return dependencies
    
    def find_conflicts(self, node_id: str) -> List[Tuple[RequirementNode, str]]:
        """Find conflicting requirements."""
        conflicts = []
        
        for related, rel in self.get_related_nodes(node_id, "conflicts_with"):
            conflicts.append((related, rel.metadata.get("reason", "Unspecified conflict")))
        
        return conflicts
    
    def get_by_document(self, document_id: str) -> List[RequirementNode]:
        """Get all requirements from a document."""
        node_ids = self._index_by_source.get(document_id, [])
        return [self.nodes[nid] for nid in node_ids if nid in self.nodes]
    
    def get_by_type(self, requirement_type: str) -> List[RequirementNode]:
        """Get all requirements of a type."""
        node_ids = self._index_by_type.get(requirement_type, [])
        return [self.nodes[nid] for nid in node_ids if nid in self.nodes]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get graph statistics."""
        rel_types = defaultdict(int)
        for rel in self.relationships:
            rel_types[rel.relationship_type] += 1
        
        return {
            "total_nodes": len(self.nodes),
            "total_relationships": len(self.relationships),
            "nodes_by_type": {k: len(v) for k, v in self._index_by_type.items()},
            "relationships_by_type": dict(rel_types),
            "documents": len(self._index_by_source)
        }
    
    def clear(self) -> None:
        """Clear all data."""
        self.nodes.clear()
        self.relationships.clear()
        self._index_by_type.clear()
        self._index_by_source.clear()


class Neo4jGraphStore:
    """
    Neo4j-based graph store for enterprise deployment.
    
    Requires Neo4j server and neo4j Python driver.
    """
    
    def __init__(
        self,
        uri: str = "bolt://localhost:7687",
        user: str = "neo4j",
        password: str = "password",
        database: str = "neo4j"
    ):
        """
        Initialize Neo4j connection.
        
        Args:
            uri: Neo4j connection URI
            user: Username
            password: Password
            database: Database name
        """
        try:
            from neo4j import GraphDatabase
            
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
            self.database = database
            
            # Verify connection
            with self.driver.session(database=database) as session:
                session.run("RETURN 1")
            
            logger.info(f"Connected to Neo4j at {uri}")
            
        except ImportError:
            raise ImportError(
                "neo4j package not installed. Install with: pip install neo4j"
            )
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Neo4j: {e}")
    
    def add_node(self, node: RequirementNode) -> str:
        """Add a requirement node."""
        query = """
        MERGE (n:Requirement {id: $id})
        SET n.title = $title,
            n.content = $content,
            n.source_document = $source_document,
            n.requirement_type = $requirement_type,
            n.section = $section,
            n.tags = $tags
        RETURN n.id
        """
        
        with self.driver.session(database=self.database) as session:
            result = session.run(
                query,
                id=node.id,
                title=node.title,
                content=node.content,
                source_document=node.source_document,
                requirement_type=node.requirement_type,
                section=node.section,
                tags=node.tags
            )
            return result.single()[0]
    
    def add_relationship(self, relationship: Relationship) -> None:
        """Add a relationship between nodes."""
        # Dynamic relationship type
        query = f"""
        MATCH (a:Requirement {{id: $source_id}})
        MATCH (b:Requirement {{id: $target_id}})
        MERGE (a)-[r:{relationship.relationship_type.upper()}]->(b)
        SET r.confidence = $confidence
        """
        
        with self.driver.session(database=self.database) as session:
            session.run(
                query,
                source_id=relationship.source_id,
                target_id=relationship.target_id,
                confidence=relationship.confidence
            )
    
    def get_node(self, node_id: str) -> Optional[RequirementNode]:
        """Get a node by ID."""
        query = """
        MATCH (n:Requirement {id: $id})
        RETURN n
        """
        
        with self.driver.session(database=self.database) as session:
            result = session.run(query, id=node_id)
            record = result.single()
            
            if record:
                n = record["n"]
                return RequirementNode(
                    id=n["id"],
                    title=n["title"],
                    content=n["content"],
                    source_document=n["source_document"],
                    requirement_type=n["requirement_type"],
                    section=n.get("section"),
                    tags=n.get("tags", [])
                )
        return None
    
    def get_related_nodes(
        self,
        node_id: str,
        relationship_type: Optional[str] = None,
        direction: str = "both"
    ) -> List[Tuple[RequirementNode, Relationship]]:
        """Get nodes related to a given node."""
        if direction == "outgoing":
            pattern = "(a)-[r]->(b)"
        elif direction == "incoming":
            pattern = "(a)<-[r]-(b)"
        else:
            pattern = "(a)-[r]-(b)"
        
        type_filter = f":{relationship_type.upper()}" if relationship_type else ""
        
        query = f"""
        MATCH (a:Requirement {{id: $id}}){pattern.replace('[r]', f'[r{type_filter}]')}
        WHERE b:Requirement
        RETURN b, type(r) as rel_type, r.confidence as confidence
        """
        
        results = []
        with self.driver.session(database=self.database) as session:
            records = session.run(query, id=node_id)
            
            for record in records:
                b = record["b"]
                node = RequirementNode(
                    id=b["id"],
                    title=b["title"],
                    content=b["content"],
                    source_document=b["source_document"],
                    requirement_type=b["requirement_type"],
                    section=b.get("section"),
                    tags=b.get("tags", [])
                )
                rel = Relationship(
                    source_id=node_id,
                    target_id=b["id"],
                    relationship_type=record["rel_type"].lower(),
                    confidence=record.get("confidence", 1.0)
                )
                results.append((node, rel))
        
        return results
    
    def find_path(
        self,
        start_id: str,
        end_id: str,
        max_depth: int = 5
    ) -> Optional[List[str]]:
        """Find shortest path between two nodes."""
        query = """
        MATCH path = shortestPath(
            (a:Requirement {id: $start})-[*..%d]-(b:Requirement {id: $end})
        )
        RETURN [n IN nodes(path) | n.id] as path_ids
        """ % max_depth
        
        with self.driver.session(database=self.database) as session:
            result = session.run(query, start=start_id, end=end_id)
            record = result.single()
            
            if record:
                return record["path_ids"]
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get graph statistics."""
        queries = {
            "total_nodes": "MATCH (n:Requirement) RETURN count(n) as count",
            "total_relationships": "MATCH ()-[r]->() RETURN count(r) as count"
        }
        
        stats = {}
        with self.driver.session(database=self.database) as session:
            for key, query in queries.items():
                result = session.run(query)
                stats[key] = result.single()["count"]
        
        return stats
    
    def clear(self) -> None:
        """Clear all requirement data."""
        query = "MATCH (n:Requirement) DETACH DELETE n"
        
        with self.driver.session(database=self.database) as session:
            session.run(query)
    
    def close(self) -> None:
        """Close the database connection."""
        if hasattr(self, 'driver'):
            self.driver.close()


def create_graph_store(
    use_neo4j: bool = False,
    **neo4j_config
):
    """
    Factory function to create appropriate graph store.
    
    Args:
        use_neo4j: Whether to use Neo4j (requires server)
        **neo4j_config: Neo4j configuration options
        
    Returns:
        Graph store instance
    """
    if use_neo4j:
        try:
            return Neo4jGraphStore(**neo4j_config)
        except Exception as e:
            logger.warning(f"Neo4j unavailable ({e}), falling back to in-memory")
    
    return InMemoryGraphStore()
