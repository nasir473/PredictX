# PredictX — AI-Powered AIOps Platform

PredictX is an AI-powered AIOps (Artificial Intelligence for IT Operations) starter platform designed to ingest system logs, compute performance metrics, index raw logs/incidents for semantic similarity, and provide operations teams with a rich diagnostics user interface.

It leverages local LLM inference (Llama3 via Ollama) and a Retrieval-Augmented Generation (RAG) architecture to provide real-time root-cause analysis, chronological event timelines, and an operations copilot.

---

## 🏗️ Project Architecture Diagram

PredictX uses a decoupled frontend-backend architecture. The services communicate asynchronously over standard REST protocols, with the backend container bridging out to the local Ollama daemon for LLM generation.

```mermaid
flowchart TD
    subgraph Frontend [Streamlit UI :8501]
        Dashboard[Logs Dashboard]
        PlotlyChart[Plotly Performance Charts]
        CorrelationBoard[Incident Correlation Board]
        CopilotChat[Operations Copilot Chat]
    end

    subgraph Backend [FastAPI Engine :8000]
        Main[main.py Entrypoint]
        HealthRouter[routers/health.py]
        LogsRouter[routers/logs.py]
        AIRouter[routers/ai.py]
        TimelineRouter[routers/timeline.py]
        CorrelationRouter[routers/correlation.py]
        CopilotRouter[routers/copilot.py]
        ChromaService[services/chroma_service.py]
        SQLAlchemy[database/connection.py & models.py]
    end

    subgraph Host_Services [Local Host Machine]
        Ollama[Ollama Server :11434 - llama3]
    end

    subgraph Storage [Persistence Layer]
        SQLite[(SQLite DB: predictx.db)]
        ChromaDB[(Chroma Vector DB: vector_db/)]
        AppLogs[(App Log File: logs/predictx.log)]
    end

    Dashboard -->|HTTP GET /logs-summary| LogsRouter
    CorrelationBoard -->|HTTP POST /correlation/diagnose| CorrelationRouter
    CopilotChat -->|HTTP POST /copilot/chat| CopilotRouter
    
    LogsRouter -->|ORMs| SQLAlchemy
    SQLAlchemy --> SQLite
    
    LogsRouter -->|Index Documents| ChromaService
    ChromaService --> ChromaDB

    CorrelationRouter -->|Fetch context| ChromaService
    CorrelationRouter -->|Llama3 Prompts| Ollama
    CopilotRouter -->|Semantic RAG| ChromaService
    CopilotRouter -->|Llama3 Prompts| Ollama
    AIRouter -->|Llama3 Prompts| Ollama
```

---

## ✨ Core Features

*   **Log Ingestion & Metric Calculations:** Ingest and parse system logs from CSVs, calculating real-time error rates, volume trends, and API latencies.
*   **Vector Search & Indexing:** Local vector engine using `SentenceTransformer` (`all-MiniLM-L6-v2`) and **ChromaDB** to index historical incidents and perform semantic similarity lookups.
*   **Incident Correlation Engine:** Evaluates anomalies and returns unified correlation reports (diagnosis, affected services, impact, recommended fixes, confidence levels) in a single LLM request.
*   **Chronological RCA Timelines:** Organizes system events into sequential steps to help engineers quickly map the progression of outages.
*   **Interactive Operations Copilot:** Chat interface leveraging RAG to answer queries based on past incidents and standard operating procedures (SOPs).
*   **Offline-Ready:** Set up for complete air-gapped security. The embedding weights are pre-baked inside the container, and Ollama hosts LLM logic locally.

---

## 📁 Directory Structure

```text
predictx/
│
├── backend/
│   ├── main.py              # Application entrypoint, logging, and router registration
│   ├── routers/
│   │   ├── health.py        # GET /health check
│   │   ├── logs.py          # GET /logs/logs-summary, POST /logs/upload-logs
│   │   ├── ai.py            # POST /ai/diagnose log analysis
│   │   ├── retrieval.py     # POST /retrieval/query semantic incident search
│   │   ├── copilot.py       # POST /copilot/chat operations bot
│   │   ├── timeline.py      # POST /timeline/generate chronological event steps
│   │   └── correlation.py   # POST /correlation/diagnose unified RCA analyzer
│   ├── database/
│   │   ├── connection.py    # SQLite engine configuration and session provider
│   │   └── models.py        # SQLAlchemy models (LogMetadata, Incident)
│   └── services/
│       ├── chroma_service.py # Core client for indexing & querying ChromaDB collections
│       ├── ai_diagnostics.py # Connects to Ollama for error diagnostics (with fallbacks)
│       ├── copilot_service.py # RAG pipeline querying similarity and chatting
│       ├── timeline_service.py # Sequence builder for chronological log events
│       └── correlation_engine.py # Unified incident analysis orchestrator
│
├── frontend/
│   └── streamlit_app.py     # Interactive operations dashboard and diagnostic boards
│
├── data/
│   ├── sample_logs.csv      # Auto-generated operations log templates
│   └── sample_incidents.csv # Seed library of historic system outages
│
├── requirements.txt         # Production-pinned Python libraries
├── Dockerfile               # Production container definition (pre-bakes ML weights)
├── docker-compose.yml       # Composes Streamlit, FastAPI, and Docker network bridge
├── data_generator.py        # Python script to generate mock log & incident datasets
└── README.md                # Project documentation
```

---

## 🚀 Execution Guide

### Prerequisite: Ollama Setup on macOS Host (Mac Mini)
Since Ollama runs as a local daemon on your host, you must allow Docker containers to bridge to it:
1. Quit the Ollama macOS desktop/menu bar application.
2. Launch Ollama manually in your host terminal to bind to all interfaces:
   ```bash
   OLLAMA_HOST=0.0.0.0 ollama serve
   ```
3. In another terminal, pull the required model:
   ```bash
   ollama pull llama3
   ```

---

### Option A: Running with Docker (Recommended)

Docker Compose is optimized for isolated volume speeds and offline ML operations.

#### 1. Build and Start Services
```bash
docker compose up -d --build
```
*   **`--build`** triggers Dockerfile build steps. The build caches the `SentenceTransformer` models, so the image is fully air-gapped and starts instantly.
*   **`/app/model_cache`** is declared as an anonymous volume to protect preloaded weights from being overwritten by local bind mounts.
*   **`host.docker.internal`** redirects traffic to the host Ollama daemon.

#### 2. Service Endpoints
*   **Streamlit Frontend Dashboard:** [http://localhost:8501](http://localhost:8501)
*   **FastAPI Interactive Swagger Specs:** [http://localhost:8000/docs](http://localhost:8000/docs)
*   **API Health Status:** [http://localhost:8000/health](http://localhost:8000/health)

---

### Option B: Running Locally (Bare Metal)

#### 1. Create and Activate Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

#### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

#### 3. Seed Mock Datasets
Generate the sample incident and raw logs datasets locally:
```bash
python3 data_generator.py
```

#### 4. Run the API Engine
```bash
python3 -m backend.main
```
The server will initialize `predictx.db`, auto-seed incidents into SQLite and ChromaDB, and listen on `http://localhost:8000`.

#### 5. Run the Streamlit UI
In a separate terminal tab:
```bash
streamlit run frontend/streamlit_app.py
```
Access the client dashboard at `http://localhost:8501`.

---

## ☁️ Option C: Cloud Deployment (Multi-Architecture)

To build a single image compatible with both ARM64 (Apple Silicon, AWS Graviton) and AMD64 (Intel/AMD VMs) cloud nodes:

```bash
# Initialize buildx builder
docker buildx create --use

# Build and push the cross-architecture production image
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t your-registry/predictx:latest \
  --push .
```

*For deployment instructions on AWS EC2 VMs, we recommend allocating at least a `g4dn.xlarge` instance (if GPU-accelerated Ollama is needed) or a `t3.xlarge` instance (minimum 16 GB host RAM required for CPU-based Ollama execution).*
