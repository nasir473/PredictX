import os
import csv
import random
from datetime import datetime, timedelta

def generate_logs(filepath: str, num_rows: int = 200) -> None:
    """Generates a realistic sample_logs.csv file including new requested error groups."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    hosts = [
        "prod-web-01", "prod-web-02", "prod-api-01", "prod-api-02",
        "prod-db-master", "prod-db-replica", "prod-cache-01", "prod-auth-01",
        "prod-db-oracle", "prod-web-apache", "prod-app-jvm", "prod-queue-gw",
        "prod-monitor", "prod-storage-01"
    ]
    
    services = {
        "prod-web-01": "nginx",
        "prod-web-02": "nginx",
        "prod-api-01": "payment-api",
        "prod-api-02": "payment-api",
        "prod-db-master": "postgresql",
        "prod-db-replica": "postgresql",
        "prod-cache-01": "redis",
        "prod-auth-01": "auth-service",
        "prod-db-oracle": "oracle-db",
        "prod-web-apache": "apache",
        "prod-app-jvm": "java-app",
        "prod-queue-gw": "message-gateway",
        "prod-monitor": "nagios",
        "prod-storage-01": "system-agent"
    }

    log_templates = {
        "nginx": {
            "INFO": [
                "GET /api/v1/health HTTP/1.1 200 OK client={ip} rt={rt}s",
                "GET /index.html HTTP/1.1 200 OK client={ip} rt={rt}s",
                "POST /api/v1/login HTTP/1.1 200 OK client={ip} rt={rt}s",
                "GET /assets/main.css HTTP/1.1 304 Not Modified client={ip}"
            ],
            "WARNING": [
                "GET /api/v1/users/profile HTTP/1.1 499 Client Closed Request client={ip}",
                "POST /api/v1/payment HTTP/1.1 408 Request Timeout client={ip}",
                "upstream connection timed out (110: Connection timed out) while connecting to upstream"
            ],
            "ERROR": [
                "GET /admin/dashboard HTTP/1.1 502 Bad Gateway client={ip}",
                "POST /api/v1/checkout HTTP/1.1 500 Internal Server Error client={ip}",
                "directory index of '/var/www/html/' is forbidden"
            ]
        },
        "payment-api": {
            "INFO": [
                "Processing payment request for transaction tx_{tx_id}",
                "Payment checkout success for transaction tx_{tx_id} amount={amount} USD",
                "Webhook notification sent to merchant mch_{merchant_id} status=success"
            ],
            "WARNING": [
                "Payment gateway latency threshold exceeded: {latency}ms (limit=1000ms)",
                "Declined transaction tx_{tx_id} due to insufficient funds",
                "Rate limit warning for client token api_{api_token} (usage: 92%)"
            ],
            "ERROR": [
                "Failed to connect to external Stripe gateway API. Connection refused.",
                "Database deadlock during payment settlement for transaction tx_{tx_id}",
                "CRITICAL: Application Thread Deadlock detected between Thread-422 and Thread-105 in PaymentProcessor.",
                "Database connection pool exhausted on service payment-api. Pool capacity reached."
            ]
        },
        "postgresql": {
            "INFO": [
                "database system is ready to accept connections",
                "checkpoint starting: time limit reached",
                "checkpoint complete: wrote 412 buffers (0.1%); 0 transaction log file(s) added"
            ],
            "WARNING": [
                "non-superuser connection limit exceeded. Rejecting connection.",
                "database 'predictx_db' has a high number of dead tuples: {tuples} dead tuples",
                "autovacuum: page count 14212 exceeds vacuum cost limit"
            ],
            "ERROR": [
                "FATAL: connection limit exceeded for non-superusers",
                "ERROR: deadlock detected. Process {pid} waiting for ShareLock on transaction",
                "FATAL: remaining connection slots are reserved for non-replication superuser connections"
            ]
        },
        "redis": {
            "INFO": [
                "Server started, Redis version 7.2.1",
                "DB loaded from disk: 0.142 seconds",
                "Asynchronous saving started by pid {pid}"
            ],
            "WARNING": [
                "Memory usage is high: {mem_pct}% of maxmemory utilized",
                "Client connection closed abruptly: ip={ip}",
                "Slow query detected: command=KEYS * duration={duration}ms"
            ],
            "ERROR": [
                "OOM command not allowed when used memory > 'maxmemory'.",
                "Failed to write RDB snapshot: Disk quota exceeded",
                "Failed replicating to master: Connection timed out"
            ]
        },
        "auth-service": {
            "INFO": [
                "User auth success for login={username}",
                "Token refreshed successfully for user id={user_id}",
                "MFA challenge initiated for login={username}"
            ],
            "WARNING": [
                "Expired JWT token presented by ip={ip}",
                "Invalid login attempt for username={username}",
                "Slow LDAP verification latency: {latency}ms"
            ],
            "ERROR": [
                "Auth server failed to communicate with LDAP directory. Service Unavailable.",
                "Cryptographic error during token signing. Key expired.",
                "Database connection exception in AuthRepository.py:54"
            ]
        },
        "oracle-db": {
            "INFO": [
                "Oracle Database 19c Enterprise Edition Release 19.0.0.0.0 - Production",
                "Completed: ALTER DATABASE OPEN",
                "PMON started with pid={pid}"
            ],
            "WARNING": [
                "WARNING: ORA-01653: unable to extend table SYS_LOGS by 128 in tablespace USERS",
                "Database warning: Tablespace USERS is full (99.9% capacity reached)"
            ],
            "ERROR": [
                "ERROR: ORA-12541: TNS:no listener (connection refused by target host on port 1521)",
                "ERROR: ORA-12170: TNS:Connect timeout occurred while reaching host {ip} on database Oracle DB",
                "Failed to connect to Oracle database. ORA-12541: TNS:no listener"
            ]
        },
        "apache": {
            "INFO": [
                "Apache/2.4.41 (Ubuntu) configured -- resuming normal operations",
                "Server built: 2020-08-12T14:15:30",
                "Graceful restart requested, doing restart"
            ],
            "WARNING": [
                "AH00558: apache2: Could not reliably determine the server's fully qualified domain name",
                "AH00112: Warning: DocumentRoot [/var/www/missing] does not exist"
            ],
            "ERROR": [
                "CRITICAL: Apache Web Server service httpd is inactive (dead)",
                "Failed to connect to Apache port 80: Connection refused",
                "AH00057: Apache service down. httpd child process exited with status 255"
            ]
        },
        "java-app": {
            "INFO": [
                "JVM started successfully with arguments -Xms2g -Xmx8g",
                "Starting Spring Boot Application on Java 17",
                "Garbage Collector running: G1 Young Generation"
            ],
            "WARNING": [
                "JVM Garbage Collection threshold exceeded (90% heap used). Garbage collection took too long.",
                "Memory consumption warning: JVM survivor space approaching limits"
            ],
            "ERROR": [
                "java.lang.OutOfMemoryError: Java heap space",
                "JVM heap exhaustion. Heap utilized 99.8% of allocated RAM. Service unresponsive.",
                "FATAL: java.lang.OutOfMemoryError: GC overhead limit exceeded in JavaApp"
            ]
        },
        "message-gateway": {
            "INFO": [
                "Message broker client connected to RabbitMQ host={ip}",
                "Successfully routed event message to queue payment_routing",
                "Connection channel created channel_id={pid}"
            ],
            "WARNING": [
                "Queue partition buffer threshold reached: 85% full",
                "Message confirmation delayed by external consumer gateway"
            ],
            "ERROR": [
                "ERROR: Message Gateway service broker client disconnected: host={ip}",
                "Failed to publish transaction payload: Message Gateway unavailable",
                "AMQP connection failed: Broker unresponsive on port 5672"
            ]
        },
        "nagios": {
            "INFO": [
                "Nagios Core 4.4.6 starting...",
                "Finished daemonizing monitoring loop pid={pid}",
                "Event broker module registered successfully"
            ],
            "WARNING": [
                "WARNING: Nagios passive check results for host prod-web-01 are stale. Delay of {duration}s.",
                "Nagios alert: Passive check timeout. Stale check results received from service status metrics."
            ],
            "ERROR": [
                "CRITICAL: Nagios master check scheduler loop failed to read socket",
                "Nagios passive checks stale. Processing queue directory /var/spool/nagios failed."
            ]
        },
        "system-agent": {
            "INFO": [
                "System agent reporting health status metrics",
                "System runtime check success: load avg 0.42",
                "Agent configuration reloaded"
            ],
            "WARNING": [
                "Filesystem /var/log capacity warning: reached 92% full threshold"
            ],
            "ERROR": [
                "CRITICAL: Filesystem /var/log is 100% full. Writing blocked.",
                "No space left on device: write error during log dump on storage partition",
                "Filesystem 100% full on root partition /"
            ]
        }
    }

    base_time = datetime.utcnow() - timedelta(days=2)
    
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "host", "service", "severity", "message"])
        
        for i in range(num_rows):
            # Increment timestamp by a variable duration
            log_time = base_time + timedelta(minutes=random.randint(5, 30), seconds=random.randint(0, 59))
            base_time = log_time # sequential ordering
            
            host = random.choice(hosts)
            service = services[host]
            
            # Weighted choice of severity
            severity = random.choices(
                ["INFO", "WARNING", "ERROR"],
                weights=[0.60, 0.25, 0.15],
                k=1
            )[0]
            
            # Format message template
            ip = f"192.168.1.{random.randint(10, 250)}"
            rt = f"{random.uniform(0.01, 2.5):.3f}"
            tx_id = random.randint(100000, 999999)
            amount = f"{random.uniform(5.0, 500.0):.2f}"
            merchant_id = random.randint(100, 999)
            latency = random.randint(1005, 3500)
            api_token = f"tok_{random.randint(1000, 9999)}"
            tuples = random.randint(10000, 50000)
            pid = random.randint(1000, 9999)
            mem_pct = random.randint(85, 99)
            duration = random.randint(120, 1500)
            username = f"user_{random.randint(100, 999)}"
            user_id = random.randint(1000, 9999)
            
            template = random.choice(log_templates[service][severity])
            message = template.format(
                ip=ip, rt=rt, tx_id=tx_id, amount=amount, merchant_id=merchant_id,
                latency=latency, api_token=api_token, tuples=tuples, pid=pid,
                mem_pct=mem_pct, duration=duration, username=username, user_id=user_id
            )
            
            writer.writerow([
                log_time.isoformat() + "Z",
                host,
                service,
                severity,
                message
            ])
            
    print(f"Generated {num_rows} logs in {filepath}")


def generate_incidents(filepath: str) -> None:
    """Generates a realistic sample_incidents.csv file with 80+ incidents including new specific error cases."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    incidents_data = [
        # PostgreSQL / SQL database Incidents
        ("PostgreSQL connection pool exhaustion", 
         "Database connection limit reached under unexpected traffic spike.",
         "High number of active idle transactions blocked by slow client requests.",
         "Adjusted max_connections setting in postgresql.conf and implemented aggressive idle transaction timeouts."),
        
        ("PostgreSQL deadlock during checkout settlement",
         "deadlock detected for transactions updating the orders and inventory tables simultaneously.",
         "Concurrent operations acquired locks in conflicting orders: Transaction A locked orders then inventory, while Transaction B locked inventory then orders.",
         "Refactored backend code to guarantee database operations acquire locks in alphabetical table order."),
         
        ("Database connection pool exhausted",
         "Connection pool on application payment-api has reached its maximum threshold.",
         "Unclosed connection pool leaks in backend repository blocks holding active connections.",
         "Enforced Python database context managers to auto-close connections, and expanded pool size from 20 to 80."),
         
        ("Application thread deadlock",
         "Checkout processor threads locked in deadlock state, stalling checkouts.",
         "Unsynchronized lock blocks in PaymentProcessor.java waiting on conflicting resources.",
         "Refactored thread lock segments to acquire synchronization locks in a consistent alphabetical order."),

        # Oracle Database Incidents
        ("ORA-12541 TNS:no listener",
         "Connection requests to Oracle database failed with listener down error.",
         "The Oracle TNS listener service on port 1521 stopped running due to a node restart.",
         "Restarted the database listener using 'lsnrctl start' on host prod-db-oracle."),
         
        ("ORA-12170 TNS timeout",
         "Database queries return connection timeout ORA-12170.",
         "A network routing or firewall update blocked TCP traffic on database port 1521.",
         "Reverted NSG security rules to re-allow inbound traffic on oracle port 1521."),
         
        ("Tablespace full",
         "Unable to write logs or extend table SYS_LOGS in Oracle database.",
         "The USERS tablespace reached 99.9% capacity as autoextend was disabled on data files.",
         "Resized database files and enabled autoextend on the USERS tablespace."),

        # System Storage & Infrastructure Incidents
        ("Filesystem 100% full",
         "Log agent failed to write log files due to lack of disk space.",
         "Crash core dumps and unrotated server logs filled up root filesystem partition.",
         "Pruned old core dumps, enabled logrotate on all partitions, and expanded root allocation size."),
         
        ("Apache service down",
         "Frontend clients report connection refused http errors.",
         "Virtualhost configuration syntax error caused the Apache HTTPD daemon to fail during grace reload.",
         "Validated syntax with apachectl configtest, corrected virtualhost settings, and restarted apache service."),
         
        ("JVM heap exhaustion",
         "Application server degraded and became unresponsive.",
         "Garbage collector overhead limit reached because Java heap space was exhausted.",
         "Adjusted Java GC settings to G1GC and increased heap limits (-Xmx8g) in startup script."),
         
        ("Message Gateway unavailable",
         "Transaction message broker clients disconnected from RabbitMQ.",
         "Unexpected host node shutdown caused broker queue storage to become corrupted.",
         "Cleared corrupt queues, synced rabbitmq replica clusters, and restarted gateway queue agent."),
         
        ("Nagios passive checks stale",
         "Monitoring alerts show passive monitoring check results are stale.",
         "Worker cron daemon running checks was suspended under system scheduler starvation.",
         "Resumed scheduler monitor process and flushed check backlog in queue directory.")
    ]
    
    # Custom type generation list
    incident_types = [
        ("Database Connection Pool Exhaustion on service {srv}", 
         "The database connection pool for service '{srv}' was exhausted under a load of {load} requests/sec.",
         "Connection leaks in database repository layer where cursors/connections were not closed in try-finally blocks.",
         "Implemented Python database context managers to auto-close connections, and expanded pool size from {p_small} to {p_large}."),
        
        ("API Latency Degradation in {srv}",
         "Average response times for service '{srv}' degraded from 150ms to {lat}ms.",
         "A downstream external API dependency was experiencing high latency, slowing down the worker threads.",
         "Implemented a circuit breaker pattern with a fallback mechanism and added an asynchronous queue task handler."),
        
        ("OutOfMemory (OOM) crash in {srv} container",
         "The container running '{srv}' crashed with exit code 137 (OOM killed).",
         "Memory leak in routing handler processing large file uploads. Uploaded files were buffered fully in RAM.",
         "Modified file upload handler to stream chunks directly to disk/s3 instead of loading full object in memory."),
          
        ("Unauthorized API access attempt spike on {srv}",
         "High volume of HTTP 401/403 status codes logged for service '{srv}'.",
         "Credential stuffing attack targeting login endpoint from a distributed botnet.",
         "Enabled Cloudflare rate-limiting rules and blocked the offending IP ranges at the security group level."),
          
        ("Kafka Consumer Lag increase in {srv} pipeline",
         "Message backlog in topic '{srv}-events' exceeded {lag_cnt} messages.",
         "Consumer threads locked while performing sync HTTP requests to external CRM during message consumption.",
         "Reconfigured consumer threads to perform asynchronous batch inserts and added 3 additional consumer pods."),
 
        ("High CPU utilization threshold exceeded for {srv}",
         "CPU usage spiked above 95% on host running '{srv}'.",
         "Unoptimized loop executing heavy calculation in primary event loop thread.",
         "Refactored calculations into worker threadpool executors and offloaded logs collection batches."),
 
        ("SSL certificate expiration warning for {srv}",
         "SSL handshake failures warning for service '{srv}'.",
         "Let's Encrypt automated certificate renewal cron job failed due to DNS validation error.",
         "Triggered manual certbot DNS challenge renewal and updated automated cert renewal script logs checking."),
 
        ("DNS lookup failure in {srv} cluster network",
         "Service '{srv}' unable to resolve local hostname of database node.",
         "CoreDNS server pod in local kubernetes namespace was degraded and dropped UDP packets.",
         "Restarted CoreDNS pods and added DNS caching local daemon to cluster nodes."),
 
        ("Disk I/O latency spike on {srv} storage node",
         "Host volume read/write latency exceeded 500ms on volume linked to '{srv}'.",
         "Noisy neighbor VM on same virtualization host saturating shared disk bus.",
         "Migrated container volume mount to an isolated SSD partition with provisioned IOPS.")
    ]
    
    srv_list = [
        "payment-api", "auth-service", "user-profile-service", "billing-worker", 
        "search-indexer", "notification-hub", "reporting-service", "inventory-service",
        "cart-api", "checkout-service", "recommendation-engine", "shipping-api",
        "audit-logger", "analytics-pipeline", "gateway-proxy"
    ]
    
    final_incidents = []
    
    # 1. Add our high-quality base templates
    for idx, (title, cause, root, res) in enumerate(incidents_data):
        final_incidents.append({
            "incident_id": f"INC-{idx+1:03d}",
            "summary": title,
            "root_cause": root,
            "resolution": res
        })
        
    # 2. Programmatically generate the rest to reach 80 incidents
    current_count = len(final_incidents)
    attempts = 0
    max_attempts = 1000
    while len(final_incidents) < 80 and attempts < max_attempts:
        attempts += 1
        template = random.choice(incident_types)
        srv = random.choice(srv_list)
        
        load = random.randint(500, 3000)
        p_small = random.choice([10, 20, 50])
        p_large = p_small * 4
        lat = random.randint(1500, 7500)
        lag_cnt = random.randint(25000, 150000)
        
        summary = template[0].format(srv=srv)
        desc = template[1].format(srv=srv, load=load, lat=lat, lag_cnt=lag_cnt)
        root = template[2].format(srv=srv)
        res = template[3].format(p_small=p_small, p_large=p_large)
        
        # Check if already added
        if not any(x["summary"] == summary for x in final_incidents):
            current_count += 1
            final_incidents.append({
                "incident_id": f"INC-{current_count:03d}",
                "summary": summary,
                "root_cause": root,
                "resolution": res
            })
            
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["incident_id", "summary", "root_cause", "resolution"])
        
        for inc in final_incidents:
            writer.writerow([
                inc["incident_id"],
                inc["summary"],
                inc["root_cause"],
                inc["resolution"]
            ])
            
    print(f"Generated {len(final_incidents)} incidents in {filepath}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    logs_path = os.path.join(base_dir, "data", "sample_logs.csv")
    incidents_path = os.path.join(base_dir, "data", "sample_incidents.csv")
    
    generate_logs(logs_path, 200)
    generate_incidents(incidents_path)
