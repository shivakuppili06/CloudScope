# Optional AWS integration

**Stay in demo mode for a zero-cost project.** Everything in the main walkthrough runs locally. Live AWS requests, provisioned resources and hosted CI may incur charges. This document describes the extension for review. No cloud deployment is needed.

## Local read-only adapter

The Windows launcher always selects demo mode. Live collection requires starting the Python application separately with `CLOUDSCOPE_MODE=aws`, an expected 12-digit `CLOUDSCOPE_ACCOUNT_ID`, and an authorized AWS profile. `CLOUDSCOPE_REGIONS` accepts one to eight comma-separated regions and defaults to `ap-south-1`. Credentials stay in the SDK's credential chain. Never put credentials in the dashboard, source files or a shared archive.

The application checks the account with STS before reading inventory. [The reader policy](../infra/read-policy.json) lists the EC2 and CloudWatch actions. The scanner only reads running instances, EBS volumes and Elastic IPs. It makes no changes to these resources.

The collector groups up to 100 instances per [CloudWatch GetMetricData request](https://docs.aws.amazon.com/AmazonCloudWatch/latest/APIReference/API_GetMetricData.html). Each instance uses three [EC2 metrics](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html) over 168 complete UTC hours. CPU uses Average. NetworkIn and NetworkOut use Sum. Partial series are discarded. An API exception aborts the scan.

Savings come only from the optional `CloudScopeMonthlyUSD` tag on resources with cost findings. The value represents estimated avoidable monthly spend in USD, for example `15.75`. Missing or invalid values are flagged and excluded. No live pricing or billing data is retrieved.

## Optional scheduled scanner

```mermaid
flowchart LR
    Schedule[EventBridge Scheduler] -->|Invoke| Lambda[Python Lambda]
    Lambda -->|Read| EC2[EC2 inventory and status]
    Lambda -->|Read| CW[CloudWatch metrics]
    Lambda -->|Counts, IDs and rule names| Logs[CloudWatch Logs]
```

[Terraform](../infra/main.tf) describes a single-region Lambda, two IAM roles, scoped policies, a log group with 14-day retention and a disabled daily schedule. The scheduler role can invoke only the scanner. The function reads the configured region and writes to its own log group. The deployment package includes four Python files and uses the [Lambda Python runtime SDK](https://docs.aws.amazon.com/lambda/latest/dg/lambda-python.html). No public application endpoint is created.

The optional job uses the same rules as the dashboard. Results go to CloudWatch Logs. They do not sync to the local SQLite file. The schedule defaults to off even if someone provisions the stack. A disabled schedule alone does not make a provisioned stack free.

## Check the configuration locally

These commands download public Terraform providers and validate the separate scheduled configuration without creating AWS infrastructure.

```bash
terraform -chdir=infra fmt -check
terraform -chdir=infra init -backend=false -input=false
terraform -chdir=infra validate
```

Automated tests use SDK stubs and simulated Lambda contexts. No live AWS deployment was performed.
