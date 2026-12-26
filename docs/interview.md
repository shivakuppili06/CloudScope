# Presenting CloudScope

## Show live recovery first

“I instrumented two Docker containers to report CPU, memory and disk metrics to Prometheus. Grafana displays their history. To demonstrate a failure, I can make the disposable worker exit and watch its health checks fail. Docker restarts it automatically. I verify the recovery using a new process start time and successful checks.”

Open [the local console](http://127.0.0.1:8010), run **Test recovery**, then open Grafana. Explain the difference between the Docker restart policy and the Prometheus alert. Point out that a failed health probe alone does not restart a running process. Compare the worker and console availability over the same time window.

**Résumé example**

Built a local monitoring lab with Docker Compose, FastAPI, Prometheus and Grafana. Configured four alert rules, verified automatic worker recovery through controlled failure tests and exported resource and availability reports.

## Introduce the AWS simulator

“An operations team needs to separate service failures from routine cost reviews. I built CloudScope to scan a sample fleet, rank issues and give the operator evidence for each decision. It checks server health first. A server can only be marked idle after a full week of low CPU and network use. The dashboard keeps the earlier scans so the team can verify what changed.”

## Explain the local design

?I used Docker to test real failures on my computer and simulated AWS inventory to cover a larger fleet. I validated the Terraform configuration locally and used AWS SDK stubs to test the collector. This kept the demo repeatable without provisioning cloud resources.?

## Show the engineering decisions

| Skill | Where to demonstrate it |
| --- | --- |
| IaaS and cloud operations | Open Resources and filter EC2 compute, EBS storage or Elastic IP networking. |
| Troubleshooting | Compare an impaired system check with a guest OS failure. Explain why a healthy guest cannot repair an underlying host. |
| Performance and scaling | Open a High finding. Check traffic, process-level CPU and recent deployments before suggesting scaling or a rollback. |
| Resilience | Show how an unsuccessful scan preserves the last complete inventory and missing metrics block idle recommendations. |
| Cost control | Filter cost findings and inspect the evidence. Explain why the estimate needs an owner and pricing review. |
| DevOps | Show the automated tests, Docker image, manual CI workflow and Terraform validation. |

## Walk through the two critical incidents

**payments-api-01 · Linux**

The sample reports a system status failure. Check the effect on users, load-balancer targets, healthy replicas and provider health first. Discuss the approved recovery or failover procedure with the service owner. After access returns, verify the guest and application.

```bash
uptime
df -h
free -h
journalctl -p err --since "1 hour ago" --no-pager
```

**orders-worker-02 · Windows**

The sample reports a failed instance check. If the host is accessible, review System events, available disk space, active processes and service state. If it is unreachable, use the team's approved console and recovery process.

```powershell
Get-WinEvent -FilterHashtable @{ LogName = "System"; Level = 2; StartTime = (Get-Date).AddHours(-1) } -MaxEvents 20
Get-Volume
Get-Process | Sort-Object CPU -Descending | Select-Object -First 5 Name, CPU
```

These are optional read-only diagnostic examples for authorized hosts. The demo creates no servers and runs no guest commands. The Windows CPU field is cumulative processor time. Check current utilization in Resource Monitor.

## Explain the trade-offs

- **Why seven days?** This covers a weekly cycle. Monthly jobs and standby systems need more context. Check memory, disk activity, business ownership and recovery requirements.
- **Why keep one finding per resource?** A failed status check takes priority over utilization. This keeps totals easy to interpret and can hide secondary issues until recovery.
- **What happens at larger scale?** The adapter paginates inventory and batches metric queries. The local app has one scanner and a bounded history. A larger system could queue work per account and region, use bounded concurrency and combine results after checking completeness.
- **Why no automatic cleanup?** A detached volume may be the only recovery copy. The owner should approve a change after verifying backups and rollback options.

## Future scope

1. Add an offline importer for sanitized inventory and monitoring exports.
2. Add owner assignment, exception expiry and an audit trail for review decisions.
3. Track repeated findings separately from new issues and verify actual savings against approved billing exports.
4. Add Azure and Google Cloud adapters that produce the same resource records.

## Résumé bullet

Built a Python and FastAPI infrastructure dashboard with EC2, EBS and Elastic IP checks, SQLite scan history, Docker packaging and Terraform configuration. Tested incident recovery and cost review across 128 simulated resources in three regions.
