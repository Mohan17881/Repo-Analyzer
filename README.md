# GitHub Repo Analyzer

Paste a public GitHub repository URL to explore its technology stack, browse its files, and see suggested setup commands. The dashboard combines GitHub metadata and dependency detection with a Markdown report generated through Groq.

![Repo Analyzer landing page with the repository URL input and animated folder illustration](frontend/screenshots/landing1440.png)

[Mobile preview](frontend/screenshots/landing390.png) · [Desktop report](frontend/screenshots/report1440.png) · [Mobile report](frontend/screenshots/report390.png)

The report screenshots use browser test fixtures. Live analyses use the repository you submit.

## Explore a repository

1. Enter a URL such as `https://github.com/pallets/flask`, or select an example and press **Run**.
2. Watch the elapsed timer while the API processes the request. The scanner is illustrative. The server returns one response when analysis finishes.
3. Use the sticky navigation to jump between the overview, tech stack, architecture, files, setup guide, and AI insights.

Search for a filename, expand directories, or follow a file link to GitHub. Copy the summary, individual commands, or highlighted code snippets. The AI report supports collapsible sections, tables, lists, and fenced code blocks.

### Reading the results

- **Coverage** — The crawler collects up to 200 entries, including directories. The API returns typed metadata for up to 80 entries and a longer path list when available. The explorer counts only confirmed files.
- **Architecture** — The diagram shows directory containment. It cannot establish which services call one another.
- **Setup** — Commands are suggestions derived from detected project files. Check the repository README and review scripts before running them.
- **AI insights** — The backend sends selected repository context to Groq. The default model is `openai/gpt-oss-20b`. Verify generated explanations against the source.

## Run locally

Use Python 3.11 or 3.12, Node.js 22.12 or newer, and npm. Run the backend and frontend in separate terminals from the project root.

### 1. Start the FastAPI backend

```sh
cd backend
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Then install the dependencies.

```sh
python -m pip install -r requirements.txt
```

Create `backend/.env` using [the example](backend/.env.example) as a starting point. The example contains the origins setting only. Add the service credentials below and keep them out of version control.

```dotenv
ALLOWED_ORIGINS=http://localhost:5173
UPSTASH_REDIS_REST_URL=
UPSTASH_REDIS_REST_TOKEN=
GROQ_API_KEY=
GITHUB_TOKEN=
```

| Setting | Purpose |
| --- | --- |
| `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` | Required for rate limiting by default. Use the REST credentials from the same Upstash database. |
| `GROQ_API_KEY` | Enables AI reports. Set `GROQ_MODEL` to override the default model. |
| `GITHUB_TOKEN` | Optional for public repositories. Authenticates requests to the GitHub API. |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins. Include the exact scheme, host, and port used by your browser. |

For local development without Redis, set `RATE_LIMIT_FAIL_OPEN=true` in the backend environment. This allows requests when Redis is unavailable and enables the development reset endpoint. Keep it disabled in production.

```sh
python -m uvicorn main:app --reload --port 8000
```

Open [the health endpoint](http://localhost:8000/health) to check configuration flags. A running API can still reject analysis requests if Redis is unavailable.

### 2. Start the React frontend

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). The checked-in `frontend/.env.development` points to `http://localhost:8000`. If the API runs elsewhere, set `VITE_API_URL` in `frontend/.env.development.local` and restart Vite. Use the base URL without `/analyze`.

### Production configuration

Set `VITE_API_URL` before building the frontend or use the value in `frontend/.env.production`. Vite embeds client variables in the bundle, so keep all credentials on the backend. Set `ENVIRONMENT=production` on the API host and include the deployed frontend origin in `ALLOWED_ORIGINS`. Production disables the development rate-limit override.

## API

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/health` | Returns service status and configuration flags. |
| POST | `/analyze` | Accepts a GitHub repository URL and returns a single JSON report. |
| GET | `/reset-limit` | Resets the caller’s quota when the development override is enabled. |

Example request body for `POST /analyze`

```json
{ "url": "https://github.com/pallets/flask" }
```

The response includes `repo`, `detected`, `folder_structure`, `contents`, `run_locally`, `notes`, `ai_report`, `remaining_requests`, and `rate_limit`. See [the response models](backend/schemas.py) for field types.

The default limit is **three requests per IP per hour**. A `429` response includes a retry delay. For a `503`, check the backend logs and Redis configuration. If the browser blocks a request, compare its origin with `ALLOWED_ORIGINS`.

## Development checks

From `frontend/`, run `npm run lint` for Oxlint or `npm run build` for a production bundle in `dist/`. Run `npm test` to build and launch the [Playwright smoke tests](frontend/smoke.mjs) in installed Chrome. They intercept analysis requests, so they need no backend credentials and consume no quota.

From the project root with the Python environment active, run the backend regression tests.

```sh
python backend/tests/test_analyze_failures.py
```

## Code map

| Area | Entry points |
| --- | --- |
| Landing page, scanner, and request handling | [App.jsx](frontend/src/App.jsx), [Hero.jsx](frontend/src/Hero.jsx), [api.js](frontend/src/api.js) |
| Dashboard, explorer, and Markdown | [Report.jsx](frontend/src/Report.jsx), [Files.jsx](frontend/src/Files.jsx), [Guide.jsx](frontend/src/Guide.jsx) |
| API routes, CORS, and Redis | [main.py](backend/main.py) |
| GitHub crawling, detection, and AI | [github_client.py](backend/github_client.py), [analyzer.py](backend/analyzer.py), [ai.py](backend/ai.py) |

See [report integration notes](frontend/REPORT.md) for proposed structured architecture data and progress events.

## Author

Mohana Krishna Doddi · [GitHub](https://github.com/Mohan17881) · [LinkedIn](https://www.linkedin.com/in/mohana-krishna-doddi-620108379/)
