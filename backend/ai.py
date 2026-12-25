import os
import asyncio
import logging
from typing import Optional

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("repo_analyzer.ai")

# llama-3.1-8b-instant was retired by Groq (model_not_found); gpt-oss-20b is
# the current small/fast replacement. Override with GROQ_MODEL if needed.
MODEL = os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b"

_client: Optional[OpenAI] = None
_client_checked = False


def _get_client() -> Optional[OpenAI]:
    """
    Build the client lazily. Constructing OpenAI() at import time raises when
    no API key is set, which would take down the whole app (including docs).
    Returns None when unconfigured so callers can degrade gracefully.
    """
    global _client, _client_checked
    if _client_checked:
        return _client
    _client_checked = True

    api_key = os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("groq_not_configured missing=GROQ_API_KEY ai_report=disabled")
        return None
    try:
        # Explicit timeout/retries: the SDK defaults (600s, 2 retries) can
        # outlive a serverless function's maximum duration.
        _client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
            timeout=25.0,
            max_retries=1,
        )
        logger.info("groq_client_initialized model=%s", MODEL)
    except Exception:
        logger.exception("groq_client_init_failed model=%s", MODEL)
        _client = None
    return _client


SYSTEM_PROMPT = (
    "You are a codebase analyzer. When given a GitHub repository's metadata, "
    "detected tech stack, folder structure, and key file contents, you produce a "
    "structured, insightful analysis report. Your report should include:\n"
    "1. A brief project overview.\n"
    "2. Tech stack summary with purpose of each technology.\n"
    "3. Project architecture & folder structure highlights.\n"
    "4. Notable patterns, best practices, or potential issues observed.\n"
    "5. Suggestions for improvement or next steps.\n"
    "Be concise, technical, and developer-friendly. Use markdown formatting."
)

AI_FAILURE_MESSAGE = "AI report generation failed. Please try again later."


async def generate_repo_report(prompt: str) -> str:
    """
    Generate a codebase analysis report using Groq (via OpenAI-compatible SDK).
    Runs the synchronous OpenAI client in a thread pool to avoid blocking.
    Returns the AI report text, or a generic failure message (the real error
    is logged server-side with a traceback, never returned to clients).
    """
    client = _get_client()
    if client is None:
        return AI_FAILURE_MESSAGE

    def _call() -> str:
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=2048,
            )
            return response.choices[0].message.content or "No report generated."
        except Exception:
            logger.exception("groq_report_generation_failed model=%s", MODEL)
            return AI_FAILURE_MESSAGE

    return await asyncio.to_thread(_call)
