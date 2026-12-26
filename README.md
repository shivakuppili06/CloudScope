# CloudScope

CloudScope is a local cloud operations project. Use **CloudScope Live** to observe real containers and practice recovering from a failure. Use the **AWS simulator** to investigate infrastructure health and review cost estimates for a larger sample fleet.

[Read the 13-page project report](docs/CloudScope-Project-Report.pdf) ? [Kubernetes test results](docs/local-run.json)

## Quick start on Windows

Clone this repository or extract the ZIP to a writable folder. Choose either local demo. Both work without an AWS account. The first run downloads dependencies.

| Demo | Prerequisite | Double-click | Open | Stop |
| --- | --- | --- | --- | --- |
| Simulated infrastructure | Python 3.11 or newer | [start-demo.cmd](start-demo.cmd) | [Dashboard](http://127.0.0.1:8000) | Ctrl+C in the terminal |
| Live container monitoring | Docker Desktop running Linux containers | [start-live.cmd](start-live.cmd) | [Console](http://127.0.0.1:8010) | [stop-live.cmd](stop-live.cmd) |

For a first walkthrough, start the simulator and follow [the incident demo](#demonstrate-an-incident-in-two-minutes). For a portfolio presentation, see [the interview guide](docs/interview.md).

## Test the worker on local Kubernetes

On Windows, [run-pipeline.cmd](run-pipeline.cmd) checks the worker security settings, runs the Python and Terraform tests, builds the worker and deploys it to a temporary Kind cluster. It verifies scaling from one to three replicas, replaces one pod and confirms cleanup. Read [the prerequisites and test procedure](docs/pipeline.md) before running it. Both dashboards work independently of Kubernetes.

## Start CloudScope Live

1. Start Docker Desktop in Linux container mode. On Windows, run [start-live.cmd](start-live.cmd). On Linux or macOS, use `docker compose -f compose.live.yaml up -d --build --wait`.
2. Open [CloudScope Live](http://127.0.0.1:8010). Allow a few seconds for the first samples. Choose **Test CPU** to run a bounded load test. Watch the worker alert fire and clear.
3. Choose **Test recovery** and confirm. Watch the worker go down and return automatically. Open [Grafana](http://127.0.0.1:3100/d/cloudscope/cloudscope-live) for the incident history or export a CSV.
4. Run [stop-live.cmd](stop-live.cmd) or `docker compose -f compose.live.yaml stop` when finished. This stops the four lab containers and retains their Prometheus history.

![Live Docker resource usage and recovery controls](docs/live.png)

Only the console and the disposable worker are monitored. Prometheus collects measurements every two seconds and Grafana reads the same time series. [Read the live lab guide](docs/live.md) for architecture, thresholds, troubleshooting and test instructions.

## Explore the AWS simulator

The simulator checks EC2 instances, EBS volumes and Elastic IPs, then shows the evidence and a troubleshooting checklist for each finding.

**The complete local demo costs ₹0.** It uses sample data, a local SQLite file and assets bundled with the app. No AWS account, payment card, hosted database, paid API or cloud deployment is needed. All demo interactions run offline after installing the Python packages. Dollar amounts in the demo are illustrative estimates.

![CloudScope dashboard showing the sample infrastructure](docs/dashboard.png)

### Start the simulator

On Windows with Python 3.11 or newer, double-click [start-demo.cmd](start-demo.cmd) and open [the dashboard](http://127.0.0.1:8000). The launcher forces demo mode and uses a project virtual environment. A fresh installation downloads free packages on the first run. Keep the terminal open and press Ctrl+C to stop.

For a manual start from PowerShell, use the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:CLOUDSCOPE_MODE = "demo"
.\.venv\Scripts\python.exe app.py
```

On Linux or macOS, run the following commands.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
CLOUDSCOPE_MODE=demo .venv/bin/python app.py
```

If you already use Docker, `docker compose up --build` runs the same demo on port 8000. Stop the Python server first. Run `docker compose down` to stop the container. Docker keeps its own snapshot volume.

## Demonstrate an incident in two minutes

1. Select **Demo scenarios → Baseline**. Open **Critical issues** and inspect `payments-api-01`. Compare the Linux and Windows steps by opening `orders-worker-02`.
2. Choose **Demo scenarios → Service recovery**. Health checks now pass. Select **Est. monthly savings** to review the remaining cost findings and export the filtered CSV.
3. Select **Demo scenarios → After cleanup**. Open **Scan history**, compare the snapshots, then select **Return to latest**. Choose **Baseline** to repeat the exercise.

| Local scenario | Resources | Open findings | Critical | Illustrative monthly opportunity |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 128 | 18 | 2 | $465.56 |
| Service recovery | 128 | 13 | 0 | $465.56 |
| After cleanup | 115 | 0 | 0 | $0.00 |

The scenarios simulate an operator's decisions. CloudScope does not stop instances, delete disks or release addresses. These figures describe a fictional environment and make no claim of realized savings.

## Architecture

```mermaid
flowchart LR
    Browser[Local browser] -->|Scan and review| API[FastAPI]
    API --> Demo[Sample AWS observations]
    Demo --> Rules[Python checks]
    Rules -->|Complete snapshot| DB[(SQLite)]
    DB -->|History and findings| API
    API -. Optional live mode .-> AWS[EC2 and CloudWatch]
    AWS -. Read only .-> Rules
```

- **Collection** — `cloudscope/demo.py` generates three regions and 30 days of history. `cloudscope/aws.py` provides the optional AWS adapter.
- **Decision rules** — `cloudscope/checks.py` selects one finding per resource. The most urgent issue wins. Missing telemetry cannot qualify a server as idle.
- **Storage** — `cloudscope/store.py` keeps the last 120 complete snapshots per account and region set. An API failure leaves the previous snapshot available.
- **Dashboard** — `app.py` serves the API and local files under `static/`. Region filters affect the view. A scan checks all configured regions. The trend uses the last scan on each observed day.
- **Delivery** — The Dockerfile runs as a non-root user. An optional manual GitHub Actions workflow tests the code, validates Terraform and checks the container. No automated deployment is configured.

| Check | Decision |
| --- | --- |
| Failed EC2 status | Either instance or system check reports impaired |
| High CPU | At least 85% average CPU in each of three complete hours |
| Incomplete data | EC2 status or one of the required hourly series is incomplete |
| Idle EC2 | All 168 hours have average CPU under 5% and combined network traffic under 10 MiB per hour |
| Unattached EBS | Volume is available and has no attachments |
| Unused Elastic IP | No association, network interface, instance or service manager |

The rules are review thresholds. A low-traffic recovery server can still be essential. An available disk may hold a required backup. Always verify ownership and dependencies.

## Verify locally

Run these commands with the virtual environment active. On Windows, replace `python` with `.\.venv\Scripts\python.exe` if needed.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check app.py cloudscope live ops tests
```

The tests use local fixtures and SDK stubs. The optional browser smoke test needs Chrome and `python -m pip install playwright==1.56.0`. Start the demo, select **Baseline**, then run `python tests/browser_smoke.py`. It adds demo snapshots, checks local-only browser requests and saves previews under `data/`.

## More detail

- [Interview walkthrough, investigation examples and future scope](docs/interview.md)
- [AWS architecture and cost boundaries](docs/aws.md). The Terraform configuration is included for review. Both local demos run independently of it.
- [Inter font license](static/inter-LICENSE.txt)

This is a single-user tool without login or transport encryption. Keep it on localhost. Treat scan files and CSV exports as private.
