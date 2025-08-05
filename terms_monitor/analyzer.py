"""Document analyzer using Google's Gemini API.

AIDEV-NOTE: This module analyzes T&C documents using Gemini.
- Uses Jinja2 templates for maintainable prompts
- Structured JSON output for consistent evaluation
- Handles large documents without truncation
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from google import genai
from jinja2 import Environment, FileSystemLoader

from .models import Evaluation, EvaluationCriteria, EvaluationReasoning


class DocumentAnalyzer:
    """Analyzes documents using Gemini API."""

    def __init__(self, api_key: str, template_dir: Path = Path("templates")):
        """Initialize the document analyzer.

        Args:
            api_key: Gemini API key
            template_dir: Directory containing Jinja2 templates
        """
        self.client = genai.Client(api_key=api_key)
        self.logger = logging.getLogger(__name__)

        # Set up Jinja2 environment
        self.template_env = Environment(
            loader=FileSystemLoader(template_dir),
            trim_blocks=True,
            lstrip_blocks=True,
        )

        # Default evaluation criteria
        self.default_criteria = [
            {
                "key": "data_privacy",
                "name": "Data Privacy",
                "description": "How well does it protect user data? Consider encryption, third-party sharing, data minimization, and user control.",
            },
            {
                "key": "user_consent",
                "name": "User Consent",
                "description": "How clear and fair is the consent mechanism? Look for opt-in/opt-out options, granular controls, and clarity of consent requests.",
            },
            {
                "key": "transparency",
                "name": "Transparency",
                "description": "How transparent is it about data usage? Check for clear explanations of data processing, purposes, and third-party involvement.",
            },
            {
                "key": "data_retention",
                "name": "Data Retention",
                "description": "How reasonable are the data retention policies? Look for specific timeframes, deletion policies, and user control over data lifespan.",
            },
            {
                "key": "copyright_compliance",
                "name": "Copyright & IP Compliance",
                "description": "How does it handle user-generated content and intellectual property rights? Consider ownership, licensing, and usage rights.",
            },
        ]

    async def analyze(
        self,
        content: str,
        tool_name: str,
        url: str,
        custom_criteria: Optional[List[Dict]] = None,
    ) -> Evaluation:
        """Analyze document without truncation.

        Args:
            content: Document content to analyze
            tool_name: Name of the tool being evaluated
            url: URL of the document
            custom_criteria: Optional custom evaluation criteria

        Returns:
            Complete evaluation result

        Raises:
            Exception: If analysis fails
        """
        criteria = custom_criteria or self.default_criteria

        # Build prompt using Jinja2 template
        prompt = self._build_evaluation_prompt(content, criteria)

        self.logger.info(f"Analyzing {tool_name} document ({len(content)} chars)")

        try:
            # Generate content with structured output
            response = await self.client.aio.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,  # Low temperature for consistent evaluation
                    max_output_tokens=8192,  # Ensure we get complete analysis
                ),
            )

            # Parse structured response
            result = json.loads(response.text)
            return self._parse_evaluation(result, tool_name, url, len(content))

        except Exception as e:
            self.logger.error(f"Error analyzing {tool_name}: {e}")
            raise

    def _build_evaluation_prompt(self, content: str, criteria: List[Dict]) -> str:
        """Build evaluation prompt using Jinja2 template.

        Args:
            content: Document content
            criteria: Evaluation criteria

        Returns:
            Formatted prompt
        """
        template = self.template_env.get_template("evaluation_prompt.j2")
        return template.render(
            content=content, criteria=criteria, document_length=len(content)
        )

    def _parse_evaluation(
        self, result: Dict, tool_name: str, url: str, doc_length: int
    ) -> Evaluation:
        """Parse JSON response into Evaluation model.

        Args:
            result: JSON response from Gemini
            tool_name: Name of the tool
            url: Document URL
            doc_length: Length of the document

        Returns:
            Parsed evaluation

        AIDEV-NOTE: Handles potential missing fields gracefully
        """
        # Calculate overall score
        scores = result["scores"]
        overall_score = sum(scores.values()) / len(scores)

        # Create evaluation object
        return Evaluation(
            tool_name=tool_name,
            url=url,
            timestamp=datetime.now(),
            overall_score=round(overall_score, 2),
            criteria_scores=EvaluationCriteria(**scores),
            reasoning=EvaluationReasoning(**result["reasoning"]),
            summary=result["summary"],
            key_concerns=result.get("key_concerns", []),
            positive_aspects=result.get("positive_aspects", []),
            document_length=doc_length,
        )

    async def analyze_with_retry(
        self,
        content: str,
        tool_name: str,
        url: str,
        max_retries: int = 3,
        custom_criteria: Optional[List[Dict]] = None,
    ) -> Evaluation:
        """Analyze document with retry logic.

        Args:
            content: Document content
            tool_name: Tool name
            url: Document URL
            max_retries: Maximum number of retries
            custom_criteria: Optional custom criteria

        Returns:
            Evaluation result

        Raises:
            Exception: If all retries fail
        """
        last_error = None
        for attempt in range(max_retries):
            try:
                return await self.analyze(content, tool_name, url, custom_criteria)
            except Exception as e:
                last_error = e
                self.logger.warning(
                    f"Attempt {attempt + 1} failed for {tool_name}: {e}"
                )
                if attempt < max_retries - 1:
                    # Wait before retry
                    import asyncio

                    await asyncio.sleep(2**attempt)  # Exponential backoff

        raise Exception(f"All retries failed for {tool_name}: {last_error}")