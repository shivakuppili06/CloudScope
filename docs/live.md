# CloudScope Live

This local Docker lab lets you demonstrate monitoring and recovery without an AWS account. The worker compresses batches of synthetic events. Its CPU usage, memory, disk I/O, process starts and health check results are real measurements.

![CloudScope Live showing measurements from two containers](live.png)

## Start and stop

Use Docker Desktop in Linux container mode or a local Linux Docker Engine with cgroup v2 and a current Docker Compose v2 or later. The first build downloads public container images and Python packages. The lab uses local CPU, memory and disk. It provisions no cloud infrastructure.

- On Windows, run [start-live.cmd](../start-live.cmd) with Docker Desktop running. Use [stop-live.cmd](../stop-live.cmd) after the demo. Both scripts target the local Docker Desktop Linux context.
- On Linux or macOS, run the commands below from the project root with a local Docker context.
- Use [the console](http://127.0.0.1:8010), [Grafana](http://127.0.0.1:3100/d/cloudscope/cloudscope-live) and [Prometheus alerts](http://127.0.0.1:9095/alerts). All three ports are bound to loopback. Do not publish these unauthenticated lab endpoints to a network.

```bash
docker compose -f compose.live.yaml up -d --build --wait
docker compose -f compose.live.yaml ps
```

When the lab is already built, you can use `docker compose -f compose.live.yaml start` to reuse stopped containers without a new build. To stop the lab and retain history, run the following command.

```bash
docker compose -f compose.live.yaml stop
```

## Architecture and boundaries

```mermaid
flowchart LR
    Browser[Local browser] --> Console[Console on 8010]
    Console -->|Fixed drill request| Worker[Test worker]
    Prom[Prometheus on 9095] -->|Scrape every 2s| Console
    Prom -->|Scrape every 2s| Worker
    Console -->|Query metrics and alerts| Prom
    Grafana[Grafana on 3100] -->|Query history| Prom
    Docker[Docker restart policy] -->|Restart on nonzero exit| Worker
```

Only the console and the worker expose application metrics in this lab. They read their own [Linux control group counters](https://docs.kernel.org/admin-guide/cgroup-v2.html). Neither has access to the Docker socket. The control endpoint accepts only two predefined worker actions. The worker exposes no host port. The project does not manage any other containers.

The console and worker each have 0.5 CPU and 128 MiB of memory. The worker overwrites one compressed file every 30 seconds. During the CPU drill it processes more batches in memory. Each test is bounded. Docker applies its [restart policy](https://docs.docker.com/engine/containers/start-containers-automatically/) only to the worker, with up to three retries for successive failures.

## Two interview drills

### Detect sustained CPU pressure

Select **Test CPU → Start test**. The worker compresses extra batches for 30 seconds. Watch its CPU chart and the HighCPU alert. Allow the rolling average to fall after the test. If your machine is heavily loaded, the worker may not receive enough CPU to reach the threshold.

### Detect and recover from a crash

Select **Test recovery → Start test**. Only the worker process exits with code 42. Docker restarts it. The worker deliberately waits 12 seconds before accepting requests to make the failure visible. Prometheus marks the target down and the alert fires. Once a successful scrape reports a newer process start time, CloudScope confirms recovery. The observed delay includes startup and sampling time.

![Worker offline during a real recovery drill](recovery.png)

Docker handles process failure independently of Prometheus. The worker reports an unhealthy state if its batch loop stops, a write fails, or it goes more than ten seconds without completing a batch. A failed write is retried after ten seconds. A hung process can produce a failed scrape without exiting. In that case the lab reports the outage for investigation. The restart policy also leaves intentionally stopped containers alone.

## Reading the report

| Measurement | Meaning |
| --- | --- |
| Services up | Success of the latest Prometheus metrics scrape. An absent or stale sample is unknown. |
| CPU | Rate of CPU seconds over 12 seconds divided by the assigned CPU quota. A busy worker can reach 100% of half a core. |
| Memory | Current cgroup use, including cache, relative to the configured limit. |
| Disk usage | Used space on the Docker filesystem shared by the containers. This is separate from the Windows system drive. |
| Disk I/O | Combined bytes read and written by each cgroup per second over a 12-second window. |
| Uptime | Time since the current service process started. |
| Availability | Share of successful observed scrapes in the selected period. Time without observations is excluded. |

The console shows current readings and charts for five minutes, fifteen minutes, one hour or one day. The longer views sample at wider intervals. Use the five-minute view for short spikes. **Export CSV** includes the latest service measurements and the selected chart's time series in UTC. The source column distinguishes snapshot and history rows. Grafana provides longer time ranges. The worker restart count measures changes in process start time, including container recreations during rebuilds.

![Provisioned Grafana dashboard](grafana.png)

Prometheus writes local history to a named volume. Retention is set to seven days or 256 MB of stored blocks, whichever is reached first. Active data and logs require additional space. The lab has no email or paid notification service. Alert states are visible in both dashboards and Prometheus.

## Change alert thresholds

Edit [rules.yml](../live/rules.yml). The default [Prometheus alert rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) are listed below.

| Rule | Default condition |
| --- | --- |
| ServiceDown | Unreachable for 4 seconds |
| HighCPU | Over 80% CPU quota for 10 seconds |
| HighMemory | Over 85% of memory limit for 30 seconds |
| DiskPressure | Over 90% shared filesystem usage for 30 seconds |

Validate the rules first. If validation succeeds, restart only Prometheus to reload the configuration.

```bash
docker compose -f compose.live.yaml exec -T prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose -f compose.live.yaml restart prometheus
```

## Troubleshooting and tests

- **Empty graph** — Check [Prometheus targets](http://127.0.0.1:9095/targets). The history starts empty. Allow at least two scrapes for rates.
- **Worker down** — Inspect `docker compose -f compose.live.yaml logs --tail 40 worker`. After investigating a persistent failure, run `docker compose -f compose.live.yaml up -d worker`.
- **Port conflict** — Check the local ports 8010, 9095 and 3100. The separate AWS simulator can keep using 8000.
- **Verify locally** — Install the development dependencies and run `python -m pytest -q`. For the browser test, install Chrome and `playwright==1.56.0`, start the stack and run `python tests/live_browser.py`. Add `--drill` to perform the 30-second CPU test and the controlled worker restart. The test checks that each alert fires and clears.
- **Verify alert timing** — Run the command below in PowerShell or Bash from the project root. It tests the four rules with synthetic observations. If you customize the rules, update [the test fixtures](../live/rules.test.yml) to match.

```bash
docker run --rm --network none --entrypoint /bin/promtool -v "$PWD/live:/etc/prometheus:ro" prom/prometheus:v3.5.1 test rules /etc/prometheus/rules.test.yml
```
