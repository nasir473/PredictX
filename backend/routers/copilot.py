"""
Copilot Router — Exposes endpoints for conversational AI incident assistance.
"""

import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.services.copilot_service import copilot_chat, clear_copilot_history

logger = logging.getLogger("predictx")

router = APIRouter(
    prefix="/api/copilot",
    tags=["copilot"]
)


class CopilotChatRequest(BaseModel):
    """Pydantic model representing Copilot chat request payload."""
    question: str = Field(..., description="The query or question related to the incident.")
    incident_context: str = Field(..., description="The logs or active state context to analyze.")
    session_id: Optional[str] = Field(default="default", description="The session identifier to track chat history.")


class CopilotIncidentContext(BaseModel):
    """Incident match structure returned as context."""
    incident_id: str = Field(..., description="ID of the similar historical incident.")
    summary: str = Field(..., description="Brief summary of the incident.")
    root_cause: str = Field(..., description="Root cause of the incident.")
    resolution: str = Field(..., description="How the incident was resolved.")
    similarity_score: float = Field(..., description="Semantic similarity score (0 to 1).")


class CopilotChatResponse(BaseModel):
    """Structured response model for copilot answers."""
    answer: str = Field(..., description="Response to user query in markdown format.")
    supporting_incidents: List[CopilotIncidentContext] = Field(default=[], description="List of similar historical incidents used.")
    recommended_actions: List[str] = Field(default=[], description="List of recommended actions to resolve the issue.")
    latency_ms: float = Field(..., description="Total execution time in milliseconds.")
    retrieval_time_ms: float = Field(..., description="ChromaDB vector query execution time in milliseconds.")


class ClearHistoryRequest(BaseModel):
    """Request payload to clear a specific session's history."""
    session_id: Optional[str] = Field(default="default", description="Session identifier to clear.")


@router.post("/chat", response_model=CopilotChatResponse, status_code=status.HTTP_200_OK)
def chat(payload: CopilotChatRequest):
    """Performs vector retrieval and LLM synthesis to answer user queries."""
    logger.info(f"Received API request for Copilot chat in session '{payload.session_id}'.")
    
    try:
        response = copilot_chat(
            question=payload.question,
            incident_context=payload.incident_context,
            session_id=payload.session_id
        )
        return response
    except Exception as e:
        logger.error(f"Failed to process copilot chat request: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred in the copilot chat service: {str(e)}"
        )


@router.post("/clear", status_code=status.HTTP_200_OK)
def clear(payload: ClearHistoryRequest):
    """Clears history logs for the given session ID."""
    logger.info(f"Received API request to clear history for session '{payload.session_id}'.")
    try:
        clear_copilot_history(session_id=payload.session_id)
        return {"status": "success", "message": f"Conversation history for session '{payload.session_id}' cleared."}
    except Exception as e:
        logger.error(f"Failed to clear conversation history: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while clearing history: {str(e)}"
        )
