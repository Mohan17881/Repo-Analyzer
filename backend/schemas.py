from pydantic import BaseModel, HttpUrl
from typing import Optional, Any


class AnalyzeRequest(BaseModel):
    url: HttpUrl


class RepoMeta(BaseModel):
    name: Optional[str] = None
    full_name: Optional[str] = None
    description: Optional[str] = None
    stars: int = 0
    forks: int = 0
    language: Optional[str] = None
    html_url: Optional[str] = None
    private: bool = False
    default_branch: Optional[str] = None


class DetectedStack(BaseModel):
    languages: list[str] = []
    frameworks: list[str] = []
    manifests: list[str] = []
    package_manager: Optional[str] = None


class ContentItem(BaseModel):
    type: str
    name: str
    path: str
    size: int = 0
    download_url: Optional[str] = None


class AnalyzeResponse(BaseModel):
    remaining_requests: int
    rate_limit: int
    repo: RepoMeta
    detected: DetectedStack
    folder_structure: list[str]
    run_locally: list[str]
    notes: list[str]
    ai_report: str
    contents: list[ContentItem]


class HealthResponse(BaseModel):
    status: str


class RateLimitError(BaseModel):
    detail: str
    retry_after_seconds: int
