import os
import csv
import logging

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
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Import database, routers, and services
from backend.database.connection import engine, Base, SessionLocal
from backend.database.models import Incident
from backend.routers import health, logs, ai, retrieval, copilot, timeline, correlation
from backend.services.chroma_service import get_chroma_service
from backend.services.incident_indexer import index_incidents

# Load environment variables
load_dotenv()

# --- Logging Setup ---
LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
os.makedirs(LOGS_DIR, exist_ok=True)
log_filepath = os.path.join(LOGS_DIR, "predictx.log")

# Setup logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
    handlers=[
        logging.FileHandler(log_filepath, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("predictx")
logger.info("Initializing PredictX AIOps Backend Application...")

# --- Seed Sample Incidents ---
def seed_incidents():
    """Seeds sample incident dataset into SQLite and ChromaDB vector store on startup."""
    db = SessionLocal()
    chroma = get_chroma_service()
    
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sample_incidents.csv")
    
    if not os.path.exists(csv_path):
        logger.warning(f"Seeding skipped: Incident CSV not found at {csv_path}. Run data_generator.py first.")
        db.close()
        return

    try:
        # Check if table already contains incidents
        existing_count = db.query(Incident).count()
        if existing_count > 0:
            logger.info("Incidents database table already seeded. Skipping seeding.")
            db.close()
            return
            
        logger.info(f"Seeding incidents from CSV file: {csv_path}")
        
        seeded_sqlite_incidents = []
        ids = []
        documents = []
        metadatas = []
        
        with open(csv_path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Add to SQLite
                incident = Incident(
                    incident_id=row["incident_id"],
                    summary=row["summary"],
                    root_cause=row["root_cause"],
                    resolution=row["resolution"]
                )
                db.add(incident)
                seeded_sqlite_incidents.append(incident)
                
                # Format text content for ChromaDB indexing
                doc_text = f"Incident Summary: {row['summary']}\nRoot Cause: {row['root_cause']}\nResolution: {row['resolution']}"
                ids.append(row["incident_id"])
                documents.append(doc_text)
                metadatas.append({
                    "incident_id": row["incident_id"],
                    "summary": row["summary"]
                })
                
        # Commit to SQL DB
        db.commit()
        logger.info(f"Successfully seeded {len(seeded_sqlite_incidents)} incidents into SQLite database.")
        
        # Sync to Vector DB
        chroma.add_incidents(ids, documents, metadatas)
        logger.info("Successfully seeded incidents into ChromaDB vector database.")
        
    except Exception as e:
        logger.error(f"Error occurred during incident seeding: {str(e)}", exc_info=True)
        db.rollback()
    finally:
        db.close()

# --- Lifespan Handler ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup actions
    logger.info("Running database migrations...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized successfully.")
    
    # Run Incident Data Seeding
    seed_incidents()
    
    # Phase 3: Index historical incidents with real embeddings for RAG
    index_incidents()
    
    yield
    # Shutdown actions
    logger.info("Shutting down PredictX backend service...")

# --- FastAPI Initialization ---
app = FastAPI(
    title="PredictX Backend Service",
    description="REST API platform for operations metrics, log analysis, and diagnostics storage.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health.router)
app.include_router(logs.router)
app.include_router(ai.router)
app.include_router(retrieval.router)
app.include_router(copilot.router)
app.include_router(timeline.router)
app.include_router(correlation.router)

@app.get("/")
def read_root():
    return {
        "message": "Welcome to PredictX AIOps API Engine. View documentation at /docs",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("API_PORT", 8000))
    host = os.getenv("API_HOST", "0.0.0.0")
    uvicorn.run("backend.main:app", host=host, port=port, reload=True)
# Trigger database re-seeding and indexing initialization

