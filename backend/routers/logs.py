import logging
import io
import uuid
from typing import Dict, Any, List
import pandas as pd
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import LogMetadata
from backend.services.chroma_service import get_chroma_service, ChromaService

logger = logging.getLogger("predictx")

router = APIRouter(
    prefix="/logs",
    tags=["logs"]
)

@router.post("/upload-logs", status_code=status.HTTP_201_CREATED)
async def upload_logs(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    chroma: ChromaService = Depends(get_chroma_service)
):
    """Processes uploaded operations log CSV file.
    
    Reads CSV file, calculates totals and severity breakdowns, saves metadata
    to SQLite, indexes records into ChromaDB, and returns metrics with log previews.
    """
    logger.info(f"Received log upload request for file: {file.filename}")
    
    if not file.filename.endswith('.csv'):
        logger.warning(f"Rejected file {file.filename}: Invalid format (must be CSV).")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only CSV files are supported."
        )

    try:
        # Read file contents into Pandas DataFrame
        contents = await file.read()
        df = pd.read_csv(io.BytesIO(contents))
        
        # Validate columns
        required_cols = {"timestamp", "host", "service", "severity", "message"}
        if not required_cols.issubset(df.columns):
            missing = required_cols - set(df.columns)
            logger.warning(f"Rejected file {file.filename}: Missing columns {missing}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"CSV file is missing required columns: {', '.join(missing)}"
            )

        # Drop rows with critical NaN values in core columns
        df = df.dropna(subset=["timestamp", "message"])
        
        total_records = len(df)
        
        # Normalize severity names for counting
        df['severity_upper'] = df['severity'].astype(str).str.upper()
        
        error_count = int(df[df['severity_upper'] == 'ERROR'].shape[0])
        warning_count = int(df[df['severity_upper'] == 'WARNING'].shape[0])
        
        # Save metadata record to SQLite database
        log_meta = LogMetadata(
            filename=file.filename,
            total_logs=total_records,
            error_count=error_count,
            warning_count=warning_count
        )
        db.add(log_meta)
        db.commit()
        db.refresh(log_meta)
        logger.info(f"Saved LogMetadata ID {log_meta.id} to SQLite database.")

        # Index records into ChromaDB
        # Generate documents and metadata lists for vectorized database injection
        ids: List[str] = []
        documents: List[str] = []
        metadatas: List[Dict[str, Any]] = []
        
        for idx, row in df.iterrows():
            record_id = f"log_{log_meta.id}_{idx}_{uuid.uuid4().hex[:8]}"
            # Text layout for semantic similarity search
            document_text = f"[{row['timestamp']}] host={row['host']} service={row['service']} severity={row['severity']} message={row['message']}"
            
            ids.append(record_id)
            documents.append(document_text)
            metadatas.append({
                "log_metadata_id": log_meta.id,
                "timestamp": str(row['timestamp']),
                "host": str(row['host']),
                "service": str(row['service']),
                "severity": str(row['severity'])
            })
            
        # Push batch to vector database
        # Limit to first 1000 items in Phase 1 to prevent Chroma lockups if log size is massive
        chroma.add_logs(ids[:1000], documents[:1000], metadatas[:1000])

        # Prepare severity distribution data for UI chart
        severity_dist = df['severity_upper'].value_counts().to_dict()

        # Prepare first 100 entries for preview
        preview_data = df.head(100).to_dict(orient="records")

        return {
            "status": "success",
            "message": "Logs parsed and indexed successfully.",
            "metadata": log_meta.to_dict(),
            "severity_distribution": severity_dist,
            "preview": preview_data
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Error processing uploaded log file: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while processing log file: {str(e)}"
        )


@router.get("/logs-summary")
def get_logs_summary(db: Session = Depends(get_db)):
    """Retrieves high-level summary and history of uploaded log files."""
    try:
        records = db.query(LogMetadata).order_by(LogMetadata.upload_timestamp.desc()).all()
        history = [r.to_dict() for r in records]
        
        if not history:
            return {
                "latest": None,
                "history": [],
                "cumulative": {
                    "total_logs": 0,
                    "error_count": 0,
                    "warning_count": 0
                }
            }
            
        # Calculate cumulative metrics across all files
        total_logs = sum(r.total_logs for r in records)
        error_count = sum(r.error_count for r in records)
        warning_count = sum(r.warning_count for r in records)
        
        return {
            "latest": history[0],
            "history": history,
            "cumulative": {
                "total_logs": total_logs,
                "error_count": error_count,
                "warning_count": warning_count
            }
        }
    except Exception as e:
        logger.error(f"Error reading logs summary from database: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database lookup error."
        )
