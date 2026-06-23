import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.services.ai_diagnostics import analyze_logs, analyze_logs_with_context

logger = logging.getLogger("predictx")

router = APIRouter(
    prefix="/ai",
    tags=["ai"]
)

class LogAnalysisRequest(BaseModel):
    """Pydantic model representing log analysis request payload."""
    logs: List[str] = Field(
        ..., 
        description="A list of raw log strings to analyze, up to the latest 100 entries.",
        min_items=1
    )

class LogAnalysisResponse(BaseModel):
    """Pydantic model representing log analysis diagnostic results."""
    summary: str = Field(..., description="Consolidated incident summary.")
    root_cause: str = Field(..., description="Technical root cause analysis.")
    impact: str = Field(..., description="Potential business or infrastructure impact.")
    recommendation: str = Field(..., description="Actionable step-by-step resolution recommendation.")

@router.post("/analyze", response_model=LogAnalysisResponse, status_code=status.HTTP_200_OK)
def analyze(payload: LogAnalysisRequest):
    """Parses system logs and returns AI-driven diagnostic cards."""
    logger.info(f"Received API request to analyze {len(payload.logs)} logs.")
    
    try:
        diagnostics = analyze_logs(payload.logs)
        return diagnostics
    except Exception as e:
        logger.error(f"Failed to process logs analysis request: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while generating diagnostics: {str(e)}"
        )


# --- Phase 3: RAG-Enhanced Analysis ---

class HistoricalIncident(BaseModel):
    """A historical incident used as RAG context."""
    incident_id: str = Field(..., description="Unique incident identifier.")
    summary: str = Field(default="", description="Incident summary.")
    root_cause: str = Field(default="", description="Root cause analysis.")
    resolution: str = Field(default="", description="Resolution steps.")
    similarity_score: float = Field(default=0.0, description="Similarity score.")


class RAGAnalysisRequest(BaseModel):
    """Request payload for RAG-enhanced log analysis."""
    logs: List[str] = Field(
        ...,
        description="A list of raw log strings to analyze.",
        min_items=1
    )
    historical_incidents: List[HistoricalIncident] = Field(
        default=[],
        description="List of similar historical incidents for RAG context."
    )


@router.post("/analyze-with-context", response_model=LogAnalysisResponse, status_code=status.HTTP_200_OK)
def analyze_with_context(payload: RAGAnalysisRequest):
    """RAG-enhanced log analysis using historical incidents as supporting evidence."""
    logger.info(
        f"Received RAG analysis request: {len(payload.logs)} logs, "
        f"{len(payload.historical_incidents)} historical incidents."
    )
    
    try:
        # Convert Pydantic models to dicts for the service layer
        incidents_data = [inc.model_dump() for inc in payload.historical_incidents]
        diagnostics = analyze_logs_with_context(payload.logs, incidents_data)
        return diagnostics
    except Exception as e:
        logger.error(f"Failed to process RAG analysis request: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during RAG-enhanced diagnostics: {str(e)}"
        )

