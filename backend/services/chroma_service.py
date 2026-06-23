import os
import logging
from typing import List, Dict, Any, Optional

# NumPy 2.0 compatibility patch for legacy libraries (like ChromaDB 0.5.0)
try:
    import numpy as np
    if not hasattr(np, "float_"):
        np.float_ = np.float64
    if not hasattr(np, "int_"):
        np.int_ = np.int64
    if not hasattr(np, "uint"):
        np.uint = np.uint64
except ImportError:
    pass

import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv

# Load env variables
load_dotenv()

logger = logging.getLogger("predictx")

class ChromaService:
    """Service class managing interaction with ChromaDB vector store.
    
    Manages multiple collections:
    - logs_collection: System log entries (Phase 1, dummy vectors)
    - incidents_collection: Phase 1 incident seeding (dummy vectors)
    - historical_incidents: Phase 3 RAG collection (real SentenceTransformer embeddings)
    """
    
    def __init__(self) -> None:
        self.chroma_path = os.getenv("CHROMA_PATH", "./vector_db")
        logger.info(f"Initializing ChromaDB client at path: {self.chroma_path}")
        
        # Ensure parent directory exists
        os.makedirs(self.chroma_path, exist_ok=True)
        
        # Initialize persistent client
        self.client = chromadb.PersistentClient(
            path=self.chroma_path,
            settings=Settings(allow_reset=True)
        )
        
        # Initialize collections
        self.logs_collection = self.client.get_or_create_collection(
            name="logs_collection",
            metadata={"description": "System log entries"}
        )
        self.incidents_collection = self.client.get_or_create_collection(
            name="incidents_collection",
            metadata={"description": "Historical operations incidents and resolutions"}
        )
        
        # Phase 3: RAG collection with real SentenceTransformer embeddings
        self.historical_collection = self.client.get_or_create_collection(
            name="historical_incidents",
            metadata={"description": "RAG-indexed historical incidents with real embeddings"}
        )
        logger.info("ChromaDB collections ready: logs_collection, incidents_collection, historical_incidents.")

    def add_logs(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]]) -> None:
        """Saves log text embeddings to vector database.
        
        In Phase 1, we pass dummy zero-vectors to prevent ChromaDB from downloading
        heavy ONNX embedding models during runtime request threads.
        """
        logger.info(f"ChromaDB add_logs called with {len(ids)} logs.")
        try:
            dummy_embeddings = [[0.0] * 384 for _ in range(len(ids))]
            self.logs_collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=dummy_embeddings
            )
            logger.info("Successfully added logs to ChromaDB.")
        except Exception as e:
            logger.error(f"Failed to add logs to ChromaDB: {str(e)}")

    def add_incidents(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]]) -> None:
        """Saves incident text embeddings to vector database.
        
        In Phase 1, we pass dummy zero-vectors to avoid loading embedding models.
        """
        logger.info(f"ChromaDB add_incidents called with {len(ids)} incidents.")
        try:
            dummy_embeddings = [[0.0] * 384 for _ in range(len(ids))]
            self.incidents_collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=dummy_embeddings
            )
            logger.info("Successfully added incidents to ChromaDB.")
        except Exception as e:
            logger.error(f"Failed to add incidents to ChromaDB: {str(e)}")

    def query_similar_logs(self, query_text: str, n_results: int = 5) -> Dict[str, Any]:
        """Queries the vector database for the most similar logs."""
        logger.info(f"ChromaDB query_similar_logs for query: '{query_text}'. (Stub in Phase 1)")
        try:
            # Query using zero-vectors to bypass ONNX download during queries
            results = self.logs_collection.query(
                query_embeddings=[[0.0] * 384],
                n_results=n_results
            )
            return results
        except Exception as e:
            logger.error(f"Failed to query logs from ChromaDB: {str(e)}")
            return {"ids": [], "distances": [], "metadatas": [], "documents": []}

    def query_similar_incidents(self, query_text: str, n_results: int = 5) -> Dict[str, Any]:
        """Queries the vector database for the most similar incidents."""
        logger.info(f"ChromaDB query_similar_incidents for query: '{query_text}'. (Stub in Phase 1)")
        try:
            # Query using zero-vectors to bypass ONNX download during queries
            results = self.incidents_collection.query(
                query_embeddings=[[0.0] * 384],
                n_results=n_results
            )
            return results
        except Exception as e:
            logger.error(f"Failed to query incidents from ChromaDB: {str(e)}")
            return {"ids": [], "distances": [], "metadatas": [], "documents": []}

    # --- Phase 3: Historical Incidents with Real Embeddings ---

    def add_historical_incidents(
        self, ids: List[str], documents: List[str],
        embeddings: List[List[float]], metadatas: List[Dict[str, Any]]
    ) -> None:
        """Stores incident embeddings in the historical_incidents collection.
        
        Unlike add_incidents(), this accepts real SentenceTransformer embeddings
        rather than dummy zero-vectors.
        """
        logger.info(f"ChromaDB add_historical_incidents called with {len(ids)} incidents.")
        try:
            self.historical_collection.add(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas
            )
            logger.info(f"Successfully added {len(ids)} incidents to historical_incidents collection.")
        except Exception as e:
            logger.error(f"Failed to add historical incidents to ChromaDB: {str(e)}")

    def query_historical_incidents(
        self, query_embedding: List[float], n_results: int = 5
    ) -> Dict[str, Any]:
        """Queries the historical_incidents collection using a real embedding vector."""
        logger.info(f"ChromaDB query_historical_incidents: top {n_results} results requested.")
        try:
            results = self.historical_collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results
            )
            return results
        except Exception as e:
            logger.error(f"Failed to query historical incidents from ChromaDB: {str(e)}")
            return {"ids": [[]], "distances": [[]], "metadatas": [[]], "documents": [[]]}

    def get_existing_historical_ids(self, candidate_ids: List[str]) -> set:
        """Returns the set of incident IDs already present in the historical_incidents collection."""
        try:
            existing = self.historical_collection.get(ids=candidate_ids)
            return set(existing.get("ids", []))
        except Exception as e:
            logger.warning(f"Could not check existing historical IDs: {str(e)}")
            return set()

# Global singleton instance
chroma_service = None

def get_chroma_service() -> ChromaService:
    """Helper to retrieve/initialize the global Chroma service instance."""
    global chroma_service
    if chroma_service is None:
        chroma_service = ChromaService()
    return chroma_service
