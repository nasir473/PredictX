"""
Correlation Router — Exposes the API endpoint for correlated root cause analysis.
"""

import logging
from typing import List
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.services.correlation_engine import correlate_incidents

logger = logging.getLogger("predictx")

router = APIRouter(
    prefix="/api/correlation",
    tags=["correlation"]
)


class CorrelationRequest(BaseModel):
    """Pydantic model representing correlation request payload."""
    logs: str = Field(..., description="Logs to analyze and correlate into a unified incident report.")


class CorrelationTimelineEvent(BaseModel):
    """Timeline event nested in correlation report."""
    timestamp: str = Field(..., description="Time string of the event.")
    event: str = Field(..., description="Descriptive title of the event.")
    severity: str = Field(..., description="Severity level.")
    description: str = Field(..., description="Summary of event details.")
    possible_impact: str = Field(..., description="Potential downstream impact.")


class CorrelationSupportingIncident(BaseModel):
    """Similar incident nested in correlation report."""
    incident_id: str = Field(..., description="Incident identifier.")
    summary: str = Field(..., description="Summary description.")
    root_cause: str = Field(..., description="Historical root cause.")
    resolution: str = Field(..., description="Historical resolution.")
    similarity_score: float = Field(..., description="Semantic similarity score.")


class CorrelationResponse(BaseModel):
    """Unified correlated analysis response payload."""
    root_cause: str = Field(..., description="Consolidated root cause analysis.")
    affected_service: str = Field(..., description="Primary affected component or service.")
    confidence: float = Field(..., description="Diagnostic confidence score (0.0 to 1.0).")
    impact: str = Field(..., description="Consolidated system/business impact.")
    recommendation: str = Field(..., description="Recommended remediation actions.")
    timeline: List[CorrelationTimelineEvent] = Field(default=[], description="Chronological sequence of incident events.")
    supporting_incidents: List[CorrelationSupportingIncident] = Field(default=[], description="Matching historical incidents context.")
    latency_ms: float = Field(..., description="Total execution latency in milliseconds.")
    retrieval_time_ms: float = Field(..., description="Vector store lookup latency in milliseconds.")
    prompt_tokens: int = Field(default=0, description="Input tokens processed.")
    completion_tokens: int = Field(default=0, description="Output tokens generated.")


@router.post("/analyze", response_model=CorrelationResponse, status_code=status.HTTP_200_OK)
def correlate_endpoint(payload: CorrelationRequest):
    """Performs chronological sequencing and historical lookup to generate a correlated root cause analysis."""
    logger.info("Received API request to run incident correlation report.")
    
    try:
        response = correlate_incidents(payload.logs)
        return response
    except Exception as e:
        logger.error(f"Failed to process correlation request: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while running the incident correlation engine: {str(e)}"
        )
