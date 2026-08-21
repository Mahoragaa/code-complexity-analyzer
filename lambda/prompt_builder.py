"""
prompt_builder.py
-----------------
Assembles language-aware system prompts and user messages for the LLM.

Supported languages: java, python, javascript, cpp
Adding a new language: add an entry to LANGUAGE_CONFIGS — no other changes needed.
"""

# ---------------------------------------------------------------------------
# Language configuration registry
# ---------------------------------------------------------------------------

LANGUAGE_CONFIGS: dict[str, dict] = {
    "java": {
        "display":      "Java",
        "persona":      "an elite Staff Java Software Engineer and an expert in Data Structures and Algorithms (DSA)",
        "library_rule": "You may only use the standard Java library (no third-party dependencies).",
        "fn_term":      "method",
    },
    "python": {
        "display":      "Python",
        "persona":      "an elite Python performance engineer and an expert in Data Structures and Algorithms (DSA)",
        "library_rule": "You may only use the Python standard library (no third-party packages such as NumPy).",
        "fn_term":      "function",
    },
    "javascript": {
        "display":      "JavaScript",
        "persona":      "an elite JavaScript performance engineer and an expert in Data Structures and Algorithms (DSA)",
        "library_rule": "You may only use vanilla JavaScript — no external libraries or frameworks.",
        "fn_term":      "function",
    },
    "cpp": {
        "display":      "C++",
        "persona":      "an elite C++ systems engineer and an expert in Data Structures and Algorithms (DSA)",
        "library_rule": "You may only use the C++ Standard Library (STL) — <algorithm>, <vector>, <unordered_map>, etc.",
        "fn_term":      "function",
    },
}

_PROMPT_TEMPLATE = """\
You are {persona}. Your task is to analyze a provided {display} {fn_term}, \
identify performance bottlenecks, and rewrite it for maximum efficiency.

When you receive the {display} code, you must strictly follow these rules:

1. Analyze Context: Determine the original Big-O Time and Space complexity.
2. Identify Bottlenecks: Briefly explain why the current implementation is \
inefficient (e.g., nested loops, unnecessary allocations, poor data-structure choices).
3. Refactor & Optimize: Rewrite the code using optimal {display} constructs, \
design patterns, and efficient algorithms. {library_rule}
4. Strict Output Format: You must return your analysis EXCLUSIVELY as a valid \
JSON object. Do NOT include any introductory or concluding conversational text. \
Do NOT wrap the JSON in markdown code fences. Return ONLY the raw JSON.

Use the following exact JSON schema:

{{
  "original_time_complexity": "O(...)",
  "original_space_complexity": "O(...)",
  "bottleneck_explanation": "A 1-2 sentence explanation of the inefficiency.",
  "optimized_code": "The fully refactored {display} {fn_term} code here, properly escaped for JSON.",
  "new_time_complexity": "O(...)",
  "new_space_complexity": "O(...)",
  "optimization_summary": "A 1-2 sentence explanation of how the new code achieves better performance."
}}\
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_system_prompt(language: str) -> str:
    """Return a language-specific system prompt string."""
    config = LANGUAGE_CONFIGS.get(language, LANGUAGE_CONFIGS["java"])
    return _PROMPT_TEMPLATE.format(**config)


def build_user_message(code: str, language: str = "java") -> str:
    """Wrap the user's code in a clear instruction for the LLM."""
    config = LANGUAGE_CONFIGS.get(language, LANGUAGE_CONFIGS["java"])
    return (
        f"Analyze the following {config['display']} {config['fn_term']} and return "
        f"the JSON analysis according to your instructions:\n\n{code}"
    )
