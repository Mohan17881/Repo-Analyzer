import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from upstash_redis import Redis

from github_client import get_repo_metadata, get_repo_contents_recursive, get_raw_file
from analyzer import analyze_repo
from ai import generate_repo_report
from schemas import AnalyzeRequest, AnalyzeResponse

load_dotenv()

# ── Upstash Redis ─────────────────────────────────────────────────────────────
redis = Redis(
    url=os.getenv("UPSTASH_REDIS_REST_URL", ""),
    token=os.getenv("UPSTASH_REDIS_REST_TOKEN", ""),
)

RATE_LIMIT = 3
WINDOW_SECONDS = 3600  # 1 hour

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(title="GitHub Repo Analyzer", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check_rate_limit(ip: str) -> tuple[bool, int]:
    """
    Returns (allowed: bool, value: int)
    - If allowed → value = remaining requests after this one
    - If blocked → value = TTL seconds remaining
    """
    key = f"repo_limit:{ip}"
    current = redis.get(key)

    if current is None:
        redis.set(key, 1, ex=WINDOW_SECONDS)
        return True, RATE_LIMIT - 1

    count = int(current)
    if count >= RATE_LIMIT:
        ttl = redis.ttl(key)
        return False, max(int(ttl), 0)

    redis.incr(key)
    return True, RATE_LIMIT - (count + 1)


def parse_owner_repo(url: str) -> tuple[Optional[str], Optional[str]]:
    """Parse owner and repo name from a GitHub URL."""
    url = url.strip().rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    try:
        after = url.split("github.com/")[1]
        parts = after.split("/")
        if len(parts) >= 2:
            return parts[0], parts[1]
    except (IndexError, ValueError):
        pass
    return None, None


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/reset-limit")
async def reset_limit(request: Request):
    """DEV endpoint — resets rate limit for the caller's IP."""
    ip = get_client_ip(request)
    redis.delete(f"repo_limit:{ip}")
    return {"message": f"Rate limit reset for {ip}", "ip": ip}


@app.post("/analyze")
async def analyze(body: AnalyzeRequest, request: Request):
    ip = get_client_ip(request)

    # ── Rate limit check ──────────────────────────────────────────────────────
    allowed, value = check_rate_limit(ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "message": "Rate limit exceeded.",
                "retry_after_seconds": value,
            },
        )
    remaining = value

    # ── Parse URL ─────────────────────────────────────────────────────────────
    raw_url = str(body.url)
    owner, repo = parse_owner_repo(raw_url)
    if not owner or not repo:
        raise HTTPException(status_code=400, detail="Invalid GitHub repository URL.")

    # ── Fetch metadata ────────────────────────────────────────────────────────
    meta = await get_repo_metadata(owner, repo)
    if meta is None:
        raise HTTPException(
            status_code=404,
            detail=f"Repository '{owner}/{repo}' not found or is private.",
        )

    # ── Fetch contents recursively ────────────────────────────────────────────
    contents = await get_repo_contents_recursive(owner, repo)

    # ── Fetch important raw files ─────────────────────────────────────────────
    IMPORTANT_PATTERNS = ["README.md", "package.json", ".env.example", "pom.xml", "build.gradle", "requirements.txt", "pyproject.toml"]
    file_texts: dict[str, str] = {}

    for item in contents:
        if item["type"] != "file":
            continue
        item_path = item["path"]
        for pattern in IMPORTANT_PATTERNS:
            if item_path.endswith(pattern) and item.get("download_url"):
                text = await get_raw_file(item["download_url"])
                if text:
                    file_texts[item_path] = text
                break

    # ── Analyze tech stack ────────────────────────────────────────────────────
    analysis = analyze_repo(contents, file_texts)

    # ── Build AI prompt ───────────────────────────────────────────────────────
    readme_text = ""
    pkg_json_text = ""

    for path, text in file_texts.items():
        if path.endswith("README.md") and not readme_text:
            readme_text = text[:8000]
        if path.endswith("package.json") and not pkg_json_text:
            pkg_json_text = text[:8000]

    prompt_parts = [
        f"## Repository: {meta['full_name']}",
        f"Description: {meta.get('description') or 'N/A'}",
        f"Stars: {meta['stars']} | Forks: {meta['forks']} | Language: {meta.get('language') or 'N/A'}",
        "",
        "## Detected Tech Stack",
        f"Languages: {', '.join(analysis['languages']) or 'None detected'}",
        f"Frameworks: {', '.join(analysis['frameworks']) or 'None detected'}",
        f"Package Manager: {analysis['package_manager'] or 'N/A'}",
        f"Manifests: {', '.join(analysis['manifests']) or 'None'}",
        "",
        "## Folder Structure (sample)",
        "\n".join(analysis["folder_structure"][:50]),
        "",
    ]

    if readme_text:
        prompt_parts += ["## README.md", readme_text, ""]

    if pkg_json_text:
        prompt_parts += ["## package.json", pkg_json_text, ""]

    prompt = "\n".join(prompt_parts)

    # ── Generate AI report ────────────────────────────────────────────────────
    ai_report = await generate_repo_report(prompt)

    # ── Build response ────────────────────────────────────────────────────────
    return {
        "remaining_requests": remaining,
        "rate_limit": RATE_LIMIT,
        "repo": meta,
        "detected": {
            "languages": analysis["languages"],
            "frameworks": analysis["frameworks"],
            "manifests": analysis["manifests"],
            "package_manager": analysis["package_manager"],
        },
        "folder_structure": analysis["folder_structure"],
        "run_locally": analysis["run_locally"],
        "notes": analysis["notes"],
        "ai_report": ai_report,
        "contents": contents[:80],
    }
