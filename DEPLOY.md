# Deploying to AWS — Code Complexity Analyzer

All services used here are within the **AWS free tier** for personal use.

## Prerequisites

1. **AWS Account** — [aws.amazon.com](https://aws.amazon.com/free) (free, needs a credit card for verification)
2. **AWS CLI** — `winget install Amazon.AWSCLI` then `aws configure`
3. **SAM CLI** — `winget install Amazon.SAM-CLI`

Confirm installation:
```powershell
aws --version
sam --version
```

---

## Step 1 — Configure samconfig.toml

Open `samconfig.toml` and replace `YOUR_GROQ_API_KEY_HERE` with your actual key from [console.groq.com](https://console.groq.com):

```toml
parameter_overrides = "GroqApiKey=gsk_XXXX... ActiveProvider=groq"
```

Change the region if preferred (default: `us-east-1`).

---

## Step 2 — Build the Lambda package

```powershell
sam build
```

SAM will install `lambda/requirements.txt` (groq + boto3) into the build artifact.

---

## Step 3 — Deploy to AWS

```powershell
sam deploy
```

This will:
- Package the Lambda function
- Create an S3 bucket for SAM artifacts (auto-managed)
- Deploy: Lambda function + HTTP API Gateway + DynamoDB table + frontend S3 bucket

After deploy, copy the two output values:
```
Outputs:
  ApiUrl      →  https://xxxxxx.execute-api.us-east-1.amazonaws.com
  FrontendUrl →  http://complexity-analyzer-frontend-123456789.s3-website-us-east-1.amazonaws.com
```

---

## Step 4 — Configure the frontend for production

Open `frontend/index.html` and find the comment near the bottom of the `<script>` block:

```html
<!-- For production: set window.API_BASE_URL before this script -->
```

Add a `<script>` tag just BEFORE the main script:

```html
<script>window.API_BASE_URL = 'https://xxxxxx.execute-api.us-east-1.amazonaws.com';</script>
```

---

## Step 5 — Upload frontend to S3

```powershell
aws s3 sync frontend/ s3://complexity-analyzer-frontend-<YOUR_ACCOUNT_ID>/
```

Then visit the **FrontendUrl** output value in your browser.

---

## Free Tier Breakdown

| Service | Free Allowance | Notes |
|---|---|---|
| Lambda | 1M requests/month + 400K GB-sec/month | **Always free** |
| DynamoDB | 25 WCU + 25 RCU + 25 GB | **Always free** |
| API Gateway HTTP | 1M requests/month | Free for 12 months |
| S3 | 5 GB storage + 20K GET | Free for 12 months |

For a personal project, this is effectively free indefinitely.

---

## Teardown (optional)

```powershell
# Remove all deployed resources
sam delete --stack-name code-complexity-analyzer
```

DynamoDB history data will be deleted. Export it first if needed.

---

## Local Development (no AWS needed)

```powershell
# Install deps
pip install -r requirements.txt

# Start the dev server
python server.py
# → http://localhost:5000
```

History is saved to `history.db` (SQLite) automatically when running locally.
