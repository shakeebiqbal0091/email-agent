"""
Shared Claude API client with exponential backoff on rate limits.

All AI modules import from here — single point of control for model,
retry logic, and error handling.
"""

import json
import os
import time
from loguru import logger
import anthropic

# Singleton client — reuse across calls
_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    """Return (or create) the Anthropic client."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    return _client


def call_claude(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 1000,
    retries: int = 3,
) -> str:
    """
    Call Claude API with exponential backoff on 429 rate limit errors.

    Args:
        system_prompt: Sets the role/context for Claude.
        user_prompt: The actual task/question.
        max_tokens: Max response length (1000 for classification, 1500 for replies).
        retries: Number of retry attempts on rate limit.

    Returns:
        Raw text response from Claude.

    Raises:
        RuntimeError: If all retries fail. Caller must handle and mark email as failed.
    """
    client = get_client()

    for attempt in range(retries):
        try:
            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return response.content[0].text

        except anthropic.RateLimitError:
            wait = 2 ** attempt  # 1s, 2s, 4s
            logger.warning(f"Rate limited by Claude API. Retrying in {wait}s (attempt {attempt + 1}/{retries})")
            time.sleep(wait)

        except anthropic.APIError as e:
            logger.error(f"Claude API error on attempt {attempt + 1}: {e}")
            if attempt == retries - 1:
                raise RuntimeError(f"Claude API failed after {retries} attempts: {e}")
            time.sleep(2 ** attempt)

    raise RuntimeError("Claude API: all retries exhausted")


def call_claude_json(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 1000,
) -> dict:
    """
    Call Claude and parse the response as JSON.

    Strips markdown code fences if present (Claude sometimes wraps JSON in ```json).
    Raises ValueError if response is not valid JSON.
    """
    raw = call_claude(system_prompt, user_prompt, max_tokens)

    # Strip ```json ... ``` fences if present
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1])  # drop first and last fence lines

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.error(f"Claude returned invalid JSON: {raw[:500]}")
        raise ValueError(f"Claude response was not valid JSON: {e}")
