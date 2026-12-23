import json
import os
import time

from google import genai
from google.genai import types

# Copy the current model name from https://ai.google.dev/gemini-api/docs/quickstart
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

_client = None


def ask_json(prompt: str) -> dict:
    """Send a prompt to Gemini and return its answer as a Python dict."""
    global _client
    if _client is None:
        _client = genai.Client()  # reads GEMINI_API_KEY from the environment
    for attempt in range(3):
        try:
            response = _client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                ),
            )
            return json.loads(response.text)
        except Exception as e:  # rate limit or a bad reply: wait and retry
            print(f"  retrying after error: {e}")
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Gemini failed 3 times in a row")
