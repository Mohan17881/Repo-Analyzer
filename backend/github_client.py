import os
import httpx
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
BASE_URL = "https://api.github.com"
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "__pycache__", ".venv", "venv"}
MAX_ITEMS = 200
TIMEOUT = 20.0


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def get_repo_metadata(owner: str, repo: str) -> Optional[dict]:
    """Fetch basic metadata for a GitHub repo."""
    url = f"{BASE_URL}/repos/{owner}/{repo}"
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(url, headers=_headers())
        if resp.status_code != 200:
            return None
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
                    continue
                items = resp.json()
                if not isinstance(items, list):
                    continue
            except (httpx.TimeoutException, httpx.HTTPError):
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

    return collected


async def get_raw_file(download_url: str) -> Optional[str]:
    """Fetch raw file content, limited to 15000 chars."""
    if not download_url:
        return None
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.get(download_url, headers=_headers())
            if resp.status_code != 200:
                return None
            return resp.text[:15000]
    except (httpx.TimeoutException, httpx.HTTPError):
        return None
