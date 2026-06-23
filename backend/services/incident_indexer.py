"""
Incident Indexer — Startup routine for vectorizing historical incidents.

Loads incidents from SQLite, generates real embeddings using SentenceTransformer,
and stores them in the ChromaDB `historical_incidents` collection.
Only indexes incidents not already present in the vector store.
"""

import time
import logging
from typing import List

from backend.database.connection import SessionLocal
from backend.database.models import Incident
from backend.services.chroma_service import get_chroma_service
from backend.services.embedding_service import generate_embeddings

logger = logging.getLogger("predictx")


def index_incidents() -> None:
    """Indexes all un-indexed historical incidents from SQLite into ChromaDB.
    
    This function is idempotent — it skips incidents that are already
    present in the `historical_incidents` collection.
    """
    db = SessionLocal()
    chroma = get_chroma_service()
    
    try:
        # Load all incidents from SQLite
        all_incidents: List[Incident] = db.query(Incident).all()
        if not all_incidents:
            logger.info("No incidents found in SQLite. Skipping indexing.")
            return
        
        logger.info(f"Found {len(all_incidents)} incidents in SQLite database.")
        
        # Check which incidents are already indexed in ChromaDB
        all_ids = [inc.incident_id for inc in all_incidents]
        existing_ids = chroma.get_existing_historical_ids(all_ids)
        
        # Filter to only un-indexed incidents
        new_incidents = [inc for inc in all_incidents if inc.incident_id not in existing_ids]
        
        if not new_incidents:
            logger.info(f"All {len(all_incidents)} incidents already indexed in ChromaDB. Skipping.")
            return
        
        logger.info(f"Indexing {len(new_incidents)} new incidents (skipping {len(existing_ids)} already indexed).")
        
        # Prepare documents for embedding
        ids = []
        documents = []
        metadatas = []
        
        for inc in new_incidents:
            doc_text = (
                f"Incident Summary: {inc.summary}\n"
                f"Root Cause: {inc.root_cause}\n"
                f"Resolution: {inc.resolution}"
            )
            ids.append(inc.incident_id)
            documents.append(doc_text)
            metadatas.append({
                "incident_id": inc.incident_id,
                "root_cause": inc.root_cause,
                "resolution": inc.resolution
            })
        
        # Generate real embeddings
        start = time.time()
        embeddings = generate_embeddings(documents)
        embed_time = time.time() - start
        logger.info(f"Embedding generation completed in {embed_time:.2f}s for {len(documents)} incidents.")
        
        # Store in ChromaDB
        start = time.time()
        chroma.add_historical_incidents(ids, documents, embeddings, metadatas)
        store_time = time.time() - start
        logger.info(f"ChromaDB insert completed in {store_time:.2f}s. Total indexed: {len(existing_ids) + len(new_incidents)}.")
        
    except Exception as e:
        logger.error(f"Error during incident indexing: {str(e)}", exc_info=True)
    finally:
        db.close()
