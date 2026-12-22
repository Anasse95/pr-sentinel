"""Shared test setup.

Tests must never reach a real LLM: any model request outside `TestModel`/`FunctionModel`
raises immediately instead of costing money or leaking data.
"""

from pydantic_ai import models

models.ALLOW_MODEL_REQUESTS = False
