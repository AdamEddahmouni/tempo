"""Interfaces package - the only cross-workstream coupling points."""

from app.interfaces.engine import DealIntelligenceEngine
from app.interfaces.llm import LLMClient, LLMError, LLMRequest, LLMResponse, LLMRole

__all__ = [
    "DealIntelligenceEngine",
    "LLMClient",
    "LLMError",
    "LLMRequest",
    "LLMResponse",
    "LLMRole",
]
