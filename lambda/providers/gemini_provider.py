"""
providers/gemini_provider.py
----------------------------
Google Gemini 2.0 Flash Lite provider -- wraps gemini_client.analyze().
"""

import sys
import os

# Allow importing sibling modules from the lambda/ parent directory
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from providers.base import AnalyzerProvider, MalformedResponseError, ProviderError
from gemini_client import GeminiError, MalformedResponseError as _GeminiMalformed
from gemini_client import analyze as _gemini_analyze


class GeminiProvider(AnalyzerProvider):
    """Google Gemini provider using gemini-2.0-flash-lite."""

    @property
    def name(self) -> str:
        model = os.environ.get("GEMINI_MODEL", "gemini-3.1-pro-preview")
        return f"gemini/{model}"

    def analyze(self, code: str, language: str) -> dict:
        try:
            return _gemini_analyze(code, language)
        except _GeminiMalformed as exc:
            raise MalformedResponseError(str(exc)) from exc
        except GeminiError as exc:
            raise ProviderError(str(exc)) from exc


__all__ = ["GeminiProvider", "ProviderError", "MalformedResponseError"]
