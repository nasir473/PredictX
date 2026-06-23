"""
Timeline Service — Generates chronological incident event timelines using Ollama/Llama3
or graceful mock fallbacks.
"""

import os
import json
import time
import logging
from typing import List, Dict, Any, Union
import requests

logger = logging.getLogger("predictx")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = "llama3"


def get_mock_timeline(logs_text: str) -> Dict[str, Any]:
    """Generates a context-aware mock event timeline based on log contents.
    
    Acts as a graceful fallback when Ollama is offline or returns invalid JSON.
    """
    logger.info("Ollama offline/failed. Generating mock chronological timeline fallback...")
    
    logs_lower = logs_text.lower()
    
    # Postgres database timeline
    if "postgres" in logs_lower or "deadlock" in logs_lower or "connection limit" in logs_lower:
        return {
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
        
    # Redis cache timeline
    elif "redis" in logs_lower or "maxmemory" in logs_lower or "eviction" in logs_lower:
        return {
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
        
    # Auth service timeline
    elif "auth-service" in logs_lower or "jwt" in logs_lower or "ldap" in logs_lower:
        return {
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
        
    # Nginx / Ingress web proxy timeline
    elif "nginx" in logs_lower or "502" in logs_lower or "504" in logs_lower:
        return {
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

    # Default fallback timeline
    return {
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


def generate_timeline(logs: Union[str, List[str]]) -> Dict[str, Any]:
    """Analyzes a block of logs to generate a chronological event timeline.
    
    Args:
        logs: A single log string or a list of log strings.
        
    Returns:
        Dict containing the list of timeline event objects under "timeline"
        along with timing and token count telemetry.
    """
    logger.info("Timeline generation service called.")
    
    # Standardize logs to list of lines
    if isinstance(logs, str):
        lines = [line.strip() for line in logs.split("\n") if line.strip()]
    elif isinstance(logs, list):
        lines = logs
    else:
        lines = []
        
    if not lines:
        return {
            "timeline": [],
            "error": "No logs provided for analysis.",
            "latency_ms": 0.0
        }
        
    # Prioritize log lines (up to 25 lines: errors, warnings, then info)
    error_lines = [l for l in lines if "ERROR" in l.upper()]
    warning_lines = [l for l in lines if "WARNING" in l.upper()]
    info_lines = [l for l in lines if l not in error_lines and l not in warning_lines]
    
    prioritized_lines = (error_lines + warning_lines + info_lines)[:25]
    logs_context = "\n".join(prioritized_lines)
    
    system_message = """You are an expert AIOps Diagnostics Engine.
Your task is to analyze a sequence of operational logs and identify the likely chronological sequence of events (timeline) leading to the incident.

For each event in the timeline, identify:
1. "timestamp": The original timestamp from the log if available (e.g., "2026-06-23 09:30:15"), or a formatted relative/HH:MM:SS time if not.
2. "event": A short, clear title describing the event (e.g., "PostgreSQL Connection Limit Reached").
3. "severity": The severity level of this event. Must be exactly one of: "Critical", "High", "Medium", "Low".
4. "description": A concise technical summary of what happened.
5. "possible_impact": The downstream consequence or system impact of this event.

You MUST return a JSON response with exactly one key:
- "timeline": A list of chronological event objects matching the format above.

Do not include any text outside the JSON block.
"""

    user_message = f"""Analyze these logs and identify the likely sequence of events as a JSON object:

{logs_context}"""

    headers = {"Content-Type": "application/json"}
    url = f"{OLLAMA_URL}/api/chat"
    
    start_time = time.time()
    success = False
    parsed_json = {}
    prompt_tokens = 0
    completion_tokens = 0
    
    # Retry up to 2 times
    for attempt in range(1, 3):
        try:
            logger.info(f"Sending timeline request to Ollama (attempt {attempt}/2)")
            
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
                timeline = parsed_json.get("timeline")
                
                # Validate timeline structure
                if isinstance(timeline, list) and len(timeline) > 0:
                    # Validate keys on first item
                    first_item = timeline[0]
                    required_keys = ["timestamp", "event", "severity", "description", "possible_impact"]
                    if all(key in first_item for key in required_keys):
                        # Normalize severities
                        valid_severities = {"critical", "high", "medium", "low"}
                        for item in timeline:
                            sev = str(item.get("severity", "Medium")).strip().capitalize()
                            if sev.lower() not in valid_severities:
                                sev = "Medium"
                            item["severity"] = sev
                            
                        success = True
                        prompt_tokens = result.get("prompt_eval_count", 0)
                        completion_tokens = result.get("eval_count", 0)
                        logger.info(f"Timeline parsed successfully from Ollama on attempt {attempt}.")
                        break
                    else:
                        logger.warning(f"Timeline event missing required keys on attempt {attempt}: {first_item}")
                else:
                    logger.warning(f"Timeline output did not contain a list on attempt {attempt}: {parsed_json}")
            else:
                logger.warning(f"Ollama returned HTTP status {response.status_code} on attempt {attempt}")
                
        except requests.exceptions.RequestException as re:
            logger.warning(f"Ollama request exception on attempt {attempt}: {str(re)}")
        except json.JSONDecodeError as jde:
            logger.warning(f"JSON decode failed on attempt {attempt}: {str(jde)}")
        except Exception as e:
            logger.error(f"Unexpected error in timeline generation on attempt {attempt}: {str(e)}", exc_info=True)
            
    latency_ms = (time.time() - start_time) * 1000
    
    if success:
        return {
            "timeline": parsed_json.get("timeline"),
            "latency_ms": round(latency_ms, 2),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens
        }
    else:
        # Fall back to mock timeline
        mock_data = get_mock_timeline(logs_context)
        mock_data["latency_ms"] = round(latency_ms, 2)
        mock_data["prompt_tokens"] = 0
        mock_data["completion_tokens"] = 0
        return mock_data
