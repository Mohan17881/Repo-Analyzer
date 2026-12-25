"""Regression tests for /analyze failure modes (no network, no real keys).

Run:  python backend/tests/test_analyze_failures.py
Exits non-zero on any failure. Covers: fail-closed rate limiting (503) by
default, dev-only fail-open opt-in, production overrides, atomic Lua-script
rate limiting under concurrency, /reset-limit gating, secret redaction in
logs, preserved 400/404/429/422 contracts, and GitHub upstream mapping.
"""
import asyncio
import contextlib
import io
import logging
import os
import subprocess
import sys
import threading
import time
import unittest.mock as mock
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

# CORS tests require the production allowlist; set it before importing main
# (load_dotenv does not override variables already present in the env).
os.environ["ALLOWED_ORIGINS"] = (
    "http://localhost:5173,https://github-repoanalyzer.netlify.app"
)

import httpx  # noqa: E402
import main  # noqa: E402
import ai  # noqa: E402
import github_client  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

RESULTS = []


def check(name, cond, extra=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS" if cond else "FAIL"), name, str(extra)[:200])


# ── Fakes ─────────────────────────────────────────────────────────────────────

META = {
    "name": "Hello-World", "full_name": "octocat/Hello-World",
    "description": "test", "stars": 1, "forks": 0, "language": None,
    "html_url": "https://github.com/octocat/Hello-World",
    "private": False, "default_branch": "main",
}
CONTENTS = [
    {"type": "file", "name": "README.md", "path": "README.md", "size": 5, "download_url": "https://x/r"},
    {"type": "file", "name": "package.json", "path": "package.json", "size": 5, "download_url": "https://x/p"},
]
URL = {"url": "https://github.com/octocat/Hello-World"}


class CountingRedis:
    """Thread-safe in-memory mirror of main.RATE_LIMIT_SCRIPT semantics.

    Deliberately exposes only eval()/delete(): if the app regresses to
    non-atomic GET/SET/INCR calls, these tests fail loudly.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._data = {}  # key -> [count, expire_at_monotonic]

    def eval(self, script, keys=None, args=None):
        assert "INCR" in script and "EXPIRE" in script and "GET" in script
        limit, window, key = int(args[0]), int(args[1]), keys[0]
        with self._lock:
            now = time.monotonic()
            entry = self._data.get(key)
            if entry and entry[1] <= now:
                entry = None
            current = entry[0] if entry else 0
            if current >= limit:
                return [0, int(entry[1] - now) if entry else window]
            count = current + 1
            expire = entry[1] if entry else now + window
            self._data[key] = [count, expire]
            return [count, int(expire - now)]

    def delete(self, key):
        with self._lock:
            self._data.pop(key, None)
        return 1


class RaisingRedis:
    def eval(self, script, keys=None, args=None):
        raise RuntimeError("redis down Bearer sentinel-abc123")

    def delete(self, key):
        raise RuntimeError("redis down Bearer sentinel-abc123")


class FullRedis:
    def eval(self, script, keys=None, args=None):
        return [0, 123]

    def delete(self, key):
        return 1


@contextlib.contextmanager
def env_with(**overrides):
    """Patch env vars; value None removes the variable."""
    with mock.patch.dict(os.environ):
        for k, v in overrides.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield


PROD_ENV = {"RATE_LIMIT_FAIL_OPEN": None, "VERCEL_ENV": None,
            "ENVIRONMENT": None, "APP_ENV": None}
DEV_ENV = {**PROD_ENV, "RATE_LIMIT_FAIL_OPEN": "true"}


@contextlib.contextmanager
def use_redis(client):
    old, old_checked = main._redis, main._redis_checked
    main._redis, main._redis_checked = client, True
    try:
        yield
    finally:
        main._redis, main._redis_checked = old, old_checked


def client():
    return TestClient(main.app, raise_server_exceptions=False)


UPSTREAM_CALLS = {"meta": 0}


async def fake_meta(owner, repo):
    UPSTREAM_CALLS["meta"] += 1
    return META


async def fake_contents(owner, repo):
    return CONTENTS


async def fake_raw(url):
    return '{"dependencies":{"react":"1"}}' if url.endswith("/p") else "# hi"


async def fake_ai(prompt):
    return "fake report"


def happy_upstream():
    return contextlib.ExitStack()


@contextlib.contextmanager
def mocked_upstream():
    UPSTREAM_CALLS["meta"] = 0
    with mock.patch.object(main, "get_repo_metadata", fake_meta), \
         mock.patch.object(main, "get_repo_contents_recursive", fake_contents), \
         mock.patch.object(main, "get_raw_file", fake_raw), \
         mock.patch.object(main, "generate_repo_report", fake_ai):
        yield


# ── Fail-closed (default) ─────────────────────────────────────────────────────

with env_with(**PROD_ENV), use_redis(RaisingRedis()), mocked_upstream():
    r = client().post("/analyze", json=URL)
    check("prod_redis_error_503", r.status_code == 503, f"{r.status_code} {r.text[:150]}")
    check("prod_503_friendly_detail",
          r.json().get("detail") == main.RATE_LIMIT_UNAVAILABLE_DETAIL, r.text[:150])
    check("prod_503_upstream_not_called", UPSTREAM_CALLS["meta"] == 0)
    check("prod_503_no_sentinel_in_body", "sentinel" not in r.text)

with env_with(**PROD_ENV), use_redis(None), mocked_upstream():
    r = client().post("/analyze", json=URL)
    check("prod_redis_unconfigured_503", r.status_code == 503, f"{r.status_code} {r.text[:150]}")

# ── Dev opt-in fail-open (explicit, non-production only) ──────────────────────

with env_with(**DEV_ENV), use_redis(RaisingRedis()), mocked_upstream():
    r = client().post("/analyze", json=URL)
    check("dev_fail_open_on_error_200", r.status_code == 200, f"{r.status_code} {r.text[:150]}")

with env_with(**DEV_ENV), use_redis(None), mocked_upstream():
    r = client().post("/analyze", json=URL)
    check("dev_fail_open_unconfigured_200", r.status_code == 200, f"{r.status_code}")
    check("dev_fail_open_remaining_is_limit",
          r.json().get("remaining_requests") == main.RATE_LIMIT, r.json().get("remaining_requests"))

with env_with(**{**DEV_ENV, "VERCEL_ENV": "production"}), use_redis(RaisingRedis()), mocked_upstream():
    r = client().post("/analyze", json=URL)
    check("production_overrides_dev_flag_vercel", r.status_code == 503, f"{r.status_code}")

with env_with(**{**DEV_ENV, "ENVIRONMENT": "production"}), use_redis(None), mocked_upstream():
    r = client().post("/analyze", json=URL)
    check("production_overrides_dev_flag_env", r.status_code == 503, f"{r.status_code}")

with env_with(**PROD_ENV):
    check("dev_mode_off_by_default", main._dev_mode() is False)
    check("not_production_by_default", main._is_production() is False)
with env_with(**{**DEV_ENV, "VERCEL_ENV": "production"}):
    check("dev_mode_false_in_production", main._dev_mode() is False)

# ── Atomic rate limiting ──────────────────────────────────────────────────────

check("lua_script_uses_incr_and_expire",
      "INCR" in main.RATE_LIMIT_SCRIPT and "EXPIRE" in main.RATE_LIMIT_SCRIPT
      and "GET" in main.RATE_LIMIT_SCRIPT)

with env_with(**PROD_ENV), use_redis(CountingRedis()), mocked_upstream():
    c = client()
    statuses, remainings = [], []
    for _ in range(4):
        r = c.post("/analyze", json=URL)
        statuses.append(r.status_code)
        if r.status_code == 200:
            remainings.append(r.json()["remaining_requests"])
    check("atomic_sequence_statuses", statuses == [200, 200, 200, 429], statuses)
    check("atomic_sequence_remaining", remainings == [2, 1, 0], remainings)

# Concurrency: exactly RATE_LIMIT of 20 simultaneous attempts are allowed.
fake = CountingRedis()
with env_with(**PROD_ENV), use_redis(fake):
    outcomes = []
    lock = threading.Lock()

    def attempt():
        try:
            allowed, _ = main.check_rate_limit("203.0.113.7")
            with lock:
                outcomes.append(allowed)
        except HTTPException:
            with lock:
                outcomes.append("raised")

    threads = [threading.Thread(target=attempt) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    check("atomic_concurrent_exactly_limit_allowed",
          outcomes.count(True) == main.RATE_LIMIT and outcomes.count(False) == 17,
          {v: outcomes.count(v) for v in set(outcomes)})

with env_with(**PROD_ENV), use_redis(FullRedis()):
    r = client().post("/analyze", json=URL)
    check("rate_limited_429_preserved", r.status_code == 429, f"{r.status_code} {r.text[:150]}")
    try:
        check("rate_limit_detail_preserved", r.json()["detail"]["retry_after_seconds"] == 123)
    except Exception:
        check("rate_limit_detail_preserved", False, r.text[:150])

# ── /reset-limit gating ───────────────────────────────────────────────────────

with env_with(**PROD_ENV), use_redis(CountingRedis()):
    r = client().get("/reset-limit")
    check("reset_limit_disabled_by_default_404", r.status_code == 404, f"{r.status_code}")

with env_with(**DEV_ENV), use_redis(CountingRedis()):
    r = client().get("/reset-limit")
    check("reset_limit_dev_200", r.status_code == 200
          and set(r.json()) == {"message", "ip"}, f"{r.status_code} {r.text[:150]}")

with env_with(**{**DEV_ENV, "VERCEL_ENV": "production"}), use_redis(CountingRedis()):
    r = client().get("/reset-limit")
    check("reset_limit_disabled_in_production_404", r.status_code == 404, f"{r.status_code}")

with env_with(**DEV_ENV), use_redis(RaisingRedis()):
    r = client().get("/reset-limit")
    check("reset_limit_dev_redis_down_503", r.status_code == 503, f"{r.status_code}")

# ── Preserved contracts: 400 / 404 / 422 ──────────────────────────────────────

with env_with(**PROD_ENV), use_redis(CountingRedis()):
    r = client().post("/analyze", json={"url": "https://example.com/foo/bar"})
    check("invalid_url_400_preserved", r.status_code == 400
          and r.json().get("detail") == "Invalid GitHub repository URL.",
          f"{r.status_code} {r.text[:150]}")

    r = client().post("/analyze", json={})
    check("validation_422_preserved", r.status_code == 422, f"{r.status_code}")

async def meta_none(owner, repo):
    return None

with env_with(**PROD_ENV), use_redis(CountingRedis()), \
     mock.patch.object(main, "get_repo_metadata", meta_none):
    r = client().post("/analyze", json=URL)
    check("not_found_404_preserved", r.status_code == 404
          and "not found or is private" in r.json().get("detail", ""),
          f"{r.status_code} {r.text[:150]}")

# ── GitHub upstream mapping (404 -> None/404, 401/403 -> 502) ─────────────────

def fake_transport(status):
    def handler(request):
        return httpx.Response(status, json={} if status != 200 else META)
    return httpx.MockTransport(handler)


async def run_metadata_case(status):
    orig = httpx.AsyncClient

    def factory(*a, **k):
        k["transport"] = fake_transport(status)
        return orig(*a, **k)

    httpx.AsyncClient = factory
    try:
        res = await github_client.get_repo_metadata("o", "r")
        return "none" if res is None else "ok"
    except HTTPException as e:
        return f"http{e.status_code}"
    finally:
        httpx.AsyncClient = orig


check("github_404_maps_to_none", asyncio.run(run_metadata_case(404)) == "none")
check("github_403_maps_to_502", asyncio.run(run_metadata_case(403)) == "http502")
check("github_401_maps_to_502", asyncio.run(run_metadata_case(401)) == "http502")

with env_with(**PROD_ENV), use_redis(CountingRedis()):
    saved = github_client.GITHUB_TOKEN
    github_client.GITHUB_TOKEN = ""
    try:
        no_auth = "Authorization" not in github_client._headers()
    finally:
        github_client.GITHUB_TOKEN = saved
    check("empty_token_no_auth_header", no_auth)

# ── AI degradation + retained model ───────────────────────────────────────────

ai._client, ai._client_checked = None, True
out = asyncio.run(ai.generate_repo_report("x"))
check("ai_unconfigured_generic", out == ai.AI_FAILURE_MESSAGE, out[:60])


class BoomClient:
    class chat:
        class completions:
            @staticmethod
            def create(**kw):
                raise RuntimeError("groq exploded secret-token-xyz")


ai._client, ai._client_checked = BoomClient(), True
out = asyncio.run(ai.generate_repo_report("x"))
check("ai_failure_generic_no_leak",
      out == ai.AI_FAILURE_MESSAGE and "secret" not in out, out[:60])
ai._client, ai._client_checked = None, False

if not (BACKEND / ".env").exists():
    check("ai_default_model_is_gpt_oss_20b", ai.MODEL == "openai/gpt-oss-20b", ai.MODEL)
else:
    print("SKIP ai_default_model_is_gpt_oss_20b (.env overrides GROQ_MODEL locally)")

# ── Secret redaction in logs ──────────────────────────────────────────────────

SENTINELS = {
    "GROQ_API_KEY": "groq-sentinel-key-abcdef",
    "GITHUB_TOKEN": "gh-sentinel-token-abcdef",
    "UPSTASH_REDIS_REST_TOKEN": "upstash-sentinel-abcdef",
}
with env_with(**SENTINELS):
    check("redact_exact_secret_values",
          all(s not in main._redact_secrets(f"leak {s} leak") for s in SENTINELS.values()))
    check("redact_bearer_and_kv_patterns",
          "xyzzy-secret" not in main._redact_secrets("Authorization: Bearer xyzzy-secret")
          and "abc123" not in main._redact_secrets("token=abc123"))

    filt = main._SecretRedactingFilter()
    try:
        raise RuntimeError(
            "Bearer groq-sentinel-key-abcdef Authorization: Bearer xyzzy "
            "token=upstash-sentinel-abcdef"
        )
    except RuntimeError:
        record = logging.LogRecord(
            "repo_analyzer", logging.ERROR, __file__, 1,
            "failed %s", ("groq-sentinel-key-abcdef",), sys.exc_info(),
        )
    filt.filter(record)
    formatted = logging.Formatter("%(message)s\n%(exc_text)s").format(record)
    leaked = [s for s in list(SENTINELS.values()) + ["xyzzy"] if s in formatted]
    check("traceback_redacted_in_formatted_log", not leaked and "***" in formatted,
          f"leaked={leaked}")

# Integration: endpoint failure logs (prod 503 path) must not contain secrets.
stream = io.StringIO()
capture = logging.StreamHandler(stream)
capture.setLevel(logging.DEBUG)
capture.addFilter(main._SecretRedactingFilter())
repo_logger = logging.getLogger("repo_analyzer")
repo_logger.addHandler(capture)
try:
    with env_with(**PROD_ENV, **SENTINELS), use_redis(RaisingRedis()):
        r = client().post("/analyze", json=URL)
    logs = stream.getvalue()
    leaked = [s for s in list(SENTINELS.values()) + ["sentinel-abc123"]
              if s in logs]
    check("integration_logs_redacted_and_503", r.status_code == 503 and not leaked,
          f"status={r.status_code} leaked={leaked}")
finally:
    repo_logger.removeHandler(capture)

# ── Health shape (additive booleans only) ─────────────────────────────────────

with env_with(**PROD_ENV):
    j = client().get("/health").json()
    cfg = j.get("config", {})
    check("health_shape", j.get("status") == "ok"
          and {"redis", "groq", "github", "production", "rate_limit_fail_open"} <= set(cfg)
          and all(isinstance(v, bool) for v in cfg.values()), str(cfg))

# ── CORS allowlist ────────────────────────────────────────────────────────────

LOCAL = "http://localhost:5173"
NETLIFY = "https://github-repoanalyzer.netlify.app"
EVIL = "https://evil.example.com"
ACAO = "access-control-allow-origin"


def preflight(c, origin):
    return c.options(
        "/analyze",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


check("cors_allowlist_parsed_from_env",
      main.ALLOWED_ORIGINS == [LOCAL, NETLIFY], main.ALLOWED_ORIGINS)

with env_with(ALLOWED_ORIGINS="  http://a.example , ,https://b.example ,"):
    check("cors_parse_strips_whitespace_and_empties",
          main._allowed_origins() == ["http://a.example", "https://b.example"],
          main._allowed_origins())
with env_with(ALLOWED_ORIGINS=None):
    check("cors_missing_env_empty_allowlist", main._allowed_origins() == [])

with env_with(**PROD_ENV), use_redis(CountingRedis()):
    c = client()
    r = preflight(c, LOCAL)
    check("cors_preflight_localhost_200", r.status_code == 200, r.status_code)
    check("cors_preflight_localhost_origin_echoed", r.headers.get(ACAO) == LOCAL,
          r.headers.get(ACAO))
    check("cors_preflight_methods_restricted",
          "POST" in r.headers.get("access-control-allow-methods", "")
          and "DELETE" not in r.headers.get("access-control-allow-methods", ""),
          r.headers.get("access-control-allow-methods"))
    check("cors_preflight_headers_restricted",
          "content-type" in r.headers.get("access-control-allow-headers", "").lower()
          and "authorization" not in r.headers.get("access-control-allow-headers", "").lower(),
          r.headers.get("access-control-allow-headers"))
    check("cors_credentials_not_allowed",
          r.headers.get("access-control-allow-credentials") is None)

    r = preflight(c, NETLIFY)
    check("cors_preflight_netlify_200", r.status_code == 200
          and r.headers.get(ACAO) == NETLIFY, r.status_code)

    r = preflight(c, EVIL)
    check("cors_preflight_untrusted_denied", r.status_code == 400
          and r.headers.get(ACAO) is None, f"{r.status_code} acao={r.headers.get(ACAO)}")

    # Simple (non-preflight) requests: allowed origins get ACAO, others don't.
    r = c.get("/health", headers={"Origin": LOCAL})
    check("cors_simple_localhost_allowed", r.headers.get(ACAO) == LOCAL,
          r.headers.get(ACAO))
    r = c.get("/health", headers={"Origin": EVIL})
    check("cors_simple_untrusted_no_permission", r.headers.get(ACAO) is None,
          r.headers.get(ACAO))
    check("cors_simple_untrusted_still_served", r.status_code == 200, r.status_code)

# Error responses must carry CORS headers for allowed origins (429/502/503/500).
with env_with(**PROD_ENV), use_redis(FullRedis()):
    r = client().post("/analyze", json=URL, headers={"Origin": LOCAL})
    check("cors_429_has_allow_origin", r.status_code == 429
          and r.headers.get(ACAO) == LOCAL, f"{r.status_code} {r.headers.get(ACAO)}")


async def meta_502(owner, repo):
    raise HTTPException(
        status_code=502, detail="GitHub API is unavailable. Please try again later."
    )


with env_with(**PROD_ENV), use_redis(CountingRedis()), \
     mock.patch.object(main, "get_repo_metadata", meta_502):
    r = client().post("/analyze", json=URL, headers={"Origin": NETLIFY})
    check("cors_502_has_allow_origin", r.status_code == 502
          and r.headers.get(ACAO) == NETLIFY, f"{r.status_code} {r.headers.get(ACAO)}")

with env_with(**PROD_ENV), use_redis(RaisingRedis()):
    r = client().post("/analyze", json=URL, headers={"Origin": LOCAL})
    check("cors_503_has_allow_origin", r.status_code == 503
          and r.headers.get(ACAO) == LOCAL, f"{r.status_code} {r.headers.get(ACAO)}")


def boom_analyze(contents, texts):
    raise RuntimeError("kaboom")


with env_with(**PROD_ENV), use_redis(CountingRedis()), mocked_upstream(), \
     mock.patch.object(main, "analyze_repo", boom_analyze):
    r = client().post("/analyze", json=URL, headers={"Origin": LOCAL})
    check("cors_500_has_allow_origin", r.status_code == 500
          and r.headers.get(ACAO) == LOCAL
          and r.json().get("detail") == "Internal server error.",
          f"{r.status_code} {r.headers.get(ACAO)} {r.text[:120]}")
    r = client().post("/analyze", json=URL, headers={"Origin": EVIL})
    check("cors_500_untrusted_no_allow_origin", r.status_code == 500
          and r.headers.get(ACAO) is None, f"{r.status_code} {r.headers.get(ACAO)}")

# Missing ALLOWED_ORIGINS (fresh interpreter, var removed) must not permit
# arbitrary origins. (Relies on backend/.env not defining ALLOWED_ORIGINS.)
_missing_env_code = (
    "import main\n"
    "from fastapi.testclient import TestClient\n"
    "assert main.ALLOWED_ORIGINS == [], main.ALLOWED_ORIGINS\n"
    "c = TestClient(main.app, raise_server_exceptions=False)\n"
    "r = c.options('/analyze', headers={'Origin': 'http://localhost:5173',"
    " 'Access-Control-Request-Method': 'POST'})"
    "\nassert 'access-control-allow-origin' not in r.headers, dict(r.headers)\n"
    "r = c.get('/health', headers={'Origin': 'https://github-repoanalyzer.netlify.app'})"
    "\nassert 'access-control-allow-origin' not in r.headers, dict(r.headers)\n"
    "print('MISSING_ENV_OK')\n"
)
_clean_env = {k: v for k, v in os.environ.items() if k != "ALLOWED_ORIGINS"}
_proc = subprocess.run(
    [sys.executable, "-c", _missing_env_code],
    cwd=str(BACKEND), env=_clean_env, capture_output=True, text=True, timeout=120,
)
check("cors_missing_env_no_wildcard_subprocess",
      _proc.returncode == 0 and "MISSING_ENV_OK" in _proc.stdout,
      (_proc.stdout + _proc.stderr)[-300:])

# ── Summary ───────────────────────────────────────────────────────────────────

fails = [n for n, ok in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(fails)}/{len(RESULTS)} passed")
if fails:
    print("FAILED:", fails)
    sys.exit(1)
print("ALL TESTS PASSED")
