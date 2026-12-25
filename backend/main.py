import logging
import os
import re
import sys
import time
import traceback
from typing import Optional

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from upstash_redis import Redis

from github_client import get_repo_metadata, get_repo_contents_recursive, get_raw_file
from analyzer import analyze_repo
from ai import generate_repo_report
from schemas import AnalyzeRequest, AnalyzeResponse

load_dotenv()

# ── Logging (stdout so Vercel captures it; secrets redacted) ──────────────────
# Exception tracebacks can embed upstream error messages (URLs, header-like
# text, provider payloads). Redact known credential values and credential-
# shaped patterns from every record so keys/tokens/authorization headers can
# never reach the log stream. Response bodies never contain exception text.
_SECRET_ENV_VARS = (
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "GITHUB_TOKEN",
    "UPSTASH_REDIS_REST_TOKEN",
    "KV_REST_API_TOKEN",
    "UPSTASH_REDIS_REST_URL",
    "KV_REST_API_URL",
)
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._\-+/=]+")
_AUTH_RE = re.compile(r"(?i)authorization[^\n]*")
_SECRET_KV_RE = re.compile(
    r"(?i)((?:api[_-]?key|access[_-]?token|token|secret|password|credential)\s*[:=]\s*)\S+"
)


def _secret_values() -> list[str]:
    values = []
    for name in _SECRET_ENV_VARS:
        value = (os.getenv(name) or "").strip()
        if len(value) >= 6:
            values.append(value)
    return sorted(values, key=len, reverse=True)


def _redact_secrets(text: str) -> str:
    for secret in _secret_values():
        text = text.replace(secret, "***")
    text = _BEARER_RE.sub("Bearer ***", text)
    text = _AUTH_RE.sub("authorization ***", text)
    text = _SECRET_KV_RE.sub(r"\1***", text)
    return text


class _SecretRedactingFilter(logging.Filter):
    """Redacts secrets from the message and from formatted tracebacks."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        record.msg = _redact_secrets(message)
        record.args = ()
        if record.exc_info and record.exc_info[0] is not None:
            record.exc_text = _redact_secrets(
                "".join(traceback.format_exception(*record.exc_info))
            )
            record.exc_info = None
        return True


_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
)
_handler.addFilter(_SecretRedactingFilter())
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    handlers=[_handler],
    force=True,
)
logger = logging.getLogger("repo_analyzer")
# Keep third-party HTTP client logs out of application logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)

# ── Upstash Redis (lazy: app must boot and serve even if unconfigured) ───────
_redis: Optional[Redis] = None
_redis_checked = False


def _redis_config() -> tuple[str, str]:
    """Upstash REST config; also accepts Vercel KV/Upstash integration names."""
    url = (
        os.getenv("UPSTASH_REDIS_REST_URL")
        or os.getenv("KV_REST_API_URL")
        or ""
    ).strip().rstrip("/")
    token = (
        os.getenv("UPSTASH_REDIS_REST_TOKEN")
        or os.getenv("KV_REST_API_TOKEN")
        or ""
    ).strip()
    return url, token


def _get_redis() -> Optional[Redis]:
    global _redis, _redis_checked
    if _redis_checked:
        return _redis
    _redis_checked = True
    url, token = _redis_config()
    if not url or not token:
        logger.warning(
            "redis_not_configured url_set=%s token_set=%s fail_open=%s",
            bool(url),
            bool(token),
            _dev_mode(),
        )
        return None
    try:
        _redis = Redis(url=url, token=token)
        logger.info("redis_client_initialized")
    except Exception:
        logger.exception("redis_client_init_failed")
        _redis = None
    return _redis

RATE_LIMIT = 3
WINDOW_SECONDS = 3600  # 1 hour

RATE_LIMIT_UNAVAILABLE_DETAIL = (
    "Rate limiting is temporarily unavailable. Please try again later."
)

# Atomic fixed-window check-and-increment. Redis executes Lua scripts
# atomically, so concurrent requests cannot interleave between the limit
# check, the increment, and setting the expiry (the old GET/SET/INCR sequence
# could undercount and bypass the limit). Returns {count, ttl} when allowed
# (count = new value) or {0, ttl} when blocked (counter left unchanged).
RATE_LIMIT_SCRIPT = """
local current = tonumber(redis.call('GET', KEYS[1]) or "0")
if current >= tonumber(ARGV[1]) then
  local ttl = redis.call('TTL', KEYS[1])
  if ttl == -1 then
    redis.call('EXPIRE', KEYS[1], ARGV[2])
    ttl = tonumber(ARGV[2])
  end
  return {0, ttl}
end
local count = redis.call('INCR', KEYS[1])
if count == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[2])
end
local ttl = redis.call('TTL', KEYS[1])
if ttl == -1 then
  redis.call('EXPIRE', KEYS[1], ARGV[2])
  ttl = tonumber(ARGV[2])
end
return {count, ttl}
"""


def _env_flag(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in {"1", "true", "yes"}


def _is_production() -> bool:
    """Production detection: Vercel sets VERCEL_ENV; ENVIRONMENT/APP_ENV elsewhere."""
    if (os.getenv("VERCEL_ENV") or "").strip().lower() == "production":
        return True
    env = (os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or "").strip().lower()
    return env == "production"


def _dev_mode() -> bool:
    """
    Explicit development-only opt-in (fail-open rate limiting, /reset-limit).

    Disabled by default and always disabled in production, even if
    RATE_LIMIT_FAIL_OPEN is set there. Set RATE_LIMIT_FAIL_OPEN=true only in
    local development.
    """
    return not _is_production() and _env_flag("RATE_LIMIT_FAIL_OPEN")

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(title="GitHub Repo Analyzer", version="1.0.0")


def _allowed_origins() -> list[str]:
    """
    Comma-separated ALLOWED_ORIGINS env var -> allowlist.

    load_dotenv() above guarantees .env values are loaded before this runs;
    on Vercel the values come from project environment variables. Missing
    variable means an empty allowlist (no browser origin is permitted),
    never a wildcard.
    """
    raw = os.getenv("ALLOWED_ORIGINS") or ""
    return [entry.strip() for entry in raw.split(",") if entry.strip()]


ALLOWED_ORIGINS = _allowed_origins()


class _UnhandledExceptionMiddleware:
    """
    Catch-all for unhandled errors, registered inside CORSMiddleware so its
    500 responses still pass through CORS and carry Access-Control-Allow-Origin
    for allowed origins (the default Exception handler sits outside user
    middleware and its responses would miss CORS headers). Logs the full
    traceback (redacted by the logging filter) and returns a generic body.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_wrapper(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except HTTPException:
            raise
        except Exception:
            if response_started:
                raise
            logger.exception("unhandled_exception path=%s", scope.get("path", ""))
            response = JSONResponse(
                status_code=500, content={"detail": "Internal server error."}
            )
            await response(scope, receive, send)


# The frontend only POSTs JSON to /analyze (plus GET /health); it sends no
# credentials, cookies, or custom headers. Restrict CORS accordingly.
app.add_middleware(_UnhandledExceptionMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

_redis_url, _redis_token = _redis_config()
logger.info(
    "app_initialized redis_configured=%s groq_configured=%s github_configured=%s "
    "production=%s rate_limit_fail_open=%s cors_origins=%s",
    bool(_redis_url and _redis_token),
    bool(os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")),
    bool(os.getenv("GITHUB_TOKEN")),
    _is_production(),
    _dev_mode(),
    len(ALLOWED_ORIGINS),
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # Preserve existing status codes and response shape; log status only.
    logger.warning("http_exception status=%s path=%s", exc.status_code, request.url.path)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# Unhandled (non-HTTP) exceptions are logged and returned as a safe JSON 500
# by _UnhandledExceptionMiddleware above, inside CORS (see its docstring).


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

    Fail-closed by default: if Redis is unconfigured or a call fails, raises
    HTTP 503 (friendly detail) instead of allowing unlimited requests.
    Fail-open is available only in explicit non-production development mode
    (RATE_LIMIT_FAIL_OPEN=true, see _dev_mode) and is logged loudly.
    The increment + expiry are atomic via RATE_LIMIT_SCRIPT (see above).
    """
    client = _get_redis()
    if client is None:
        if _dev_mode():
            logger.warning("rate_limit_fail_open ip=%s reason=redis_not_configured", ip)
            return True, RATE_LIMIT
        logger.error(
            "rate_limit_unavailable ip=%s reason=redis_not_configured fail_closed=true",
            ip,
        )
        raise HTTPException(status_code=503, detail=RATE_LIMIT_UNAVAILABLE_DETAIL)

    key = f"repo_limit:{ip}"
    try:
        result = client.eval(
            RATE_LIMIT_SCRIPT,
            keys=[key],
            args=[str(RATE_LIMIT), str(WINDOW_SECONDS)],
        )
        count = int(result[0])
        ttl = int(result[1])
    except Exception:
        logger.exception("rate_limit_check_failed ip=%s", ip)
        if _dev_mode():
            logger.warning("rate_limit_fail_open ip=%s reason=redis_error", ip)
            return True, RATE_LIMIT
        raise HTTPException(
            status_code=503, detail=RATE_LIMIT_UNAVAILABLE_DETAIL
        ) from None

    if count == 0:
        return False, max(ttl, 0)
    return True, RATE_LIMIT - count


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
    redis_url, redis_token = _redis_config()
    return {
        "status": "ok",
        "config": {
            "redis": bool(redis_url and redis_token),
            "groq": bool(os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")),
            "github": bool(os.getenv("GITHUB_TOKEN")),
            "production": _is_production(),
            "rate_limit_fail_open": _dev_mode(),
        },
    }


@app.get("/reset-limit")
async def reset_limit(request: Request):
    """DEV endpoint — resets rate limit for the caller's IP.

    Development-only: disabled (404) in production and unless the explicit
    dev opt-in (RATE_LIMIT_FAIL_OPEN=true, non-production) is set, so it
    cannot be used to bypass rate limiting on a deployed instance.
    """
    ip = get_client_ip(request)
    if not _dev_mode():
        logger.warning(
            "reset_limit_disabled ip=%s production=%s", ip, _is_production()
        )
        raise HTTPException(status_code=404, detail="Not found.")
    client = _get_redis()
    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Rate limiting storage is not configured.",
        )
    try:
        client.delete(f"repo_limit:{ip}")
    except Exception:
        logger.exception("rate_limit_reset_failed ip=%s", ip)
        raise HTTPException(
            status_code=503,
            detail="Rate limiting storage is unavailable.",
        ) from None
    logger.info("rate_limit_reset ip=%s", ip)
    return {"message": f"Rate limit reset for {ip}", "ip": ip}


@app.post("/analyze")
async def analyze(body: AnalyzeRequest, request: Request):
    started = time.monotonic()
    ip = get_client_ip(request)

    # ── Rate limit check (fail-closed by default; dev opt-in fail-open) ───────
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
        logger.warning("analyze_invalid_url ip=%s", ip)
        raise HTTPException(status_code=400, detail="Invalid GitHub repository URL.")
    logger.info("analyze_start repo=%s/%s ip=%s", owner, repo, ip)

    # ── Fetch metadata ────────────────────────────────────────────────────────
    try:
        meta = await get_repo_metadata(owner, repo)
    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "analyze_stage_failed stage=metadata repo=%s/%s elapsed=%.2fs",
            owner,
            repo,
            time.monotonic() - started,
        )
        raise HTTPException(
            status_code=502,
            detail="GitHub API is unavailable. Please try again later.",
        ) from None
    if meta is None:
        logger.info("analyze_repo_not_found repo=%s/%s", owner, repo)
        raise HTTPException(
            status_code=404,
            detail=f"Repository '{owner}/{repo}' not found or is private.",
        )

    # ── Fetch contents recursively ────────────────────────────────────────────
    try:
        contents = await get_repo_contents_recursive(owner, repo)
    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "analyze_stage_failed stage=contents repo=%s/%s elapsed=%.2fs",
            owner,
            repo,
            time.monotonic() - started,
        )
        raise HTTPException(
            status_code=502,
            detail="GitHub API is unavailable. Please try again later.",
        ) from None
    logger.info(
        "analyze_stage_complete stage=contents count=%s elapsed=%.2fs",
        len(contents),
        time.monotonic() - started,
    )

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
    logger.info("analyze_stage_complete stage=raw_files count=%s elapsed=%.2fs", len(file_texts), time.monotonic() - started)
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
    logger.info(
        "analyze_complete repo=%s/%s elapsed=%.2fs contents=%s files_fetched=%s",
        owner,
        repo,
        time.monotonic() - started,
        len(contents),
        len(file_texts),
    )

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
