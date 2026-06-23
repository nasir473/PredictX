import os
import requests
import uuid
import pandas as pd
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv

# Load env variables
load_dotenv()

# Configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# --- Streamlit Page Customization ---
st.set_page_config(
    page_title="PredictX | AIOps Log Anomaly Engine",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling rules
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .metric-card {
        background-color: white;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);
        border: 1px solid #e9ecef;
        text-align: center;
    }
    .metric-value {
        font-size: 32px;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 5px;
    }
    .metric-label {
        font-size: 14px;
        font-weight: 500;
        color: #6b7280;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    </style>
""", unsafe_allow_html=True)

# Helper function to check API health
def check_api_health() -> bool:
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=3)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False

# Helper to fetch general log statistics history
def fetch_logs_summary() -> dict:
    try:
        response = requests.get(f"{BACKEND_URL}/logs/logs-summary", timeout=5)
        if response.status_code == 200:
            return response.json()
    except requests.exceptions.RequestException:
        pass
    return {"latest": None, "history": [], "cumulative": {"total_logs": 0, "error_count": 0, "warning_count": 0}}

# --- Application Sidebar ---
with st.sidebar:
    st.image("https://img.icons8.com/color/96/shield.png", width=70)
    st.title("PredictX Control Panel")
    st.markdown("---")
    
    # Check backend service health
    api_online = check_api_health()
    if api_online:
        st.success("🟢 API Backend: Online")
    else:
        st.error("🔴 API Backend: Offline")
        st.info("Ensure the FastAPI backend is running at: " + BACKEND_URL)
        
    st.markdown("---")
    st.markdown("### Upload Log Dataset")
    uploaded_file = st.file_uploader(
        "Choose a CSV file containing logs (required columns: timestamp, host, service, severity, message)",
        type=["csv"],
        help="Upload CSV logs containing service runtimes."
    )
    
    st.markdown("---")
    st.markdown("💡 **Feature Scope:**")
    st.caption("✅ Phase 1: Log ingestion & severity breakdown")
    st.caption("✅ Phase 2: AI Diagnostics (Ollama/Llama3)")
    st.caption("✅ Phase 3: RAG — Historical Incident Retrieval")
    st.caption("✅ Phase 4: Incident Copilot Chat Panel")

# --- Main Layout Header ---
st.title("🛡️ PredictX — AIOps Log Anomaly Engine")
st.markdown("Analyze system log streams, identify anomalies, and troubleshoot incidents using conversational RAG.")

# Create tabs for clean separation of dashboard metrics and conversational assistant
tab_dashboard, tab_copilot = st.tabs(["📊 Analytics & Diagnostics", "💬 Incident Copilot Chat"])

with tab_dashboard:
    # --- Process Log Ingestion Upload ---
    if uploaded_file is not None:
        if "last_uploaded_name" not in st.session_state or st.session_state["last_uploaded_name"] != uploaded_file.name:
            if not api_online:
                st.error("Unable to upload logs: FastAPI backend service is offline.")
            else:
                with st.spinner("Uploading and analyzing log stream..."):
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "text/csv")}
                    try:
                        response = requests.post(f"{BACKEND_URL}/logs/upload-logs", files=files, timeout=30)
                        if response.status_code == 201:
                            st.session_state["uploaded_log_data"] = response.json()
                            st.session_state["last_uploaded_name"] = uploaded_file.name
                            # Clear previous diagnostics to prevent stale summaries
                            for key in ["ai_diagnostics", "rag_diagnostics", "similar_incidents", "rca_timeline", "correlation_analysis"]:
                                if key in st.session_state:
                                    del st.session_state[key]
                            st.toast("Logs uploaded successfully!", icon="✅")
                        else:
                            error_detail = response.json().get("detail", "Unknown server error")
                            st.error(f"Failed to process logs: {error_detail}")
                    except Exception as e:
                        st.error(f"Error connecting to backend: {str(e)}")

    # --- Load Statistics Data ---
    stats = fetch_logs_summary()
    latest_run = st.session_state.get("uploaded_log_data")

    # Decide what metrics and data to show (latest run uploaded, or cumulative historical)
    if latest_run:
        st.info(f"📁 Displaying analysis for uploaded file: **{st.session_state['last_uploaded_name']}**")
        total_logs = latest_run["metadata"]["total_logs"]
        errors = latest_run["metadata"]["error_count"]
        warnings = latest_run["metadata"]["warning_count"]
        
        distribution_dict = latest_run["severity_distribution"]
        preview_rows = latest_run["preview"]
    else:
        st.markdown("### Cumulative Workspace Health")
        total_logs = stats["cumulative"]["total_logs"]
        errors = stats["cumulative"]["error_count"]
        warnings = stats["cumulative"]["warning_count"]
        
        # Cumulative distribution if we don't have active file
        distribution_dict = {"ERROR": errors, "WARNING": warnings}
        if total_logs > (errors + warnings):
            distribution_dict["INFO/DEBUG"] = total_logs - (errors + warnings)
        preview_rows = []

    # --- Render Metric KPI Cards ---
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-value">{total_logs:,}</div>'
            f'<div class="metric-label">Total Logs Ingested</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    with col2:
        # Use distinct orange/red coloring for errors to attract attention
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-value" style="color: #ef4444;">{errors:,}</div>'
            f'<div class="metric-label">Error Count</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    with col3:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-value" style="color: #f59e0b;">{warnings:,}</div>'
            f'<div class="metric-label">Warning Count</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.markdown("---")

    # --- Layout: Severity Chart & File History ---
    chart_col, table_col = st.columns([1, 1])

    with chart_col:
        st.subheader("Severity Distribution")
        if total_logs > 0:
            # Format distribution data
            chart_df = pd.DataFrame([
                {"Severity": k, "Count": v} for k, v in distribution_dict.items() if v > 0
            ])
            
            # Sleek color mapping matching typical operations palettes
            color_map = {
                "ERROR": "#ef4444",
                "WARNING": "#f59e0b",
                "INFO": "#3b82f6",
                "DEBUG": "#10b981",
                "INFO/DEBUG": "#6b7280"
            }
            
            fig = px.pie(
                chart_df,
                names="Severity",
                values="Count",
                hole=0.4,
                color="Severity",
                color_discrete_map=color_map,
                height=300
            )
            fig.update_layout(margin=dict(t=10, b=10, l=10, r=10))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No log data available to build severity distribution charts.")

    with table_col:
        st.subheader("Ingestion History")
        if stats["history"]:
            history_df = pd.DataFrame(stats["history"])
            history_df["upload_timestamp"] = pd.to_datetime(history_df["upload_timestamp"])
            history_df["Uploaded At"] = history_df["upload_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
            history_df = history_df.rename(columns={
                "filename": "Filename",
                "total_logs": "Total Logs",
                "error_count": "Errors",
                "warning_count": "Warnings"
            })
            st.dataframe(
                history_df[["Filename", "Uploaded At", "Total Logs", "Errors", "Warnings"]],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No historical file uploads found in SQLite database.")

    # --- Helper: build log lines from preview rows ---
    def build_log_lines(rows, limit=100):
        """Build formatted log line strings from preview row dicts."""
        lines = []
        for row in rows[:limit]:
            line = (
                f"[{row.get('timestamp', '')}] host={row.get('host', '')} "
                f"service={row.get('service', '')} severity={row.get('severity', '')} "
                f"message={row.get('message', '')}"
            )
            lines.append(line)
        return lines

    # --- AI Diagnostics Section ---
    if latest_run and preview_rows:
        st.markdown("---")
        st.subheader("🤖 AI Incident Diagnostics (Ollama / Llama3)")
        
        col_btn, col_status = st.columns([1, 4])
        with col_btn:
            run_analysis = st.button("🔍 Run AI Diagnostics", type="primary", use_container_width=True)
            
        if run_analysis:
            log_lines = build_log_lines(preview_rows)
                
            with st.spinner("AI is analyzing log signatures... Please wait."):
                try:
                    response = requests.post(f"{BACKEND_URL}/ai/analyze", json={"logs": log_lines}, timeout=90)
                    if response.status_code == 200:
                        st.session_state["ai_diagnostics"] = response.json()
                        st.toast("AI analysis complete!", icon="🤖")
                    else:
                        st.error(f"AI Diagnostics failed: {response.text}")
                except Exception as e:
                    st.error(f"Error calling diagnostics backend: {str(e)}")
                    
        diagnostics = st.session_state.get("ai_diagnostics")
        if diagnostics:
            col_diag1, col_diag2 = st.columns(2)
            with col_diag1:
                st.info(f"**📝 AI Incident Summary**\n\n{diagnostics.get('summary', '')}")
                st.warning(f"**⚠️ System Impact**\n\n{diagnostics.get('impact', '')}")
            with col_diag2:
                st.error(f"**🔍 Root Cause Analysis**\n\n{diagnostics.get('root_cause', '')}")
                st.success(f"**💡 Actionable Recommendations**\n\n{diagnostics.get('recommendation', '')}")

    # --- Phase 5 & 5.5: Event Timeline & Correlation RCA ---
    if latest_run and preview_rows:
        st.markdown("---")
        st.subheader("⏱️ Root Cause Analysis Event Timeline & Correlation")
        
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            run_timeline = st.button("⏱️ Generate Chronological Event Timeline", type="secondary", use_container_width=True)
        with col_btn2:
            run_correlation = st.button("🧠 Run Correlated Incident Investigation", type="primary", use_container_width=True)
            
        if run_timeline:
            log_lines = build_log_lines(preview_rows)
            logs_text = "\n".join(log_lines)
            
            with st.spinner("Analyzing logs and compiling chronological sequence..."):
                try:
                    response = requests.post(f"{BACKEND_URL}/api/timeline", json={"logs": logs_text}, timeout=90)
                    if response.status_code == 200:
                        st.session_state["rca_timeline"] = response.json()
                        # Clear old correlation report to prevent mixing layouts
                        if "correlation_analysis" in st.session_state:
                            del st.session_state["correlation_analysis"]
                        st.toast("RCA Timeline generated!", icon="⏱️")
                    else:
                        st.error(f"Timeline generation failed: {response.text}")
                except Exception as e:
                    st.error(f"Error calling timeline backend: {str(e)}")
                    
        if run_correlation:
            log_lines = build_log_lines(preview_rows)
            logs_text = "\n".join(log_lines)
            
            with st.spinner("Correlating timeline events and matching historical logs..."):
                try:
                    response = requests.post(f"{BACKEND_URL}/api/correlation/analyze", json={"logs": logs_text}, timeout=180)
                    if response.status_code == 200:
                        st.session_state["correlation_analysis"] = response.json()
                        # Clear standard timeline to avoid visual duplication
                        if "rca_timeline" in st.session_state:
                            del st.session_state["rca_timeline"]
                        st.toast("Correlated investigation complete!", icon="🧠")
                    else:
                        st.error(f"Incident correlation failed: {response.text}")
                except Exception as e:
                    st.error(f"Error calling correlation backend: {str(e)}")
                    
        # Render layout case A: Combined Correlation Analysis Report
        corr_analysis = st.session_state.get("correlation_analysis")
        if corr_analysis:
            st.markdown("### 🏥 Correlated Incident Investigation Board")
            
            # Key statistics / headers
            conf = corr_analysis.get("confidence", 0.0)
            if conf >= 0.85:
                conf_badge = f"🟢 **{conf:.1%}** (High Confidence)"
            elif conf >= 0.70:
                conf_badge = f"🟡 **{conf:.1%}** (Medium Confidence)"
            else:
                conf_badge = f"🔴 **{conf:.1%}** (Low Confidence)"
                
            col_hdr1, col_hdr2 = st.columns(2)
            with col_hdr1:
                st.markdown(f"**Primary Affected Service:** `{corr_analysis.get('affected_service')}`")
            with col_hdr2:
                st.markdown(f"**Diagnostic Confidence:** {conf_badge}")
                
            st.markdown("---")
            
            # Root Cause / Impact / Recommendations
            col_rc1, col_rc2 = st.columns(2)
            with col_rc1:
                st.info(f"**🔍 Unified Root Cause Diagnosis**\n\n{corr_analysis.get('root_cause')}")
                st.warning(f"**⚠️ Consolidated System & Business Impact**\n\n{corr_analysis.get('impact')}")
            with col_rc2:
                st.success(f"**💡 Actionable Recommended Actions**\n\n{corr_analysis.get('recommendation')}")
                
            # Chronological Timeline
            events = corr_analysis.get("timeline", [])
            if events:
                st.markdown("#### 🗓️ Chronological Timeline of Correlated Events")
                for idx, ev in enumerate(events):
                    sev = ev.get("severity", "Medium")
                    
                    if sev == "Critical":
                        badge_color = "🔴 Critical"
                    elif sev == "High":
                        badge_color = "🟠 High"
                    elif sev == "Medium":
                        badge_color = "🟡 Medium"
                    else:
                        badge_color = "🟢 Low"
                        
                    expander_label = f"⏰ **{ev.get('timestamp')}** | **{ev.get('event')}** — {badge_color}"
                    
                    with st.expander(expander_label, expanded=(idx == 0)):
                        st.markdown(f"**Event:** {ev.get('event')}")
                        st.markdown(f"**Description:** {ev.get('description')}")
                        st.markdown(f"**Possible Impact:** {ev.get('possible_impact')}")
                        
                    if idx < len(events) - 1:
                        st.markdown(
                            "<div style='text-align: center; margin: 10px 0; font-size: 20px; color: #9ca3af;'>⬇️</div>", 
                            unsafe_allow_html=True
                        )
            
            # Supporting Historical Incidents with Similarity scores
            supporting_inc = corr_analysis.get("supporting_incidents", [])
            if supporting_inc:
                st.markdown("#### 📚 Supporting Historical Incidents (Vector Context)")
                for inc in supporting_inc:
                    score = inc.get("similarity_score", 0.0)
                    if score >= 0.5:
                        score_indicator = "🟢"
                    elif score >= 0.3:
                        score_indicator = "🟡"
                    else:
                        score_indicator = "🔴"
                        
                    with st.expander(f"{score_indicator} **{inc.get('incident_id')}** — Similarity: {score:.2%}"):
                        st.markdown(f"**Summary:** {inc.get('summary')}")
                        st.markdown(f"**Root Cause:** {inc.get('root_cause')}")
                        st.markdown(f"**Resolution:** {inc.get('resolution')}")
            
            latency = corr_analysis.get("latency_ms", 0.0)
            ret_latency = corr_analysis.get("retrieval_time_ms", 0.0)
            st.caption(
                f"⏱️ Total Latency: **{latency:,}ms** (Vector Search: **{ret_latency:,}ms**) | "
                f"Prompt tokens: **{corr_analysis.get('prompt_tokens', 0)}** | "
                f"Completion tokens: **{corr_analysis.get('completion_tokens', 0)}**"
            )
            
        # Render layout case B: Standard Event Timeline Only (Phase 5)
        timeline_data = st.session_state.get("rca_timeline")
        if timeline_data:
            events = timeline_data.get("timeline", [])
            latency = timeline_data.get("latency_ms", 0.0)
            
            if events:
                st.markdown("### 🗓️ Event Chronology")
                for idx, ev in enumerate(events):
                    sev = ev.get("severity", "Medium")
                    
                    if sev == "Critical":
                        badge_color = "🔴 Critical"
                    elif sev == "High":
                        badge_color = "🟠 High"
                    elif sev == "Medium":
                        badge_color = "🟡 Medium"
                    else:
                        badge_color = "🟢 Low"
                        
                    expander_label = f"⏰ **{ev.get('timestamp')}** | **{ev.get('event')}** — {badge_color}"
                    
                    with st.expander(expander_label, expanded=(idx == 0)):
                        st.markdown(f"**Event:** {ev.get('event')}")
                        st.markdown(f"**Description:** {ev.get('description')}")
                        st.markdown(f"**Possible Impact:** {ev.get('possible_impact')}")
                        
                    if idx < len(events) - 1:
                        st.markdown(
                            "<div style='text-align: center; margin: 10px 0; font-size: 20px; color: #9ca3af;'>⬇️</div>", 
                            unsafe_allow_html=True
                        )
                
                st.caption(
                    f"⏱️ Generation latency: **{latency:,}ms** | "
                    f"Prompt tokens: **{timeline_data.get('prompt_tokens', 0)}** | "
                    f"Completion tokens: **{timeline_data.get('completion_tokens', 0)}**"
                )
            else:
                st.info("No events found in the timeline.")

    # --- Phase 3: Similar Historical Incidents ---
    if latest_run and preview_rows:
        st.markdown("---")
        st.subheader("📚 Similar Historical Incidents (RAG)")
        
        col_retrieve, col_rag = st.columns(2)
        
        with col_retrieve:
            find_similar = st.button("🔎 Find Similar Incidents", type="secondary", use_container_width=True)
        
        with col_rag:
            run_rag = st.button("🧠 Run AI Diagnostics with Historical Context", type="primary", use_container_width=True)
        
        # --- Find Similar Incidents ---
        if find_similar:
            log_lines = build_log_lines(preview_rows)
            log_text = "\n".join(log_lines)
            
            with st.spinner("Searching vector store for similar historical incidents..."):
                try:
                    response = requests.post(
                        f"{BACKEND_URL}/api/retrieve-incidents",
                        json={"log_text": log_text, "top_k": 5},
                        timeout=30
                    )
                    if response.status_code == 200:
                        st.session_state["similar_incidents"] = response.json().get("matches", [])
                        st.toast("Similar incidents retrieved!", icon="📚")
                    else:
                        st.error(f"Retrieval failed: {response.text}")
                except Exception as e:
                    st.error(f"Error retrieving similar incidents: {str(e)}")
        
        # --- Run RAG-Enhanced Analysis ---
        if run_rag:
            log_lines = build_log_lines(preview_rows)
            log_text = "\n".join(log_lines)
            
            with st.spinner("Step 1/2: Retrieving similar historical incidents..."):
                try:
                    retrieve_resp = requests.post(
                        f"{BACKEND_URL}/api/retrieve-incidents",
                        json={"log_text": log_text, "top_k": 5},
                        timeout=30
                    )
                    if retrieve_resp.status_code == 200:
                        incidents = retrieve_resp.json().get("matches", [])
                        st.session_state["similar_incidents"] = incidents
                    else:
                        incidents = []
                        st.warning("Could not retrieve similar incidents. Running without historical context.")
                except Exception as e:
                    incidents = []
                    st.warning(f"Retrieval error: {str(e)}. Running without historical context.")
            
            with st.spinner("Step 2/2: Running AI diagnostics with historical context..."):
                try:
                    rag_resp = requests.post(
                        f"{BACKEND_URL}/ai/analyze-with-context",
                        json={"logs": log_lines, "historical_incidents": incidents},
                        timeout=90
                    )
                    if rag_resp.status_code == 200:
                        st.session_state["rag_diagnostics"] = rag_resp.json()
                        st.toast("RAG-enhanced analysis complete!", icon="🧠")
                    else:
                        st.error(f"RAG analysis failed: {rag_resp.text}")
                except Exception as e:
                    st.error(f"Error during RAG analysis: {str(e)}")
        
        # --- Display Similar Incidents ---
        similar = st.session_state.get("similar_incidents")
        if similar:
            st.markdown("#### 🔎 Top Matching Historical Incidents")
            for i, inc in enumerate(similar):
                score = inc.get("similarity_score", 0)
                inc_id = inc.get("incident_id", "N/A")
                
                # Color-code the similarity score badge
                if score >= 0.5:
                    score_color = "🟢"
                elif score >= 0.3:
                    score_color = "🟡"
                else:
                    score_color = "🔴"
                
                with st.expander(f"{score_color} **{inc_id}** — Similarity: {score:.2%}", expanded=(i == 0)):
                    st.markdown(f"**Summary:** {inc.get('summary', 'N/A')}")
                    st.markdown(f"**Root Cause:** {inc.get('root_cause', 'N/A')}")
                    st.markdown(f"**Resolution:** {inc.get('resolution', 'N/A')}")
        
        # --- Display RAG Diagnostics ---
        rag_diag = st.session_state.get("rag_diagnostics")
        if rag_diag:
            st.markdown("#### 🧠 RAG-Enhanced Diagnostics")
            col_rag1, col_rag2 = st.columns(2)
            with col_rag1:
                st.info(f"**📝 AI Incident Summary (RAG)**\n\n{rag_diag.get('summary', '')}")
                st.warning(f"**⚠️ System Impact (RAG)**\n\n{rag_diag.get('impact', '')}")
            with col_rag2:
                st.error(f"**🔍 Root Cause Analysis (RAG)**\n\n{rag_diag.get('root_cause', '')}")
                st.success(f"**💡 Recommendations (RAG)**\n\n{rag_diag.get('recommendation', '')}")

    # --- Data Preview Section ---
    st.markdown("---")
    st.subheader("Ingested Log Stream Preview")

    if latest_run and preview_rows:
        preview_df = pd.DataFrame(preview_rows)
        # Ensure correct columns order
        display_cols = ["timestamp", "host", "service", "severity", "message"]
        existing_display_cols = [c for c in display_cols if c in preview_df.columns]
        
        # Text search box to query preview locally
        search_query = st.text_input("🔍 Local Filter Preview Logs (Type regex or string search term):")
        if search_query:
            preview_df = preview_df[
                preview_df["message"].str.contains(search_query, case=False, na=False) |
                preview_df["service"].str.contains(search_query, case=False, na=False) |
                preview_df["host"].str.contains(search_query, case=False, na=False)
            ]
            
        st.caption(f"Showing up to 100 entries of file. Found {len(preview_df)} matching lines.")
        st.dataframe(preview_df[existing_display_cols], use_container_width=True, hide_index=True)
    else:
        # Instructions panel
        st.markdown("""
            <div style="background-color: #eff6ff; padding: 25px; border-radius: 8px; border: 1px solid #bfdbfe;">
                <h4 style="color: #1e3a8a; margin-top: 0;">🚀 Ready to upload logs?</h4>
                <p style="color: #1e40af; margin-bottom: 15px;">Follow these steps to analyze system errors and populate the vector store:</p>
                <ol style="color: #1e40af; margin-bottom: 0;">
                    <li>Locate the auto-generated test files inside the <code>data/</code> folder.</li>
                    <li>In the left sidebar, click <b>"Browse files"</b>.</li>
                    <li>Select and upload <b><code>sample_logs.csv</code></b>.</li>
                    <li>View interactive stats, filter log rows, and check out database history instantly.</li>
                </ol>
            </div>
        """, unsafe_allow_html=True)


with tab_copilot:
    # 1. State Initialization
    if "copilot_session_id" not in st.session_state:
        st.session_state["copilot_session_id"] = str(uuid.uuid4())
    if "copilot_messages" not in st.session_state:
        st.session_state["copilot_messages"] = []

    # Chat Header Section with title and Clear button
    hdr_col, btn_col = st.columns([5, 1.2])
    with hdr_col:
        st.markdown("### 💬 PredictX Incident Copilot")
        st.markdown("Ask natural language questions about active logs, historical incident overlaps, and resolutions.")
    with btn_col:
        clear_conv = st.button("🧹 Clear Chat History", type="secondary", use_container_width=True)
        if clear_conv:
            try:
                # Call backend clear endpoint
                requests.post(
                    f"{BACKEND_URL}/api/copilot/clear", 
                    json={"session_id": st.session_state["copilot_session_id"]}, 
                    timeout=5
                )
            except Exception as e:
                logger.warning(f"Failed to call backend clear: {e}")
            st.session_state["copilot_messages"] = []
            st.session_state["copilot_session_id"] = str(uuid.uuid4())
            st.toast("Conversation logs cleared!", icon="🧹")
            st.rerun()

    st.markdown("---")

    # 2. Extract Log Context for Query Injector
    # Combine active ingested logs as context payload, or default to a baseline statement if no files uploaded
    if latest_run and preview_rows:
        active_lines = []
        for row in preview_rows[:30]:  # Use top 30 logs as active incident focus context
            active_lines.append(
                f"[{row.get('timestamp')}] service={row.get('service')} severity={row.get('severity')} msg={row.get('message')}"
            )
        injected_context = "\n".join(active_lines)
        st.markdown(
            f"⚡ **Active Context:** Linked with `{st.session_state['last_uploaded_name']}` "
            f"({len(preview_rows)} ingested log signatures)."
        )
    else:
        injected_context = "No log dataset uploaded. System is running in static workspace monitoring mode."
        st.markdown("⚠️ **Active Context:** Monitoring mode. Upload logs in sidebar to link logs contextually.")

    # Context override expander for developers
    with st.expander("🛠️ Advanced Copilot Configurations", expanded=False):
        edited_context = st.text_area("Injected Incident Context Logs:", value=injected_context, height=120)
        injected_context = edited_context if edited_context else injected_context
        st.caption("This context is sent to the backend retrieval service alongside your query.")

    st.markdown("---")

    # 3. Render Chat Messages
    # Render previous logs
    for msg in st.session_state["copilot_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            
            # Render structured metadata if present
            if msg["role"] == "assistant":
                if msg.get("supporting_incidents"):
                    with st.expander("🔎 Supporting Historical Incidents Used", expanded=False):
                        for inc in msg["supporting_incidents"]:
                            st.markdown(f"**{inc['incident_id']}** (Similarity: {inc['similarity_score']:.2%})")
                            st.markdown(f"*Summary:* {inc['summary']}")
                            st.markdown(f"*Root Cause:* {inc['root_cause']}")
                            st.markdown(f"*Resolution:* {inc['resolution']}")
                
                if msg.get("recommended_actions"):
                    st.success("**💡 Recommended Resolution Actions:**\n" + "\n".join([f"- {act}" for act in msg["recommended_actions"]]))
                
                if msg.get("latency_ms") is not None:
                    st.caption(f"⏱️ Response latency: **{msg['latency_ms']:,}ms** (Vector search: **{msg['retrieval_time_ms']:,}ms**)")

    # 4. User Chat Query Input Handler
    if query := st.chat_input("Ask a question about database, connection, locks, timeouts, or resolutions..."):
        # Display user message instantly
        with st.chat_message("user"):
            st.markdown(query)
            
        st.session_state["copilot_messages"].append({"role": "user", "content": query})

        # Call backend Chat Copilot API
        with st.spinner("Copilot searching vector store and compiling response..."):
            try:
                payload = {
                    "question": query,
                    "incident_context": injected_context,
                    "session_id": st.session_state["copilot_session_id"]
                }
                
                response = requests.post(f"{BACKEND_URL}/api/copilot/chat", json=payload, timeout=90)
                
                if response.status_code == 200:
                    data = response.json()
                    answer = data["answer"]
                    suporting_inc = data.get("supporting_incidents", [])
                    rec_actions = data.get("recommended_actions", [])
                    latency = data.get("latency_ms", 0.0)
                    retrieval_latency = data.get("retrieval_time_ms", 0.0)
                    
                    # Display assistant message
                    with st.chat_message("assistant"):
                        st.markdown(answer)
                        
                        if suporting_inc:
                            with st.expander("🔎 Supporting Historical Incidents Used", expanded=True):
                                for inc in suporting_inc:
                                    st.markdown(f"**{inc['incident_id']}** (Similarity: {inc['similarity_score']:.2%})")
                                    st.markdown(f"*Summary:* {inc['summary']}")
                                    st.markdown(f"*Root Cause:* {inc['root_cause']}")
                                    st.markdown(f"*Resolution:* {inc['resolution']}")
                        
                        if rec_actions:
                            st.success("**💡 Recommended Resolution Actions:**\n" + "\n".join([f"- {act}" for act in rec_actions]))
                            
                        st.caption(f"⏱️ Response latency: **{latency:,}ms** (Vector search: **{retrieval_latency:,}ms**)")
                    
                    # Append message to list with metadata details
                    st.session_state["copilot_messages"].append({
                        "role": "assistant",
                        "content": answer,
                        "supporting_incidents": suporting_inc,
                        "recommended_actions": rec_actions,
                        "latency_ms": latency,
                        "retrieval_time_ms": retrieval_latency
                    })
                    st.rerun()
                else:
                    st.error(f"Copilot service returned error: {response.text}")
            except Exception as e:
                st.error(f"Failed to query Copilot backend service: {str(e)}")
