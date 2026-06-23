# PredictX — AI-Powered AIOps Foundation (Phase 1 MVP)

PredictX is an AI-powered AIOps (Artificial Intelligence for IT Operations) starter platform designed to ingest system logs, compute performance metrics, index raw logs/incidents for semantic similarity, and provide operations teams with a rich diagnostics user interface.

This codebase represents **Phase 1 (MVP Foundation Only)**: a clean, containerized, and modular architecture engineered using Python 3.12, FastAPI, Streamlit, SQLite, and ChromaDB.

---

## 🏗️ Project Architecture Diagram

PredictX uses a decoupled frontend-backend architecture. The services communicate asynchronously over standard REST protocols.

```mermaid
flowchart TD
    subgraph Frontend [Streamlit UI :8501]
        Dashboard[Logs Dashboard]
        PlotlyChart[Plotly Chart Component]
        Uploader[CSV File Uploader]
    end

    subgraph Backend [FastAPI Engine :8000]
        Main[main.py Entrypoint]
        HealthRouter[routers/health.py]
        LogsRouter[routers/logs.py]
        ChromaService[services/chroma_service.py]
        SQLAlchemy[database/connection.py & models.py]
    end

    subgraph Storage [Persistence Layer]
        SQLite[(SQLite DB: predictx.db)]
        ChromaDB[(Chroma Vector DB: vector_db/)]
        AppLogs[(App Log File: logs/predictx.log)]
    end

    Uploader -->|HTTP POST /logs/upload-logs| LogsRouter
    Dashboard -->|HTTP GET /logs/logs-summary| LogsRouter
    Dashboard -->|HTTP GET /health| HealthRouter

    LogsRouter -->|ORMs| SQLAlchemy
    SQLAlchemy --> SQLite
    
    LogsRouter -->|Index Documents| ChromaService
    ChromaService --> ChromaDB

    Main -->|File Logging| AppLogs
```

---

## 📁 Directory Structure

```text
predictx/
│
├── backend/
│   ├── main.py              # Application entrypoint & logging config
│   ├── routers/
│   │   ├── health.py        # GET /health router
│   │   └── logs.py          # POST /upload-logs & GET /logs-summary
│   ├── services/
│   │   └── chroma_service.py # Vector database client interface stubs
│   ├── database/
│   │   ├── connection.py    # SQLAlchemy engine, session maker & dependencies
│   │   └── models.py        # SQLite database tables (LogMetadata, Incident)
│   └── models/              # Reserved folder for core schemas (Type Hints)
│
├── frontend/
│   └── streamlit_app.py     # Streamlit analytics user interface
│
├── data/
│   ├── sample_logs.csv      # Auto-generated operations log file (150 lines)
│   └── sample_incidents.csv # Auto-generated historical incident library (60 lines)
│
├── vector_db/               # Directory housing local ChromaDB collections
│
├── logs/                    # Location of application logger files
│   └── predictx.log         # Standard python log file output
│
├── tests/                   # Reserved directory for test suites
│
├── data_generator.py        # Local Python utility to generate sample datasets
│
├── requirements.txt         # Pinned production Python dependencies
│
├── Dockerfile               # Production-grade Python multi-use container blueprint
│
├── docker-compose.yml       # Orchestrates frontend & backend service runtime
│
└── README.md                # Project documentation
```

---

## 🚀 Execution Guide

### Prerequisite Setup
1. Ensure **Python 3.12** is installed locally.
2. Clone/open the project directory in your workspace.

---

### Option A: Running Locally (Bare Metal)

#### 1. Setup Virtual Environment
Create and activate a virtual environment to manage dependencies cleanly:
```bash
python3 -m venv venv
source venv/bin/activate
```

#### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

#### 3. Generate Datasets
Run the data generator to seed the sample log files and historical incident lists:
```bash
python3 data_generator.py
```
This generates `data/sample_logs.csv` and `data/sample_incidents.csv`.

#### 4. Run the Backend API Server
Start the FastAPI server:
```bash
python3 -m backend.main
```
The server will initialize `predictx.db`, auto-seed the SQLite/ChromaDB databases with the generated incidents, and bind to `http://localhost:8000`. You can view the API documentation at `http://localhost:8000/docs`.

#### 5. Run the Streamlit Dashboard UI
In a separate terminal tab (with active virtual environment), run:
```bash
streamlit run frontend/streamlit_app.py
```
This opens the frontend dashboard in your default browser at `http://localhost:8501`.

---

### Option B: Running with Docker (Recommended for Local, Virtual & Cloud)

The Docker configuration has been fully optimized to run seamlessly across all operating systems, virtualized environments, and cloud providers (AWS, GCP, Azure).

#### Key Enhancements:
1. **Pre-baked Embedding Model**: The `SentenceTransformer('all-MiniLM-L6-v2')` model is pre-downloaded and baked into the image cache at build-time. This eliminates runtime model downloads, supports **completely offline execution**, and cuts first-request start latencies to zero.
2. **OS-Independent Named Volume**: A named Docker volume (`predictx_data`) is mapped to `/app/data_store`. This guarantees native, high-speed disk I/O for SQLite and ChromaDB, bypassing the slow file-sharing layers on macOS/Windows and preventing database locks (`SQLITE_BUSY`).
3. **Clean Build Context**: A `.dockerignore` file ensures host files like local virtual environments (`venv/`), databases (`predictx.db`), and cache folders are not copied into the container, keeping the final image lean.

#### 1. Build and Start Services
Execute the compose command from the root directory:
```bash
docker compose up --build
```

#### 2. Service Endpoints
Once startup is complete, check out these local links:
*   **Streamlit Frontend UI**: [http://localhost:8501](http://localhost:8501)
*   **FastAPI Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
*   **API Health Endpoint**: [http://localhost:8000/health](http://localhost:8000/health)

---

### ☁️ Option C: Building for the Cloud (Multi-Architecture Support)
To build a single image compatible with both ARM64 (Apple Silicon Mac nodes, AWS Graviton) and AMD64 (Standard Intel/AMD virtual machines or GCP/AWS cloud instances), you can use Docker's `buildx` utility:

```bash
# Enable buildx context
docker buildx create --use

# Build and push a multi-architecture production image
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t your-registry/predictx:latest \
  --push .
```

---

## 🔮 Phase 2 Roadmap: AI & ML Integration

Once the Phase 1 foundation is validated, Phase 2 should implement the following capabilities:

### 1. Vector Embeddings with Sentence Transformers
*   Implement `SentenceTransformer("all-MiniLM-L6-v2")` inside `backend/services/chroma_service.py`.
*   Convert log messages and incident summaries into vectors before indexing in ChromaDB.
*   Enable semantic lookup to compare new logs against historical incidents.

### 2. Retrieval-Augmented Generation (RAG)
*   Integrate LangChain or Ollama to host a local LLM model (such as `llama3` or `mistral`).
*   Retrieve matching incidents from ChromaDB when an error log is detected.
*   Feed the error context + similar historical incidents into the LLM prompt.
*   Return AI-generated root cause analysis and resolution suggestions directly to the Streamlit UI.

### 3. Log Anomaly Detection
*   Incorporate Scikit-Learn or PyTorch to learn standard baseline patterns of logs.
*   Highlight timestamps showing anomalies, sequence variations, or volume spikes.
