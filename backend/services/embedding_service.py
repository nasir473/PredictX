"""
Embedding Service — Singleton wrapper for SentenceTransformer model.

Uses `all-MiniLM-L6-v2` to generate 384-dimensional embeddings for
incident text and log messages. Model is loaded once at module level
and cached for the lifetime of the application.
"""

import time
import logging
from typing import List

logger = logging.getLogger("predictx")

# --- Singleton Model Instance ---
_model = None


def _get_model():
    """Lazily loads and caches the SentenceTransformer model (singleton pattern)."""
    global _model
    if _model is None:
        logger.info("Loading SentenceTransformer model 'all-MiniLM-L6-v2'... (first load may download ~80MB)")
        start = time.time()
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        elapsed = time.time() - start
        logger.info(f"SentenceTransformer model loaded successfully in {elapsed:.2f}s.")
    return _model


def generate_embedding(text: str) -> List[float]:
    """Generate a single 384-dimensional embedding vector for the given text.
    
    Args:
        text: The input text string to encode.
        
    Returns:
        A list of 384 floats representing the text embedding.
    """
    model = _get_model()
    start = time.time()
    embedding = model.encode(text, convert_to_numpy=True).tolist()
    elapsed = time.time() - start
    logger.info(f"Generated single embedding ({len(embedding)} dims) in {elapsed:.3f}s.")
    return embedding


def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for a batch of text strings.
    
    Args:
        texts: List of input text strings to encode.
        
    Returns:
        A list of embedding vectors (each a list of 384 floats).
    """
    if not texts:
        return []
    
    model = _get_model()
    start = time.time()
    embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=False).tolist()
    elapsed = time.time() - start
    logger.info(f"Generated {len(embeddings)} embeddings ({len(embeddings[0])} dims each) in {elapsed:.2f}s.")
    return embeddings
