"""
providers/__init__.py
---------------------
AI provider registry.

To add a new provider:
  1. Create providers/my_provider.py implementing AnalyzerProvider.
  2. Import it below and add to REGISTRY.
  3. Set ACTIVE_PROVIDER env var to the registry key.

Currently available : groq, gemini, openai
"""

import logging
import os

from providers.base import AnalyzerProvider
from providers.groq_provider import GroqProvider
from providers.gemini_provider import GeminiProvider
from providers.openai_provider import OpenAIProvider

logger = logging.getLogger(__name__)

# ── Registry ──────────────────────────────────────────────────────────────────
# Maps string keys → provider classes. Add future providers here.

REGISTRY: dict[str, type[AnalyzerProvider]] = {
    "groq":   GroqProvider,
    "gemini": GeminiProvider,
    "openai": OpenAIProvider,
}

_DEFAULT = "groq"


def get_provider() -> AnalyzerProvider:
    """
    Return the configured provider instance.

    Reads the ACTIVE_PROVIDER env var (default: 'groq').
    Falls back to the default if the configured name is unknown.
    """
    name = os.environ.get("ACTIVE_PROVIDER", _DEFAULT).lower().strip()
    cls = REGISTRY.get(name)
    if cls is None:
        logger.warning("Unknown provider '%s' — falling back to '%s'.", name, _DEFAULT)
        cls = REGISTRY[_DEFAULT]
    instance = cls()
    logger.debug("Using provider: %s", instance.name)
    return instance


__all__ = ["get_provider", "AnalyzerProvider", "REGISTRY"]
