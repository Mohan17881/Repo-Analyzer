# GitHub Repo Analyzer

A full-stack tool to analyze any public GitHub repository by URL.

## Features

- 🔍 Recursive repo crawler (up to 200 files)
- 🧠 Tech stack detection (languages, frameworks, manifests, package manager)
- 🤖 AI-generated codebase report via Groq (llama-3.1-8b-instant)
- ⚡ Rate limiting with Upstash Redis (3 req/hour per IP)
- 💀 Brutalist UI (thick borders, hard shadows, Space Mono font)

## Project Structure

```
github_repo_analyzer/
├── backend/
│   ├── .env                 # Your API keys (fill in)
│   ├── requirements.txt
│   ├── main.py              # FastAPI app
│   ├── github_client.py     # GitHub API client
│   ├── analyzer.py          # Tech stack analyzer
│   ├── ai.py                # Groq report generator (OpenAI SDK)
│   └── schemas.py           # Pydantic models
└── frontend/
    ├── src/
    │   ├── App.jsx           # Main React app
    │   ├── main.jsx
    │   └── index.css         # Brutalism design system
    ├── tailwind.config.js
    └── index.html
```

## Setup

### 1. Fill in `.env`

Edit `backend/.env`:

```
GITHUB_TOKEN=ghp_your_token_here
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=llama-3.1-8b-instant
UPSTASH_REDIS_REST_URL=https://your-url.upstash.io
UPSTASH_REDIS_REST_TOKEN=your_token_here
```

### 2. Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Visit: http://localhost:5173

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/analyze` | Analyze a repo by URL |
| `GET` | `/reset-limit` | Reset rate limit (dev only) |

## Notes

- Works only with **public** GitHub repositories
- Rate limit: **3 requests per hour per IP**
- Crawl limit: **200 files** per repo
- AI model: `llama-3.1-8b-instant` via Groq (OpenAI-compatible SDK)
