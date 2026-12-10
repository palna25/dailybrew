"""Single place where we talk to the LLM provider (Gemini).

call_llm returns (answer_text, input_tokens, output_tokens) using the token
usage the API reports. Nothing here is estimated.
"""
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def call_llm(system, user, model=None):
    """Return (answer_text, input_tokens, output_tokens).

    model: pass GEMINI_MODEL_SMALL or GEMINI_MODEL_BIG; defaults to the big one.

    Note: some Gemini models "think" before answering. Those thinking tokens
    are billed as output, so we add them to output tokens to keep cost honest.

    Caveat: the retry sleeps below happen inside this function, so they count
    toward whoever times the call. measure.py should account for that.
    """
    model = model or os.environ["GEMINI_MODEL_BIG"]
    config = types.GenerateContentConfig(system_instruction=system, temperature=0.2)

    last_error = None
    for attempt in range(4):
        try:
            resp = _get_client().models.generate_content(
                model=model, contents=user, config=config
            )
            usage = resp.usage_metadata
            tok_in = usage.prompt_token_count or 0
            tok_out = (usage.candidates_token_count or 0) + (
                getattr(usage, "thoughts_token_count", 0) or 0
            )
            return (resp.text or ""), tok_in, tok_out
        except Exception as e:  # free tier rate limits (429) are common
            last_error = e
            time.sleep(5 * (2**attempt))
    raise last_error
