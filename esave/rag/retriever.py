"""
Hybrid Retriever

Advanced retrieval with hybrid search, multi-hop, and reranking.
Implements the enhanced RAG architecture for EMV specification validation.
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from loguru import logger

from esave.rag.vector_store import VectorStore


class HybridRetriever:
    """
    Advanced retriever implementing:
    - Hybrid search (keyword + semantic)
    - Multi-hop retrieval
    - Cross-source validation
    - Confidence scoring
    """
    
    def __init__(
        self,
        vector_store: VectorStore,
        llm=None,
        keyword_weight: float = 0.3,
        semantic_weight: float = 0.7,
        max_hops: int = 3,
        relevance_threshold: float = 0.6,
        top_k: int = 10
    ):
        """
        Initialize the hybrid retriever.
        
        Args:
            vector_store: Vector store instance
            llm: LLM for query expansion and reranking
            keyword_weight: Weight for keyword search
            semantic_weight: Weight for semantic search
            max_hops: Maximum retrieval hops
            relevance_threshold: Minimum relevance score
            top_k: Number of results to retrieve
        """
        self.vector_store = vector_store
        self.llm = llm
        self.keyword_weight = keyword_weight
        self.semantic_weight = semantic_weight
        self.max_hops = max_hops
        self.relevance_threshold = relevance_threshold
        self.top_k = top_k
    
    def retrieve(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        collections: Optional[List[str]] = None,
        multi_hop: bool = True,
        rerank: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Perform hybrid retrieval.
        
        Args:
            query: Search query
            filters: Optional metadata filters
            collections: Collections to search (None for all)
            multi_hop: Whether to perform multi-hop retrieval
            rerank: Whether to rerank results
            
        Returns:
            List of relevant documents with scores
        """
        logger.debug(f"Retrieving for query: {query[:100]}...")
        
        # Step 1: Initial semantic search
        semantic_results = self._semantic_search(query, filters, collections)
        
        # Step 2: Keyword search
        keyword_results = self._keyword_search(query, filters, collections)
        
        # Step 3: Merge results with weighted scoring
        merged_results = self._merge_results(semantic_results, keyword_results)
        
        # Step 4: Multi-hop retrieval
        if multi_hop and merged_results:
            merged_results = self._multi_hop_retrieve(query, merged_results, filters)
        
        # Step 5: Rerank with LLM
        if rerank and self.llm and merged_results:
            merged_results = self._rerank_results(query, merged_results)
        
        # Step 6: Cross-validate and score confidence
        merged_results = self._score_confidence(merged_results)
        
        # Filter by relevance threshold
        filtered_results = [
            r for r in merged_results 
            if r.get("final_score", 0) >= self.relevance_threshold
        ]
        
        logger.debug(f"Retrieved {len(filtered_results)} relevant documents")
        return filtered_results[:self.top_k]
    
    def _semantic_search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]],
        collections: Optional[List[str]]
    ) -> List[Dict[str, Any]]:
        """Perform semantic vector search."""
        if collections:
            results = []
            for collection in collections:
                try:
                    coll_results = self.vector_store.search(
                        query=query,
                        collection_name=collection,
                        top_k=self.top_k,
                        filters=filters
                    )
                    for r in coll_results:
                        r["collection"] = collection
                    results.extend(coll_results)
                except Exception as e:
                    logger.warning(f"Search failed for {collection}: {e}")
        else:
            results = self.vector_store.search_all_collections(
                query=query,
                top_k=self.top_k,
                filters=filters
            )
        
        # Add search type marker
        for r in results:
            r["search_type"] = "semantic"
        
        return results
    
    def _keyword_search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]],
        collections: Optional[List[str]]
    ) -> List[Dict[str, Any]]:
        """
        Perform keyword-based search.
        
        Uses TF-IDF style matching on document content.
        """
        # Extract keywords from query
        keywords = self._extract_keywords(query)
        
        if not keywords:
            return []
        
        results = []
        
        # Get documents from vector store and score by keyword match
        docs = self.vector_store.list_documents()
        
        for doc in docs[:100]:  # Limit for performance
            try:
                chunks = self.vector_store.get_document_chunks(
                    doc["id"],
                    doc.get("collection", "specifications")
                )
                
                for chunk in chunks:
                    content = chunk.get("content", "").lower()
                    
                    # Calculate keyword match score
                    match_count = sum(
                        1 for kw in keywords 
                        if kw.lower() in content
                    )
                    
                    if match_count > 0:
                        score = match_count / len(keywords)
                        results.append({
                            "id": chunk["id"],
                            "content": chunk["content"],
                            "metadata": chunk["metadata"],
                            "score": score,
                            "keyword_matches": match_count,
                            "search_type": "keyword",
                            "collection": doc.get("collection", "specifications")
                        })
            except Exception as e:
                logger.warning(f"Keyword search error for {doc['id']}: {e}")
        
        # Sort by score
        results.sort(key=lambda x: x["score"], reverse=True)
        
        return results[:self.top_k]
    
    def _extract_keywords(self, query: str) -> List[str]:
        """Extract meaningful keywords from query."""
        # Remove common words
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "must", "shall",
            "can", "need", "dare", "ought", "used", "to", "of", "in",
            "for", "on", "with", "at", "by", "from", "as", "into",
            "through", "during", "before", "after", "above", "below",
            "between", "under", "again", "further", "then", "once",
            "what", "which", "who", "whom", "this", "that", "these",
            "those", "am", "and", "but", "if", "or", "because", "until",
            "while", "how", "where", "when", "why"
        }
        
        # Tokenize and filter
        words = re.findall(r'\b\w+\b', query.lower())
        keywords = [w for w in words if w not in stop_words and len(w) > 2]
        
        # Add EMV-specific terms if present
        emv_terms = [
            "emv", "contactless", "contact", "nfc", "hce", "se",
            "apdu", "tlv", "aid", "pdol", "cdol", "ddol",
            "arqc", "arpc", "tc", "aac", "cryptogram",
            "cvr", "tvr", "cvm", "oda", "dda", "sda", "cda",
            "pse", "ppse", "kernel", "entry point",
            "tap", "wave", "paywave", "paypass", "expresspay",
            "d-pas", "vcps", "mchip"
        ]
        
        for term in emv_terms:
            if term in query.lower() and term not in keywords:
                keywords.append(term)
        
        return keywords
    
    def _merge_results(
        self,
        semantic_results: List[Dict[str, Any]],
        keyword_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Merge and score results from different search methods."""
        merged = {}
        
        # Add semantic results
        for result in semantic_results:
            doc_id = result["id"]
            merged[doc_id] = result.copy()
            merged[doc_id]["semantic_score"] = result.get("score", 0)
            merged[doc_id]["keyword_score"] = 0
        
        # Add keyword results
        for result in keyword_results:
            doc_id = result["id"]
            if doc_id in merged:
                merged[doc_id]["keyword_score"] = result.get("score", 0)
            else:
                merged[doc_id] = result.copy()
                merged[doc_id]["semantic_score"] = 0
                merged[doc_id]["keyword_score"] = result.get("score", 0)
        
        # Calculate combined score
        for doc_id, result in merged.items():
            semantic = result.get("semantic_score", 0)
            keyword = result.get("keyword_score", 0)
            result["combined_score"] = (
                self.semantic_weight * semantic +
                self.keyword_weight * keyword
            )
        
        # Sort by combined score
        sorted_results = sorted(
            merged.values(),
            key=lambda x: x.get("combined_score", 0),
            reverse=True
        )
        
        return sorted_results
    
    def _multi_hop_retrieve(
        self,
        original_query: str,
        initial_results: List[Dict[str, Any]],
        filters: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Perform multi-hop retrieval to find related documents.
        
        Follows references and related concepts across documents.
        """
        all_results = {r["id"]: r for r in initial_results}
        
        for hop in range(self.max_hops - 1):
            # Extract references from current results
            references = self._extract_references(list(all_results.values()))
            
            if not references:
                break
            
            # Search for referenced documents
            for ref in references[:5]:  # Limit references per hop
                ref_results = self.vector_store.search_all_collections(
                    query=ref,
                    top_k=3,
                    filters=filters
                )
                
                for r in ref_results:
                    if r["id"] not in all_results:
                        r["hop"] = hop + 1
                        r["reference_source"] = ref
                        all_results[r["id"]] = r
        
        # Re-sort by combined score
        sorted_results = sorted(
            all_results.values(),
            key=lambda x: x.get("combined_score", x.get("score", 0)),
            reverse=True
        )
        
        return sorted_results
    
    def _extract_references(self, results: List[Dict[str, Any]]) -> List[str]:
        """Extract cross-references from document content."""
        references = set()
        
        # Patterns for EMV references
        patterns = [
            r"Book\s+(\d+)",  # EMV Book references
            r"Section\s+([\d\.]+)",  # Section references
            r"(EMV\s+\w+\s+\d+\.\d+)",  # Version references
            r"see\s+([A-Z][\w\s]+)",  # "See X" references
            r"per\s+([A-Z][\w\s]+)",  # "Per X" references
        ]
        
        for result in results[:10]:  # Limit for performance
            content = result.get("content", "")
            
            for pattern in patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                references.update(matches)
        
        return list(references)[:10]
    
    def _rerank_results(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Use LLM to rerank results for relevance.
        
        This is a lightweight reranking - for production, use a
        cross-encoder model.
        """
        if not self.llm or not results:
            return results
        
        # For efficiency, only rerank top results
        top_results = results[:10]
        
        # Create reranking prompt
        prompt = f"""Given the query: "{query}"

Rate the relevance of each document snippet below from 0 to 10.

Documents:
"""
        for i, r in enumerate(top_results):
            content = r.get("content", "")[:300]
            prompt += f"\n{i+1}. {content}\n"
        
        prompt += "\nRespond with just the document numbers and scores, e.g.:\n1: 8\n2: 5\n..."
        
        try:
            response = self.llm.generate(prompt)
            
            # Parse scores
            scores = {}
            for line in response.content.split("\n"):
                match = re.match(r"(\d+):\s*(\d+)", line.strip())
                if match:
                    idx = int(match.group(1)) - 1
                    score = int(match.group(2))
                    if 0 <= idx < len(top_results):
                        scores[idx] = score / 10.0
            
            # Update scores
            for idx, score in scores.items():
                top_results[idx]["rerank_score"] = score
                # Combine with existing score
                existing = top_results[idx].get("combined_score", 0.5)
                top_results[idx]["final_score"] = 0.6 * score + 0.4 * existing
            
            # Sort by final score
            top_results.sort(
                key=lambda x: x.get("final_score", x.get("combined_score", 0)),
                reverse=True
            )
            
            # Add remaining results
            reranked = top_results + results[10:]
            return reranked
            
        except Exception as e:
            logger.warning(f"Reranking failed: {e}")
            return results
    
    def _score_confidence(
        self,
        results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Calculate confidence scores based on multiple factors.
        
        Factors:
        - Source authority (EMV official vs. other)
        - Cross-validation (multiple sources agree)
        - Recency (if version info available)
        """
        # Source authority scores
        authority_scores = {
            "emv_books": 1.0,
            "security": 0.95,
            "network_specs": 0.9,
            "specifications": 0.8,
            "decisions": 0.7
        }
        
        for result in results:
            # Start with existing score
            base_score = result.get("final_score", result.get("combined_score", 0.5))
            
            # Factor 1: Source authority
            collection = result.get("collection", "specifications")
            authority = authority_scores.get(collection, 0.7)
            
            # Factor 2: Check for cross-validation
            # (simplified - in production, check if other sources agree)
            cross_validation = 1.0  # Default to 1.0 for POC
            
            # Calculate final confidence
            confidence = base_score * 0.5 + authority * 0.3 + cross_validation * 0.2
            result["confidence"] = min(confidence, 1.0)
            result["final_score"] = result.get("final_score", base_score)
        
        return results
    
    def retrieve_for_compliance(
        self,
        specification_content: str,
        framework: str = "emv"
    ) -> List[Dict[str, Any]]:
        """
        Specialized retrieval for compliance validation.
        
        Args:
            specification_content: Content to validate
            framework: Compliance framework (emv, pci, etc.)
            
        Returns:
            Relevant compliance requirements
        """
        # Collection mapping
        collection_map = {
            "emv": ["emv_books"],
            "pci": ["security"],
            "network": ["network_specs"],
            "all": None  # Search all
        }
        
        collections = collection_map.get(framework, None)
        
        # Extract key requirements from specification
        # Use first 1000 chars as query
        query = specification_content[:1000]
        
        return self.retrieve(
            query=query,
            collections=collections,
            multi_hop=True,
            rerank=True
        )
