# Converting SAM/CloudFormation stacks to Terraform

This guide is for future agents working on Rust-based AWS Lambda services that were originally deployed with AWS SAM or raw CloudFormation, and that need a Terraform-native equivalent. It captures the decision tree and translation patterns used for `fin` so that future conversions are faster and consistent.

These applications typically share similar architectural features:

- Rust Lambda functions using `cargo-lambda` and the `provided.al2023` custom runtime.
- S3 buckets for input / database storage, with versioning, lifecycle rules, EventBridge notifications, and public access blocks.
- DynamoDB tables with on-demand billing, point-in-time recovery, streams, and GSIs.
- EventBridge rules that invoke Lambda, with optional SQS dead-letter queues.
- SAM-managed IAM policy templates (`DynamoDBCrudPolicy`, `S3ReadPolicy`, `S3CrudPolicy`, etc.).

## Pre-flight validation

Before starting a conversion, verify that the current deployment environment is set up. These tools are also used when a future app is deployed from this system.

```bash
# AWS credentials and target region/profile
aws sts get-caller-identity --profile fin --region us-west-2

# Terraform
terraform -version

# Rust toolchain
cargo --version
rustup target add aarch64-unknown-linux-gnu

# cargo-lambda (subcommand form, not cargo-lambda binary direct)
cargo lambda --version

# Zig (required by cargo-lambda for ARM64 cross-compilation on x86_64 hosts)
zig version

# AWS CLI
aws --version
```

> **Pitfall:** `cargo lambda --version` and `cargo-lambda --version` are not equivalent on all systems. Use the `cargo lambda` subcommand form in scripts.
>
> **Pitfall:** If Zig is missing, `cargo lambda build` opens an interactive prompt offering to install it via NPM or Pip3. Always check `zig version` first to avoid hanging build scripts.

## Source material to read

Read the SAM-side files before proposing Terraform changes.

- `samconfig.toml`: stack name, region, profile, state/deployment bucket, s3 prefix, capabilities, `on_failure` behavior.
- `template.yaml`:
  - `Globals` for Lambda defaults (architecture, runtime, memory, timeout, handler).
  - `Resources` and their logical IDs.
  - `DeletionPolicy` for stateful resources.
  - `Metadata` such as `BuildMethod: rust-cargolambda` and `Binary`.
  - `Policies` on `AWS::Serverless::Function` for SAM policy templates.
  - `Events` for triggers (EventBridgeRule, S3, API, etc.).
  - `Outputs`.

Also read the Lambda crate’s `Cargo.toml` to confirm the binary name (`[[bin]]` or package name) and the workspace root `Cargo.toml` for dependencies.

## Decision tree for future conversions

Use this tree to shorten the grilling session. The recommended answers are the defaults; only ask the user when the app diverges from the pattern.

1. **Deployment model**

   - *Question:* Native Terraform resources or a CloudFormation wrapper (`aws_cloudformation_stack`)?
   - *Recommendation:* Native Terraform resources. It removes SAM macro magic, lets resources deploy in parallel, and keeps state in the S3 backend.

1. **State backend and locking**

   - *Question:* Which S3 bucket holds the state, what is the state key, and how is state locking handled?
   - *Recommendation:*
     - Backend bucket already exists in the account (e.g., `875226113127-us-west-2-tf`).
     - State key convention: `<project>-<version>/terraform.tfstate`.
     - Use `use_lockfile = true` in the S3 backend unless multiple developers share state and require a DynamoDB lock table. As a single-developer app, native S3 locking is the simplest path.
   - *Pitfall:* Creating the lock table with the same Terraform workspace that uses it is a chicken-and-egg problem. If a DynamoDB lock table is required, manage it in a separate bootstrap workspace or accept a manual one-time setup.

1. **Project layout and naming**

   - *Question:* Where do the Terraform files live and how are resources named?
   - *Recommendation:*
     - Files under `terraform/` at the repo root: `providers.tf`, `variables.tf`, `locals.tf`, `main.tf`, `outputs.tf`.
     - `local.prefix = "${var.project}-${var.environment}"` (e.g., `fin-v3`).
     - S3 buckets must be globally unique: use `bucket_prefix = "${local.prefix}-main-"` and let AWS append a random suffix.
     - Deterministic resources (DynamoDB tables, Lambda functions, EventBridge rules, IAM roles, SQS queues) use deterministic prefixed names such as `${local.prefix}-table`.
     - Standard tags: `Project`, `Environment`, `ManagedBy = "terraform"`.

1. **Build artifact and Lambda deployment flow**

   - *Question:* How is the Rust binary built and deployed?
   - *Recommendation:*
     - A shell script or CI step runs `cargo lambda build --release --bin <binary> --target aarch64-unknown-linux-gnu --output-format zip`.
     - Terraform manages the deployment artifact bucket (`aws_s3_bucket.artifacts`) and the zip object (`aws_s3_object`).
     - `aws_lambda_function` consumes the object via `s3_bucket`, `s3_key`, and `s3_object_version`. Enable versioning on the artifacts bucket so `s3_object_version` is populated.

1. **IAM policy translation**

   - *Question:* How are SAM policy templates translated?
   - *Recommendation:*
     - Attach `arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole` for CloudWatch Logs.
     - Add an `aws_iam_role_policy` inline policy whose statements exactly match the actions granted by the SAM templates:
       - `DynamoDBCrudPolicy` → DynamoDB read/write actions on the table ARN and `${table_arn}/index/*`.
       - `S3ReadPolicy` → `GetObject` and `ListBucket` on the main bucket plus object path.
       - `S3CrudPolicy` → `DeleteObject`, `GetObject`, `ListBucket`, `PutObject` on the database bucket plus object path.
     - Ask whether to tighten to least privilege; default to SAM-equivalent permissions.

1. **Data loss protection**

   - *Question:* Which resources must survive a Terraform destroy?
   - *Recommendation:* Apply `lifecycle { prevent_destroy = true }` to any resource that had `DeletionPolicy: Retain` in SAM (usually S3 buckets and the DynamoDB table). Keep it off transient compute resources.

1. **EventBridge and DLQ wiring**

   - *Question:* How is the Lambda trigger wired?
   - *Recommendation:*
     - `aws_s3_bucket_notification` with `eventbridge = true` on the trigger bucket.
     - `aws_cloudwatch_event_rule` with `event_pattern` matching SAM’s pattern.
     - `aws_cloudwatch_event_target` pointing at the Lambda, with `dead_letter_config` to an `aws_sqs_queue` DLQ.
     - `aws_lambda_permission` allowing `events.amazonaws.com` to invoke the function.
     - Make `aws_cloudwatch_event_target` depend on the Lambda permission to avoid missing-permission races.

1. **Observability**

   - *Question:* What outputs and logging are needed?
   - *Recommendation:*
     - Reproduce SAM’s outputs (`bucket_name`, `database_bucket_name`, `table_name`).
     - Add Lambda function name and ARN outputs for sanity checks by the build script or CI.
     - Create an explicit `aws_cloudwatch_log_group` for the Lambda with a retention period (e.g., 7 days).

## Resource mapping cheat sheet

| SAM / CloudFormation | Terraform resources | Notes |
| -- | -- | -- |
| `AWS::S3::Bucket` (with lifecycle) | `aws_s3_bucket`, `aws_s3_bucket_versioning`, `aws_s3_bucket_public_access_block`, `aws_s3_bucket_lifecycle_configuration` | Lifecycle uses `filter { prefix = "" }` for whole-bucket rules. |
| `AWS::S3::Bucket` (EventBridge notification) | `aws_s3_bucket_notification` with `eventbridge = true` | SAM puts the EventBridge flag on the bucket; Terraform splits it out. |
| `AWS::DynamoDB::Table` | `aws_dynamodb_table` | Use `billing_mode = "PAY_PER_REQUEST"`, `stream_enabled`, `point_in_time_recovery`, GSIs with `global_secondary_index`. |
| `DeletionPolicy: Retain` | `lifecycle { prevent_destroy = true }` | Apply to stateful resources only. |
| `AWS::Serverless::Function` | `aws_lambda_function`, `aws_iam_role`, `aws_iam_role_policy`, `aws_iam_role_policy_attachment` | Set `runtime = "provided.al2023"`, `handler = "bootstrap"`, `architectures = ["arm64"]`. |
| `Metadata: rust-cargolambda` | `cargo lambda build` in deploy script | Build the binary named in SAM. |
| `Events: EventBridgeRule` | `aws_cloudwatch_event_rule`, `aws_cloudwatch_event_target`, `aws_lambda_permission` | Preserve the original event pattern. |
| `DeadLetterConfig` (SQS) | `aws_sqs_queue`, `aws_cloudwatch_event_target.dead_letter_config` | Use the queue ARN. |
| SAM policy templates | Inline `aws_iam_role_policy` or standalone `aws_iam_policy` + `aws_iam_role_policy_attachment` | Terraform has no SAM policy templates. |
| `Outputs` | `output` blocks | Multiply outputs as needed for scripts/CI. |

## Build script template

A single build-and-apply script should:

1. Locate the repo root by walking up from its own directory until `Cargo.toml` is found, so it works whether it lives at the project root or in `scripts/`.
1. Verify tools: `cargo`, `cargo-lambda` binary on PATH, `zig`, `terraform`, `aws`.
1. Verify AWS identity with the configured profile.
1. Build the zip:
   ```bash
   cargo lambda build --release --bin <binary-name> --target aarch64-unknown-linux-gnu --output-format zip
   ```
1. Initialize Terraform if needed.
1. Run `terraform apply`, passing any extra CLI arguments through (e.g., `-auto-approve`).

Store the zip path in a Terraform variable or local default such as `../target/lambda/<binary>/bootstrap.zip` relative to the `terraform/` directory.

## Common pitfalls

- **`noncurrent_version_expiration` uses `noncurrent_days`**, not `days`. `terraform validate` will catch this.
- `aws_s3_bucket_notification` must be the only notification resource on a bucket. Do not combine it with a legacy `aws_s3_bucket_notification` queue topic on the same bucket.
- `aws_lambda_function` with `s3_object_version` requires the artifacts bucket to have versioning enabled.
- The `bootstrap` binary must be at the root of the zip. `cargo lambda --output-format zip` handles this.
- `event_pattern` for EventBridge uses `jsonencode(...)`. Reference bucket names with `aws_s3_bucket.<name>.id` so the rule updates if the bucket name changes.
- For custom runtimes, `handler` is always `"bootstrap"` and `runtime` is `"provided.al2023"`.
- If the build host is x86_64, `cargo lambda build --target aarch64-unknown-linux-gnu` will not succeed without Zig. Pre-check `zig version` in the script.

## Concrete reference

The current repo contains a working reference implementation:

- `terraform/providers.tf`, `variables.tf`, `locals.tf`, `main.tf`, `outputs.tf`
- `build-and-apply.sh`
- `.gitignore` updated to ignore `.terraform/`

Future conversions should follow the same structure and ask the same decision-tree questions; deviations from the pattern should drive the grilling session.
