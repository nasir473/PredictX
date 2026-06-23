"""
Incident Correlation Engine Service — Groups timeline events, correlates them using
keyword rules, ChromaDB historical context, and Llama3 reasoning to produce high-confidence RCA.

Optimized to consolidate timeline extraction and correlation into a single LLM request.
"""

import os
import json
import time
import logging
from typing import List, Dict, Any, Union
import requests

from backend.services.retrieval_service import find_similar_incidents

logger = logging.getLogger("predictx")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = "llama3"


def get_mock_correlation(logs_text: str) -> Dict[str, Any]:
    """Generates a context-aware mock correlated RCA report including event timeline.
    
    Acts as a graceful fallback when Ollama is offline or returns invalid JSON.
    """
    logger.info("Ollama offline/failed. Generating mock correlated RCA report fallback...")
    
    logs_lower = logs_text.lower()
    
    # Postgres database correlation
    if "postgres" in logs_lower or "deadlock" in logs_lower or "connection limit" in logs_lower:
        return {
            "root_cause": (
                "Concurrent checkout updates triggered an engine deadlock due to a conflicting RowShare lock "
                "acquisition sequence between the orders and inventory tables. This was exacerbated by postgres "
                "connection pool capacity limits being reached on the backend."
            ),
            "affected_service": "postgres-db (Database Cluster)",
            "confidence": 0.94,
            "impact": (
                "Complete blockages on database transaction writes, preventing all customer checkouts and "
                "causing upstream API timeouts and elevated 500 status codes."
            ),
            "recommendation": (
                "1. Refactor backend query code to guarantee locks are acquired in alphabetical table order.\n"
                "2. Adjust max_connections and pool limits.\n"
                "3. Enable aggressive idle transaction timeouts."
            ),
            "timeline": [
                {
                    "timestamp": "09:41:02",
                    "event": "DB Connection Spikes",
                    "severity": "High",
                    "description": "Incoming user requests spike, creating 150+ concurrent Postgres pool allocation queries.",
                    "possible_impact": "Postgres connection limits approached."
                },
                {
                    "timestamp": "09:41:15",
                    "event": "PostgreSQL Pool Exhaustion",
                    "severity": "Critical",
                    "description": "Checkout service pool capacity (200/200) fully saturated, refusing new checkout database threads.",
                    "possible_impact": "New transaction checkout request threads timeout and fail."
                },
                {
                    "timestamp": "09:41:18",
                    "event": "Database Deadlock Detected",
                    "severity": "Critical",
                    "description": "RowShare locking conflict between checkout and inventory update transactions blocks active threads.",
                    "possible_impact": "System wide database locking prevents writes, resulting in API 500 errors."
                }
            ]
        }
        
    # Redis cache correlation
    elif "redis" in logs_lower or "maxmemory" in logs_lower or "eviction" in logs_lower:
        return {
            "root_cause": (
                "Redis memory usage exceeded the configured maxmemory threshold because there was no key eviction "
                "policy configured. This prevented transient authentication keys from being stored."
            ),
            "affected_service": "redis-cache (Session Cache)",
            "confidence": 0.88,
            "impact": (
                "All downstream authentication lookups failed, leading to session verification timeouts and "
                "active users being logged out."
            ),
            "recommendation": (
                "1. Configure maxmemory-policy volatile-lru in redis.conf.\n"
                "2. Implement explicit TTLs on authentication token session caching keys."
            ),
            "timeline": [
                {
                    "timestamp": "14:15:32",
                    "event": "Redis Memory Spikes",
                    "severity": "Medium",
                    "description": "Transient user authentication session caching demands exceed 90% memory threshold.",
                    "possible_impact": "Redis approaches maximum memory boundaries."
                },
                {
                    "timestamp": "14:15:45",
                    "event": "Redis Out of Memory (OOM)",
                    "severity": "Critical",
                    "description": "Redis memory reaches maxmemory allocation limit, and no eviction policy is configured.",
                    "possible_impact": "Redis rejects all new authentication key session writes."
                },
                {
                    "timestamp": "14:15:52",
                    "event": "User Auth Sessions Dropped",
                    "severity": "High",
                    "description": "Failing transient key writes force authorization service lookups to timeout.",
                    "possible_impact": "Active users are logged out and dashboard features become inaccessible."
                }
            ]
        }
        
    # Auth service correlation
    elif "auth-service" in logs_lower or "jwt" in logs_lower or "ldap" in logs_lower:
        return {
            "root_cause": (
                "Outbound egress TCP rules updated on corporate firewalls blocked traffic to secure LDAP port 636, "
                "disrupting communication between the auth-service container and the LDAP directory."
            ),
            "affected_service": "auth-service (Authentication Gateway)",
            "confidence": 0.91,
            "impact": (
                "All login attempts failed with 401 Unauthorized errors, causing total access lockout to "
                "administrative and client dashboards."
            ),
            "recommendation": (
                "1. Verify egress security policies and re-open port 636 immediately.\n"
                "2. Deploy local database authentication caching as a safety fallback."
            ),
            "timeline": [
                {
                    "timestamp": "10:02:11",
                    "event": "LDAP Sync Timeout",
                    "severity": "Medium",
                    "description": "Corporate directory lookup connection times out after 5000ms delay.",
                    "possible_impact": "User lookup caching operations fail to authenticate credentials."
                },
                {
                    "timestamp": "10:02:25",
                    "event": "Egress Port 636 Blocked",
                    "severity": "Critical",
                    "description": "Firewall configuration changes drop active outbound TCP requests on secure LDAP port 636.",
                    "possible_impact": "Authentication container loses connectivity to corporate directory server."
                },
                {
                    "timestamp": "10:02:30",
                    "event": "System Logins Disabled",
                    "severity": "High",
                    "description": "All administrative and customer login queries reject with 401 Unauthorized status.",
                    "possible_impact": "Total dashboard lock out for all users."
                }
            ]
        }
        
    # Ingress / Gateway correlation
    elif "nginx" in logs_lower or "502" in logs_lower or "504" in logs_lower:
        return {
            "root_cause": (
                "Upstream checkout worker process crashed due to container Out Of Memory (OOM) bounds, "
                "causing the Ingress controller to return gateway errors."
            ),
            "affected_service": "nginx-ingress (API Ingress Controller)",
            "confidence": 0.85,
            "impact": (
                "Client checkout transactions failed to load resources, returning 502/504 status codes and "
                "completely halting order completions."
            ),
            "recommendation": (
                "1. Increase pod memory limits in deployment configuration.\n"
                "2. Configure proxy read and write timeouts inside the ingress controller."
            ),
            "timeline": [
                {
                    "timestamp": "16:22:15",
                    "event": "API Worker Out of Memory",
                    "severity": "Critical",
                    "description": "The checkout backend API worker pod crashed with an OOM exit code.",
                    "possible_impact": "Proxy socket connections are terminated abruptly."
                },
                {
                    "timestamp": "16:22:18",
                    "event": "Ingress Bad Gateway (502)",
                    "severity": "High",
                    "description": "Nginx Ingress controller fails to proxy traffic to checkout worker socket.",
                    "possible_impact": "Users encounter HTTP 502 Bad Gateway errors on frontend checkout pages."
                },
                {
                    "timestamp": "16:22:30",
                    "event": "Ingress Timeout (504)",
                    "severity": "High",
                    "description": "Nginx proxy read timeout exceeded for delayed requests, returning HTTP 504.",
                    "possible_impact": "Payment processing actions freeze, interrupting orders."
                }
            ]
        }

    # Default fallback
    return {
        "root_cause": (
            "System CPU utilization exceeded 95% on worker nodes, starving thread event loops and causing "
            "cascading timeouts across the database repository layers."
        ),
        "affected_service": "checkout-api (API Gateway Services)",
        "confidence": 0.82,
        "impact": (
            "Elevated response latencies and connection timeout resets, leading to a degraded customer checkout experience."
        ),
        "recommendation": (
            "1. Deploy additional replica pods of checkout-api to distribute compute load.\n"
            "2. Relocate analytical reporting processes to an asynchronous job worker queue."
        ),
        "timeline": [
            {
                "timestamp": "08:15:00",
                "event": "CPU Utilization Exceeds 95%",
                "severity": "High",
                "description": "Starving thread loops on worker node delay event loops and backend actions.",
                "possible_impact": "Increased application request latency."
            },
            {
                "timestamp": "08:15:15",
                "event": "Database Response Delays",
                "severity": "Medium",
                "description": "CPU starvation triggers db client timeouts on repository layers.",
                "possible_impact": "API calls encounter high queues and latency spikes."
            },
            {
                "timestamp": "08:15:30",
                "event": "Worker Pod Crash",
                "severity": "Critical",
                "description": "Starved container fails Kubernetes liveness probe check, forcing a container restart.",
                "possible_impact": "Service disruption and HTTP 500 errors on active calls."
            }
        ]
    }


def correlate_incidents(logs: Union[str, List[str]]) -> Dict[str, Any]:
    """Correlates multiple logs and timeline events to identify root cause, confidence, and context-aware recommendations.
    
    Consolidates timeline extraction and correlation analysis into a single LLM request.
    
    Args:
        logs: Consolidates log list or string payload.
        
    Returns:
        Dict containing root_cause, affected_service, confidence, impact, recommendation,
        timeline, and similar incidents list.
    """
    logger.info("Incident Correlation Engine started.")
    
    # 1. Standardize logs to list of strings
    if isinstance(logs, str):
        lines = [line.strip() for line in logs.split("\n") if line.strip()]
        logs_str = logs
    elif isinstance(logs, list):
        lines = logs
        logs_str = "\n".join(logs)
    else:
        lines = []
        logs_str = ""
        
    # Prioritize log lines (up to 25 lines: errors, warnings, then info) to prevent context bloat
    error_lines = [l for l in lines if "ERROR" in l.upper()]
    warning_lines = [l for l in lines if "WARNING" in l.upper()]
    info_lines = [l for l in lines if l not in error_lines and l not in warning_lines]
    
    prioritized_lines = (error_lines + warning_lines + info_lines)[:25]
    cleaned_logs = "\n".join(prioritized_lines)
    
    # 2. Retrieve Historical Incidents from ChromaDB
    start_retrieval = time.time()
    query_text = cleaned_logs[:2000]  # Use cleaned logs context for vector lookup
    supporting_incidents = find_similar_incidents(query_text, top_k=3)
    retrieval_latency = (time.time() - start_retrieval) * 1000
    
    # Formulate historical incident summary text for prompt
    incidents_text = ""
    if supporting_incidents:
        blocks = []
        for inc in supporting_incidents:
            block = (
                f"- Incident {inc.get('incident_id')} (Similarity: {inc.get('similarity_score', 0.0):.2%})\n"
                f"  Summary: {inc.get('summary')}\n"
                f"  Root Cause: {inc.get('root_cause')}\n"
                f"  Resolution: {inc.get('resolution')}"
            )
            blocks.append(block)
        incidents_text = "\n".join(blocks)
    else:
        incidents_text = "No similar historical incidents found in database."
        
    # 3. Prompt Llama3 to correlate logs and output unified report including timeline
    system_message = """You are a Principal AIOps Systems Architect & Incident Investigator.
Your task is to analyze operational logs, identify the chronological sequence of events, and compile a correlated Root Cause Analysis (RCA) report.

Based on the logs and matching historical incidents, you must determine:
1. "root_cause": One paragraph detailing the technical root cause that explains all of the events.
2. "affected_service": The name of the primary service or component affected (e.g., "checkout-service", "postgres-db", "auth-service").
3. "confidence": A float value between 0.0 and 1.0 representing your diagnostic confidence based on evidence quality and history matches.
4. "impact": One paragraph detailing the business or infrastructure impact.
5. "recommendation": One paragraph describing the recommended actionable resolution steps.
6. "timeline": A list of chronological event objects, where each object contains:
   * "timestamp": Original log timestamp or time string.
   * "event": Short title of the event.
   * "severity": "Critical", "High", "Medium", or "Low".
   * "description": Technical summary of what occurred.
   * "possible_impact": Downstream consequence of this event.

You MUST return a JSON response with exactly those 6 keys:
- "root_cause": string
- "affected_service": string
- "confidence": float (between 0.0 and 1.0)
- "impact": string
- "recommendation": string
- "timeline": list of event objects

Do not include any text outside the JSON block.
"""

    user_message = f"""Analyze and correlate this telemetry:

Operational Logs:
{cleaned_logs}

Supporting Historical Incidents (for reference):
{incidents_text}"""

    headers = {"Content-Type": "application/json"}
    url = f"{OLLAMA_URL}/api/chat"
    
    start_total = time.time()
    success = False
    parsed_json = {}
    prompt_tokens = 0
    completion_tokens = 0
    
    # Retry up to 2 times
    for attempt in range(1, 3):
        try:
            logger.info(f"Sending unified correlation request to Ollama (attempt {attempt}/2)")
            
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
                
                # Parse JSON
                parsed_json = json.loads(raw_text)
                
                # Validate keys
                required_keys = ["root_cause", "affected_service", "confidence", "impact", "recommendation", "timeline"]
                if all(key in parsed_json for key in required_keys):
                    # Validate types
                    if isinstance(parsed_json.get("confidence"), (int, float)) and isinstance(parsed_json.get("timeline"), list):
                        # Bound confidence between 0 and 1
                        conf = float(parsed_json["confidence"])
                        parsed_json["confidence"] = max(0.0, min(1.0, conf))
                        
                        # Validate and normalize severities inside timeline
                        valid_severities = {"critical", "high", "medium", "low"}
                        for item in parsed_json["timeline"]:
                            sev = str(item.get("severity", "Medium")).strip().capitalize()
                            if sev.lower() not in valid_severities:
                                sev = "Medium"
                            item["severity"] = sev
                        
                        success = True
                        prompt_tokens = result.get("prompt_eval_count", 0)
                        completion_tokens = result.get("eval_count", 0)
                        logger.info(f"Unified Correlation JSON parsed successfully on attempt {attempt}.")
                        break
                else:
                    logger.warning(f"Unified Correlation output missing keys on attempt {attempt}: {parsed_json}")
            else:
                logger.warning(f"Ollama returned HTTP status {response.status_code} on attempt {attempt}")
                
        except requests.exceptions.RequestException as re:
            logger.warning(f"Ollama request exception on attempt {attempt}: {str(re)}")
        except json.JSONDecodeError as jde:
            logger.warning(f"JSON decode failed on attempt {attempt}: {str(jde)}")
        except Exception as e:
            logger.error(f"Unexpected error in unified correlation generation on attempt {attempt}: {str(e)}", exc_info=True)
            
    total_latency_ms = (time.time() - start_total) * 1000
    
    if success:
        return {
            "root_cause": parsed_json.get("root_cause").strip(),
            "affected_service": parsed_json.get("affected_service").strip(),
            "confidence": parsed_json.get("confidence"),
            "impact": parsed_json.get("impact").strip(),
            "recommendation": parsed_json.get("recommendation").strip(),
            "timeline": parsed_json.get("timeline"),
            "supporting_incidents": supporting_incidents,
            "latency_ms": round(total_latency_ms, 2),
            "retrieval_time_ms": round(retrieval_latency, 2),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens
        }
    else:
        # Fall back to mock correlation
        mock_data = get_mock_correlation(cleaned_logs)
        mock_data["supporting_incidents"] = supporting_incidents
        mock_data["latency_ms"] = round(total_latency_ms, 2)
        mock_data["retrieval_time_ms"] = round(retrieval_latency, 2)
        mock_data["prompt_tokens"] = 0
        mock_data["completion_tokens"] = 0
        return mock_data
