"""Data models for Terms and Conditions Monitor.

AIDEV-NOTE: These models are designed to work within Gemini API limitations:
- No arbitrary dictionary keys
- No union types (avoiding Optional where possible)
- No self-referencing models
- Using Lists instead of sets
- Simple, flat data structures
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class EvaluationCriteria(BaseModel):
    """Scores for each evaluation criterion (0-10 scale)."""

    data_privacy: float = Field(ge=0, le=10)
    user_consent: float = Field(ge=0, le=10)
    transparency: float = Field(ge=0, le=10)
    data_retention: float = Field(ge=0, le=10)
    copyright_compliance: float = Field(ge=0, le=10)


class EvaluationReasoning(BaseModel):
    """Detailed reasoning for each criterion score."""

    data_privacy: str
    user_consent: str
    transparency: str
    data_retention: str
    copyright_compliance: str


class Evaluation(BaseModel):
    """Complete evaluation result for a tool."""

    tool_name: str
    url: str
    timestamp: datetime
    overall_score: float = Field(ge=0, le=10)
    criteria_scores: EvaluationCriteria
    reasoning: EvaluationReasoning
    summary: str
    key_concerns: List[str]
    positive_aspects: List[str]
    document_length: int  # Track full document processing


class AITool(BaseModel):
    """Configuration for an AI tool to monitor."""

    name: str
    terms_url: str
    privacy_url: Optional[str] = None
    last_checked: Optional[datetime] = None


class ToolsConfig(BaseModel):
    """Configuration for tools to monitor."""

    tools: List[AITool]


class EvaluationWeights(BaseModel):
    """Weights for different evaluation criteria."""

    data_privacy: float = 1.5
    user_consent: float = 1.2
    transparency: float = 1.0
    data_retention: float = 1.0
    copyright_compliance: float = 1.0


class AnalyzerConfig(BaseModel):
    """Configuration for the document analyzer."""

    model: str = "gemini-2.0-flash"
    temperature: float = 0.1
    max_output_tokens: int = 8192


class FetcherConfig(BaseModel):
    """Configuration for the document fetcher."""

    cache_hours: int = 24
    timeout_seconds: int = 30


class AppConfig(BaseModel):
    """Complete application configuration."""

    tools: List[AITool]
    evaluation_criteria: EvaluationWeights = Field(default_factory=EvaluationWeights)
    analyzer: AnalyzerConfig = Field(default_factory=AnalyzerConfig)
    fetcher: FetcherConfig = Field(default_factory=FetcherConfig)