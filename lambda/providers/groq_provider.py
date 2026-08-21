"""
providers/groq_provider.py
--------------------------
Groq / Llama 3.3 70B provider — wraps groq_client.analyze().
"""

import sys
import os

# Allow importing sibling modules from the lambda/ parent directory
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from providers.base import AnalyzerProvider, MalformedResponseError, ProviderError
from groq_client import GroqError, MalformedResponseError as _GroqMalformed
from groq_client import analyze as _groq_analyze


class GroqProvider(AnalyzerProvider):
    """Groq API provider using llama-3.3-70b-versatile."""

    @property
    def name(self) -> str:
        return os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

    def analyze(self, code: str, language: str) -> dict:
        try:
            return _groq_analyze(code, language)
        except _GroqMalformed as exc:
            raise MalformedResponseError(str(exc)) from exc
        except GroqError as exc:
            raise ProviderError(str(exc)) from exc


__all__ = ["GroqProvider", "ProviderError", "MalformedResponseError"]

