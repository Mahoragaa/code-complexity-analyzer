# Code Complexity Analyzer

An AI-powered tool that analyzes code complexity, identifies performance bottlenecks, and suggests optimized refactors — all in your browser.

[![Live Demo](https://img.shields.io/badge/Live_Demo-Visit_App-6366f1?style=for-the-badge&logo=amazon-aws)](http://complexity-analyzer-frontend-470895880655.s3-website-us-east-1.amazonaws.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald?style=for-the-badge)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![AWS SAM](https://img.shields.io/badge/AWS_SAM-Serverless-FF9900?style=for-the-badge&logo=amazon-aws)](https://aws.amazon.com/serverless/sam/)

---

![Code Complexity Analyzer](docs/screenshot.png)

## ✨ Features

- **Multi-language support** — Java, Python, JavaScript, and C++
- **AI-powered analysis** — Uses LLMs to determine Big-O time & space complexity
- **Bottleneck detection** — Identifies why your code is inefficient
- **Optimized refactors** — Generates an improved version of your code with explanation
- **Side-by-side comparison** — View original vs. optimized code with a performance chart
- **Persistent history** — All analyses saved and browsable (DynamoDB in production, SQLite locally)
- **Multiple AI providers** — Groq (free, default), Google Gemini, and OpenAI

## 🏗️ Architecture

```
┌─────────────┐     HTTPS      ┌──────────────────┐     invoke     ┌──────────────────┐
│   Browser   │ ──────────────▶│  API Gateway     │ ──────────────▶│  Lambda Function │
│  (S3 site)  │                │  (HTTP API)      │                │  (Python 3.12)   │
└─────────────┘                └──────────────────┘                └────────┬─────────┘
                                                                           │
                                                         ┌─────────────────┼─────────────────┐
                                                         ▼                 ▼                  ▼
                                                   ┌──────────┐    ┌────────────┐    ┌──────────────┐
                                                   │   Groq   │    │  DynamoDB  │    │ Gemini/OpenAI│
                                                   │  (LLM)   │    │ (history)  │    │  (optional)  │
                                                   └──────────┘    └────────────┘    └──────────────┘
```

## 🚀 Quick Start (Local Development)

No AWS account needed for local development.

### 1. Clone & install

```bash
git clone https://github.com/Mahoragaa/code-complexity-analyzer.git
cd code-complexity-analyzer
pip install -r requirements.txt
```

### 2. Set up your API key

```bash
cp .env.example .env
# Edit .env and add your Groq API key (free at https://console.groq.com)
```

### 3. Run the dev server

```bash
python server.py
# → http://localhost:5000
```

That's it — open `http://localhost:5000` in your browser and start analyzing code!

## 🧪 Running Tests

```bash
cd lambda
python -m pytest test_handler.py -v
```

## ☁️ Deploy to AWS

The entire stack runs within the **AWS free tier**. See [DEPLOY.md](DEPLOY.md) for step-by-step instructions.

| Service | Free Tier | Notes |
|---|---|---|
| Lambda | 1M requests/month | Always free |
| DynamoDB | 25 GB + 25 read/write units | Always free |
| API Gateway | 1M requests/month | Free for 12 months |
| S3 | 5 GB storage | Free for 12 months |

## 📁 Project Structure

```
complexity-analyzer/
├── frontend/
│   └── index.html          # Single-page app (CodeMirror editor, Chart.js)
├── lambda/
│   ├── lambda_function.py  # Lambda handler — routes /analyze, /history
│   ├── providers/          # Pluggable AI backends
│   │   ├── base.py         #   Abstract base class
│   │   ├── groq_provider.py
│   │   ├── gemini_provider.py
│   │   └── openai_provider.py
│   ├── prompt_builder.py   # Language-aware LLM prompt assembly
│   ├── history_client.py   # DynamoDB (prod) / SQLite (local) storage
│   ├── validator.py        # Request validation
│   └── test_handler.py     # Unit tests
├── server.py               # Flask dev server (proxies to Lambda handler)
├── run_local.py             # CLI test runner
├── template.yaml           # AWS SAM / CloudFormation template
├── DEPLOY.md               # Step-by-step AWS deployment guide
├── .env.example             # Environment variable reference
└── requirements.txt        # Python dependencies
```

## 🔧 Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Vanilla HTML/CSS/JS, CodeMirror 5, Chart.js |
| Backend | Python 3.12, AWS Lambda |
| AI | Groq (Llama 3.3 70B), Google Gemini, OpenAI |
| Database | DynamoDB (cloud) / SQLite (local) |
| Infrastructure | AWS SAM, API Gateway, S3 |
| Local Dev | Flask |

## 🔑 Supported AI Providers

| Provider | Model | Cost | Setup |
|---|---|---|---|
| **Groq** (default) | Llama 3.3 70B | Free | [console.groq.com](https://console.groq.com) |
| **Google Gemini** | Gemini Pro | Free tier available | [aistudio.google.com](https://aistudio.google.com/apikey) |
| **OpenAI** | GPT-4o Mini | Paid | [platform.openai.com](https://platform.openai.com/api-keys) |

Switch providers by setting `ACTIVE_PROVIDER` in your `.env` file:
```bash
ACTIVE_PROVIDER=groq    # or: gemini, openai
```

## 📄 License

[MIT](LICENSE) — use it however you like.
