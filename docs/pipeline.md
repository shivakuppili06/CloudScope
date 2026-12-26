# Local Kubernetes release check

The worker runs independently of the dashboards in a temporary single-node Kind cluster. This is an on-demand Windows pipeline for local integration testing. The original simulator and Compose lab still run on their own.

## Run it

Start Docker Desktop in Linux container mode. Install Python 3.11+, Terraform 1.7+, Kind and kubectl on PATH. Use a recent kubectl compatible with the Kind node. The pipeline checks for Docker Desktop's local Windows named pipe and uses its desktop-linux context. Allow space for the node image and Terraform providers. Initial setup and provider initialization can require internet access.

Double-click **run-pipeline.cmd** from the extracted project. Alternatively, in a Python environment with requirements-dev.txt installed, run the following command.

```powershell
python -m ops.pipeline
```

1. The project policy checks inspect the exact worker manifest and the inventory reader IAM policy. Ruff checks Python code and pytest runs the release suite.
2. Terraform initializes with its backend disabled, validates the configuration and runs two plan tests using mocked AWS and archive providers. No AWS credentials, Terraform apply or public deployment are involved.
3. Docker builds the same worker used in the Compose lab. Kind creates a randomly named cluster with a separate temporary kubeconfig. The script loads the image and applies the Deployment in this cluster only.
4. After one worker becomes Ready, the script requests three replicas and waits for all three. It deletes one test pod. Kubernetes reconciles the replica count. The check requires three Ready pods, two surviving UIDs and one new UID. It then scales back to one.
5. Cleanup runs even if the drill fails. On success the script confirms the cluster is gone and stores the most recent successful result in **data/pipeline.json**. Check its UTC timestamp before using it. The image and provider cache remain local.

## What the test proves

The Deployment controller and its ReplicaSet replace a deleted pod. The HTTP probes check that the worker is completing batches. The observed interval includes polling and scheduling delays. Scaling is manual through the script. The exercise does not test automatic scaling, multi-node failover, traffic routing or an AWS deployment. The Compose dashboard monitors its own two services independently.

## Security checks

Run `python -m ops.policy` to review the ten checks without creating a cluster. The inventory policy permits five read actions. The Pod runs as UID 10001, disables automatic service account token mounting, drops Linux capabilities and uses a read-only root filesystem with temporary storage at /tmp. Kubernetes runs the locally loaded image with pull policy Never. The manifest includes readiness and liveness probes and limits each worker to half a CPU core and 128 MiB of memory. These checks test project-specific configuration. They do not scan image vulnerabilities or audit a live AWS account.

## Troubleshooting

- A dependency error means the pipeline stopped before deployment. Check the tool versions and Docker Desktop context.
- If readiness times out, inspect the pod listing and events printed before cleanup. Check Docker memory, image loading and health probes.
- If the terminal was closed early, run `kind get clusters` in the same Docker context. Match the exact random cluster name printed by this run. Only if it remains, use `kind delete cluster --name EXACT_NAME` with that name. Leave unrelated clusters alone.
- The packaged run evidence is in `docs/local-run.json`. A fresh run writes its own results under data.

The optional manual GitHub Actions workflow runs the policy checks and Terraform tests on a hosted runner. The disposable Kind deployment is a separate local command. No hosted workflow is required.
