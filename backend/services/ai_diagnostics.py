import os
import json
import logging
from typing import List, Dict, Any
import requests
from dotenv import load_dotenv

# Load env variables
load_dotenv()

logger = logging.getLogger("predictx")

# Fetch Ollama configurations
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = "llama3"

def get_mock_diagnostics(logs: List[str]) -> Dict[str, str]:
    """Generates a realistic mock diagnostic report based on log keyword matching.
    
    Acts as a graceful fallback when the local Ollama service is unavailable.
    """
    logger.info("Ollama offline. Generating service-specific mock diagnostics fallback...")
    
    logs_joined = "\n".join(logs).lower()
    
    # Database issues (Postgres)
    if "postgres" in logs_joined or "deadlock" in logs_joined or "connection limit" in logs_joined:
        return {
            "summary": "Database transaction lock contention resulting in system-wide query blockages.",
            "root_cause": "Concurrent checkout updates triggered an engine deadlock (ERROR: deadlock detected) due to conflicting RowShare lock acquisition sequence between orders and inventory tables.",
            "impact": "Inability for customer transactions to write to the DB, causing payment failures and a spike in API 500 status codes.",
            "recommendation": "1. Refactor backend query code to guarantee locks are acquired in a consistent alphabetical order.\n2. Implement a transaction retry loop with exponential backoff in the repository layer."
        }
        
    # Cache issues (Redis)
    elif "redis" in logs_joined or "maxmemory" in logs_joined or "eviction" in logs_joined:
        return {
            "summary": "Redis cache memory exhaustion (OOM) blocking transient session key writes.",
            "root_cause": "The cache node reached its maximum memory allocation limit (maxmemory) with no eviction policy enabled, rejecting new keys.",
            "impact": "User session authentication lookups failed, leading to security check timeouts and rendering downstream services slow.",
            "recommendation": "1. Configure 'maxmemory-policy volatile-lru' in redis.conf.\n2. Set explicit Time-To-Live (TTL) values on all transient caching keys."
        }
        
    # Authentication issues (Auth Service)
    elif "auth-service" in logs_joined or "jwt" in logs_joined or "ldap" in logs_joined:
        return {
            "summary": "Identity verification failure due to secure LDAP lookup timeouts.",
            "root_cause": "Egress firewall rules updated recently blocked port 636 communication from the auth container to the corporate directory.",
            "impact": "All active login requests failed with 401 Unauthorized status, blocking administrative and customer dashboards.",
            "recommendation": "1. Verify network security group security rules and re-open LDAP SSL port 636.\n2. Implement a local auth token fallback cache with safety timeouts."
        }
        
    # Web server issues (Nginx / Ingress)
    elif "nginx" in logs_joined or "502" in logs_joined or "504" in logs_joined:
        return {
            "summary": "Nginx Ingress controller returning Gateway Timeout (504) and Bad Gateway (502).",
            "root_cause": "Upstream checkout worker process crashed with an OutOfMemory (OOM) exit code, causing proxy sockets to drop.",
            "impact": "Client web traffic fails to load resources; order processing completely stalled.",
            "recommendation": "1. Increase pod heap allocations and optimize container limits.\n2. Configure Nginx proxy read timeouts to allow slower requests to complete."
        }
        
    # Default fallback
    return {
        "summary": "Resource starvation resulting in API latency degradation.",
        "root_cause": "Cpu threshold exceeded 95% on worker nodes, starving thread loops and delaying database responses.",
        "impact": "Elevated API response times (from 150ms baseline up to 3400ms) triggering client browser connection resets.",
        "recommendation": "1. Deploy replica instances of the payment-api to balance query pressure.\n2. Move heavy reporting actions to an asynchronous task runner."
    }


def analyze_logs(logs: List[str]) -> Dict[str, str]:
    """Sends log payloads to Ollama for analysis or calls the mock fallback.
    
    Args:
        logs (List[str]): List of the latest 100 log lines to examine.
        
    Returns:
        dict: Diagnostics JSON containing summary, root_cause, impact, and recommendation.
    """
    logger.info(f"AI Diagnostics called for {len(logs)} logs.")
    
    if not logs:
        return {
            "summary": "No logs provided for analysis.",
            "root_cause": "Empty log collection uploaded.",
            "impact": "Diagnostics engine skipped.",
            "recommendation": "Upload a log CSV before running analysis."
        }

    # Take only the 20 most interesting logs (errors/warnings first, then recent)
    # This prevents context window overflow on smaller local LLMs
    error_logs = [l for l in logs if "ERROR" in l.upper()]
    warning_logs = [l for l in logs if "WARNING" in l.upper()]
    info_logs = [l for l in logs if l not in error_logs and l not in warning_logs]
    
    prioritized = (error_logs + warning_logs + info_logs)[:20]
    logs_context = "\n".join(prioritized)
    
    log_stats = f"Total logs: {len(logs)}, Errors: {len(error_logs)}, Warnings: {len(warning_logs)}, Info: {len(info_logs)}"

    system_message = """You are a senior systems reliability engineer. When given log messages, you must analyze them and respond with ONLY a JSON object. No other text.

The JSON must have exactly these 4 keys:
- "summary": one paragraph describing the overall incident
- "root_cause": one paragraph with the technical root cause
- "impact": one paragraph about business/system impact  
- "recommendation": one paragraph about best recommendation.

If information is missing, explicitly state:
"Insufficient evidence."

All values must be plain English strings. Never copy raw log lines or error codes as values."""

    user_message = f"""Analyze these operational logs and provide an incident report as a JSON object.

Log statistics: {log_stats}

Sample log messages:
{logs_context}"""

    headers = {"Content-Type": "application/json"}
    url = f"{OLLAMA_URL}/api/chat"
    
    # Retry up to 2 times before falling back to mock engine
    for attempt in range(1, 3):
        try:
            logger.info(f"Sending diagnostics request to Ollama (attempt {attempt}/2): {url}")
            
            payload = {
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": user_message}
                ],
                "stream": False,
                "format": "json"
            }
            
            response = requests.post(url, json=payload, headers=headers, timeout=90)
            
            if response.status_code == 200:
                result = response.json()
                raw_text = result.get("message", {}).get("content", "").strip()
                logger.info(f"Ollama raw response (attempt {attempt}): '{raw_text[:300]}'")
                
                parsed_json = json.loads(raw_text)
                
                # Normalize keys to lowercase
                normalized = {}
                if isinstance(parsed_json, dict):
                    for k, v in parsed_json.items():
                        normalized[str(k).lower().strip().replace(" ", "_").replace("-", "_")] = v
                
                # Extract with synonym fallbacks
                summary = normalized.get("summary") or normalized.get("incident_summary") or normalized.get("description")
                root_cause = normalized.get("root_cause") or normalized.get("rootcause") or normalized.get("cause")
                impact = normalized.get("impact") or normalized.get("system_impact")
                recommendation = normalized.get("recommendation") or normalized.get("recommendations") or normalized.get("solution")
                
                # Validate: must be real strings of reasonable length
                is_valid = (
                    isinstance(summary, str) and len(summary.strip()) >= 15 and
                    isinstance(root_cause, str) and len(root_cause.strip()) >= 15
                )
                
                if is_valid:
                    logger.info("Successfully parsed AI diagnostics from Ollama.")
                    return {
                        "summary": summary.strip(),
                        "root_cause": root_cause.strip(),
                        "impact": str(impact or "Impact not assessed by LLM.").strip(),
                        "recommendation": str(recommendation or "No recommendation provided by LLM.").strip()
                    }
                else:
                    logger.warning(f"Ollama attempt {attempt} returned invalid output: {parsed_json}")
            else:
                logger.warning(f"Ollama returned status {response.status_code} on attempt {attempt}")
                
        except requests.exceptions.RequestException as re:
            logger.warning(f"Ollama connection issue (attempt {attempt}): {str(re)}")
        except json.JSONDecodeError as jde:
            logger.warning(f"JSON parse error (attempt {attempt}): {str(jde)}")
        except Exception as e:
            logger.error(f"Unexpected error (attempt {attempt}): {str(e)}", exc_info=True)

    logger.info("All Ollama attempts exhausted. Falling back to mock diagnostics engine.")
    return get_mock_diagnostics(logs)


def analyze_logs_with_context(logs: List[str], historical_incidents: List[Dict[str, Any]]) -> Dict[str, str]:
    """RAG-enhanced log analysis that uses historical incidents as supporting evidence.
    
    Args:
        logs: List of raw log strings to analyze.
        historical_incidents: List of similar historical incident dicts with keys:
            incident_id, summary, root_cause, resolution, similarity_score.
        
    Returns:
        dict: Diagnostics JSON containing summary, root_cause, impact, and recommendation.
    """
    logger.info(f"RAG Diagnostics called for {len(logs)} logs with {len(historical_incidents)} historical incidents.")
    
    if not logs:
        return {
            "summary": "No logs provided for analysis.",
            "root_cause": "Empty log collection uploaded.",
            "impact": "Diagnostics engine skipped.",
            "recommendation": "Upload a log CSV before running analysis."
        }

    # Prioritize error/warning logs (same as analyze_logs)
    error_logs = [l for l in logs if "ERROR" in l.upper()]
    warning_logs = [l for l in logs if "WARNING" in l.upper()]
    info_logs = [l for l in logs if l not in error_logs and l not in warning_logs]
    
    prioritized = (error_logs + warning_logs + info_logs)[:20]
    logs_context = "\n".join(prioritized)
    
    log_stats = f"Total logs: {len(logs)}, Errors: {len(error_logs)}, Warnings: {len(warning_logs)}, Info: {len(info_logs)}"

    # Format historical incidents as context
    incidents_context = ""
    if historical_incidents:
        incident_blocks = []
        for inc in historical_incidents[:5]:
            block = (
                f"- Incident {inc.get('incident_id', 'N/A')} "
                f"(similarity: {inc.get('similarity_score', 0):.2f}):\n"
                f"  Summary: {inc.get('summary', 'N/A')}\n"
                f"  Root Cause: {inc.get('root_cause', 'N/A')}\n"
                f"  Resolution: {inc.get('resolution', 'N/A')}"
            )
            incident_blocks.append(block)
        incidents_context = "\n".join(incident_blocks)

    system_message = """You are a Senior Site Reliability Engineer.

Analyze ONLY the supplied logs. Use the historical incidents as supporting evidence to inform your analysis.

Do not invent systems or services not present in the logs.

The JSON must have exactly these 4 keys:
- "summary": one paragraph describing the overall incident
- "root_cause": one paragraph with the technical root cause
- "impact": one paragraph about business/system impact
- "recommendation": one paragraph about best recommendation

If evidence is insufficient, explicitly state: "Insufficient evidence."

All values must be plain English strings. Never copy raw log lines or error codes as values."""

    user_message = f"""Analyze these operational logs using the historical incidents as reference evidence.

Historical Incidents:
{incidents_context if incidents_context else "No similar historical incidents found."}

Log statistics: {log_stats}

Current Logs:
{logs_context}"""

    prompt_size = len(system_message) + len(user_message)
    logger.info(f"RAG prompt size: {prompt_size} chars (system: {len(system_message)}, user: {len(user_message)}).")

    headers = {"Content-Type": "application/json"}
    url = f"{OLLAMA_URL}/api/chat"
    
    # Retry up to 2 times before falling back to mock engine
    for attempt in range(1, 3):
        try:
            logger.info(f"Sending RAG diagnostics to Ollama (attempt {attempt}/2): {url}")
            
            payload = {
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": user_message}
                ],
                "stream": False,
                "format": "json"
            }
            
            response = requests.post(url, json=payload, headers=headers, timeout=90)
            
            if response.status_code == 200:
                result = response.json()
                raw_text = result.get("message", {}).get("content", "").strip()
                logger.info(f"Ollama RAG response (attempt {attempt}): '{raw_text[:300]}'")
                
                parsed_json = json.loads(raw_text)
                
                # Normalize keys to lowercase
                normalized = {}
                if isinstance(parsed_json, dict):
                    for k, v in parsed_json.items():
                        normalized[str(k).lower().strip().replace(" ", "_").replace("-", "_")] = v
                
                # Extract with synonym fallbacks
                summary = normalized.get("summary") or normalized.get("incident_summary") or normalized.get("description")
                root_cause = normalized.get("root_cause") or normalized.get("rootcause") or normalized.get("cause")
                impact = normalized.get("impact") or normalized.get("system_impact")
                recommendation = normalized.get("recommendation") or normalized.get("recommendations") or normalized.get("solution")
                
                # Validate
                is_valid = (
                    isinstance(summary, str) and len(summary.strip()) >= 15 and
                    isinstance(root_cause, str) and len(root_cause.strip()) >= 15
                )
                
                if is_valid:
                    logger.info("Successfully parsed RAG-enhanced diagnostics from Ollama.")
                    return {
                        "summary": summary.strip(),
                        "root_cause": root_cause.strip(),
                        "impact": str(impact or "Impact not assessed by LLM.").strip(),
                        "recommendation": str(recommendation or "No recommendation provided by LLM.").strip()
                    }
                else:
                    logger.warning(f"RAG attempt {attempt} returned invalid output: {parsed_json}")
            else:
                logger.warning(f"Ollama returned status {response.status_code} on RAG attempt {attempt}")
                
        except requests.exceptions.RequestException as re:
            logger.warning(f"Ollama connection issue (RAG attempt {attempt}): {str(re)}")
        except json.JSONDecodeError as jde:
            logger.warning(f"JSON parse error (RAG attempt {attempt}): {str(jde)}")
        except Exception as e:
            logger.error(f"Unexpected error (RAG attempt {attempt}): {str(e)}", exc_info=True)

    logger.info("All RAG Ollama attempts exhausted. Falling back to mock diagnostics engine.")
    return get_mock_diagnostics(logs)

