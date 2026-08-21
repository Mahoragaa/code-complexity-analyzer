"""
providers/base.py
-----------------
Abstract base class that every AI provider must implement.

Also defines provider-agnostic exceptions used by the Lambda handler so that
it does not need to import provider-specific error classes directly.
"""

from abc import ABC, abstractmethod


# ---------------------------------------------------------------------------
# Provider-agnostic exceptions
# ---------------------------------------------------------------------------

class ProviderError(Exception):
    """Raised when an AI provider API call fails for any reason."""


class MalformedResponseError(ProviderError):
    """Raised when a provider returns a response that cannot be parsed."""


# ---------------------------------------------------------------------------
# Abstract provider
# ---------------------------------------------------------------------------

class AnalyzerProvider(ABC):
    """All AI analysis providers must subclass this."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable identifier, e.g. 'groq-llama-3.3-70b'."""

    @abstractmethod
    def analyze(self, code: str, language: str) -> dict:
        """
        Analyze code and return a structured result dict.

        Args:
            code:     Validated source code string.
            language: Language key ('java', 'python', 'javascript', 'cpp').

        Returns:
            Dict with keys: original_time_complexity, original_space_complexity,
            bottleneck_explanation, optimized_code, new_time_complexity,
            new_space_complexity, optimization_summary.

        Raises:
            ProviderError:          On API failure.
            MalformedResponseError: On unparseable response.
        """
