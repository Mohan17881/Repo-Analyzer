import logging
import os

import httpx
from typing import Optional

from fastapi import HTTPException
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("repo_analyzer.github_client")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
BASE_URL = "https://api.github.com"
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "__pycache__", ".venv", "venv"}
MAX_ITEMS = 200
# Per-request budget. Total crawl time is still bounded by MAX_ITEMS; keep
# individual calls well under typical serverless function limits.
TIMEOUT = 10.0

GITHUB_UNAVAILABLE = "GitHub API is unavailable. Please try again later."


def _headers() -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    # Sending "Authorization: Bearer " with an empty token makes httpx raise
    # LocalProtocolError and GitHub reject otherwise-public requests.
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


async def get_repo_metadata(owner: str, repo: str) -> Optional[dict]:
    """Fetch basic metadata for a GitHub repo.

    Returns None only for a genuine GitHub 404 (callers map that to HTTP 404).
    Any other upstream failure (network, 401 invalid token, 403 rate limit,
    5xx) is logged with a traceback/status and raised as a safe HTTP 502.
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.get(url, headers=_headers())
    except httpx.HTTPError:
        logger.exception("github_metadata_request_failed repo=%s/%s", owner, repo)
        raise HTTPException(status_code=502, detail=GITHUB_UNAVAILABLE) from None

    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        # Status code only: never log headers/tokens or the response body.
        logger.error(
            "github_metadata_http_error repo=%s/%s status=%s",
            owner,
            repo,
            resp.status_code,
        )
        raise HTTPException(status_code=502, detail=GITHUB_UNAVAILABLE)

    data = resp.json()
    return {
        "name": data.get("name"),
        "full_name": data.get("full_name"),
        "description": data.get("description"),
        "stars": data.get("stargazers_count", 0),
        "forks": data.get("forks_count", 0),
        "language": data.get("language"),
        "html_url": data.get("html_url"),
        "private": data.get("private", False),
        "default_branch": data.get("default_branch", "main"),
    }


async def get_repo_contents_recursive(owner: str, repo: str) -> list[dict]:
    """
    Recursively crawl GitHub repo contents.
    Skips heavy dirs. Collects up to MAX_ITEMS items.
    """
    collected: list[dict] = []
    queue: list[str] = [""]  # start from root

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        while queue and len(collected) < MAX_ITEMS:
            path = queue.pop(0)
            url = f"{BASE_URL}/repos/{owner}/{repo}/contents/{path}".rstrip("/")

            try:
                resp = await client.get(url, headers=_headers())
                if resp.status_code != 200:
                    logger.warning(
                        "github_contents_http_error repo=%s/%s path=%s status=%s",
                        owner,
                        repo,
                        path or "/",
                        resp.status_code,
                    )
                    continue
                items = resp.json()
                if not isinstance(items, list):
                    continue
            except (httpx.TimeoutException, httpx.HTTPError):
                logger.warning(
                    "github_contents_request_failed repo=%s/%s path=%s",
                    owner,
                    repo,
                    path or "/",
                    exc_info=True,
                )
                continue

            for item in items:
                if len(collected) >= MAX_ITEMS:
                    break
                item_name = item.get("name", "")
                item_type = item.get("type", "")
                item_path = item.get("path", "")

                # Skip known heavy/irrelevant directories
                if item_name in SKIP_DIRS:
                    continue

                collected.append({
                    "type": item_type,
                    "name": item_name,
                    "path": item_path,
                    "size": item.get("size", 0),
                    "download_url": item.get("download_url"),
                })

                if item_type == "dir":
                    queue.append(item_path)

    logger.info(
        "github_contents_complete repo=%s/%s count=%s", owner, repo, len(collected)
    )
    return collected


async def get_raw_file(download_url: str) -> Optional[str]:
    """Fetch raw file content, limited to 15000 chars."""
    if not download_url:
        return None
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.get(download_url, headers=_headers())
            if resp.status_code != 200:
                logger.warning(
                    "github_raw_file_http_error status=%s", resp.status_code
                )
                return None
            return resp.text[:15000]
    except (httpx.TimeoutException, httpx.HTTPError):
        logger.warning("github_raw_file_request_failed", exc_info=True)
        return None
