"""
providers/openai_provider.py
----------------------------
OpenAI GPT-4o-mini provider -- wraps openai_client.analyze().
"""

import sys
import os

# Allow importing sibling modules from the lambda/ parent directory
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from providers.base import AnalyzerProvider, MalformedResponseError, ProviderError
from openai_client import OpenAIError, MalformedResponseError as _OpenAIMalformed
from openai_client import analyze as _openai_analyze


class OpenAIProvider(AnalyzerProvider):
    """OpenAI provider using gpt-4o-mini."""

    @property
    def name(self) -> str:
        return "openai-gpt-4o-mini"

    def analyze(self, code: str, language: str) -> dict:
        try:
            return _openai_analyze(code, language)
        except _OpenAIMalformed as exc:
            raise MalformedResponseError(str(exc)) from exc
        except OpenAIError as exc:
            raise ProviderError(str(exc)) from exc


__all__ = ["OpenAIProvider", "ProviderError", "MalformedResponseError"]
