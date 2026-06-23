"""
Retrieval Router — API endpoints for similar incident search.

Provides the POST /api/retrieve-incidents endpoint that accepts log text
and returns the top-k most similar historical incidents from the vector store.
"""

import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.services.retrieval_service import find_similar_incidents

logger = logging.getLogger("predictx")

router = APIRouter(
    prefix="/api",
    tags=["retrieval"]
)


class RetrieveIncidentsRequest(BaseModel):
    """Request payload for similar incident retrieval."""
    log_text: str = Field(
        ...,
        description="Concatenated log text to find similar historical incidents for.",
        min_length=1
    )
    top_k: Optional[int] = Field(
        default=5,
        description="Number of similar incidents to return.",
        ge=1,
        le=20
    )


class IncidentMatch(BaseModel):
    """A single matched historical incident."""
    incident_id: str = Field(..., description="Unique incident identifier.")
    summary: str = Field(..., description="Incident summary.")
    root_cause: str = Field(..., description="Root cause analysis.")
    resolution: str = Field(..., description="Resolution steps taken.")
    similarity_score: float = Field(..., description="Similarity score (0-1, higher is more similar).")


class RetrieveIncidentsResponse(BaseModel):
    """Response payload containing matched incidents."""
    matches: List[IncidentMatch] = Field(..., description="List of similar historical incidents.")


@router.post(
    "/retrieve-incidents",
    response_model=RetrieveIncidentsResponse,
    status_code=status.HTTP_200_OK
)
def retrieve_incidents(payload: RetrieveIncidentsRequest):
    """Retrieves similar historical incidents based on log text similarity."""
    logger.info(f"Received retrieval request. Log text length: {len(payload.log_text)} chars, top_k: {payload.top_k}")
    
    try:
        matches = find_similar_incidents(payload.log_text, top_k=payload.top_k)
        return {"matches": matches}
    except Exception as e:
        logger.error(f"Failed to retrieve similar incidents: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving similar incidents: {str(e)}"
        )
