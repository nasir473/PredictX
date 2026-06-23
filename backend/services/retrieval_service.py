"""
Retrieval Service — Finds similar historical incidents using vector search.

Generates an embedding from the input log text, queries ChromaDB's
`historical_incidents` collection, and returns the top-k most similar
incidents with similarity scores.
"""

import time
import logging
from typing import List, Dict, Any

from backend.services.chroma_service import get_chroma_service
from backend.services.embedding_service import generate_embedding

logger = logging.getLogger("predictx")


def find_similar_incidents(log_text: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Find the most similar historical incidents to the given log text.
    
    Args:
        log_text: Concatenated log text to find similar incidents for.
        top_k: Number of similar incidents to return (default: 5).
        
    Returns:
        List of dicts with keys: incident_id, summary, root_cause, resolution, similarity_score.
    """
    if not log_text or not log_text.strip():
        logger.warning("Empty log text provided to find_similar_incidents.")
        return []
    
    chroma = get_chroma_service()
    
    try:
        # Generate embedding for the log text
        start = time.time()
        query_embedding = generate_embedding(log_text)
        embed_time = time.time() - start
        logger.info(f"Query embedding generated in {embed_time:.3f}s ({len(query_embedding)} dims).")
        
        # Query ChromaDB
        start = time.time()
        results = chroma.query_historical_incidents(query_embedding, n_results=top_k)
        query_time = time.time() - start
        logger.info(f"ChromaDB similarity search completed in {query_time:.3f}s.")
        
        # Parse results into structured format
        matches = []
        
        ids_list = results.get("ids", [[]])[0]
        distances_list = results.get("distances", [[]])[0]
        documents_list = results.get("documents", [[]])[0]
        metadatas_list = results.get("metadatas", [[]])[0]
        
        for i, incident_id in enumerate(ids_list):
            # ChromaDB returns L2 distances; convert to a 0-1 similarity score
            # Lower distance = more similar. Using 1/(1+d) as a bounded similarity metric.
            distance = distances_list[i] if i < len(distances_list) else 0.0
            similarity_score = round(1.0 / (1.0 + distance), 4)
            
            metadata = metadatas_list[i] if i < len(metadatas_list) else {}
            document = documents_list[i] if i < len(documents_list) else ""
            
            # Extract summary from the document text (stored as "Incident Summary: ...")
            summary = ""
            for line in document.split("\n"):
                if line.startswith("Incident Summary:"):
                    summary = line.replace("Incident Summary:", "").strip()
                    break
            
            matches.append({
                "incident_id": incident_id,
                "summary": summary,
                "root_cause": metadata.get("root_cause", ""),
                "resolution": metadata.get("resolution", ""),
                "similarity_score": similarity_score
            })
        
        if matches:
            logger.info(f"Found {len(matches)} similar incidents. Top score: {matches[0]['similarity_score']}")
        else:
            logger.info("No similar incidents found in vector store.")
        
        return matches
        
    except Exception as e:
        logger.error(f"Error during similar incident retrieval: {str(e)}", exc_info=True)
        return []
