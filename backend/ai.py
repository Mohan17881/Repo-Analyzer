import os
import asyncio
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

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


async def generate_repo_report(prompt: str) -> str:
    """
    Generate a codebase analysis report using Groq (via OpenAI-compatible SDK).
    Runs the synchronous OpenAI client in a thread pool to avoid blocking.
    Returns the AI report text.
    """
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
        except Exception as e:
            return f"AI report generation failed: {str(e)}"

    return await asyncio.to_thread(_call)
