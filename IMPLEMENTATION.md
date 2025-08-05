# Implementation Plan for Terms and Conditions Monitor

## Overview
A Python-based tool that fetches, analyzes, and evaluates terms and conditions/privacy policies of AI tools using Google's Gemini API. The implementation focuses on simplicity, readability, and extensibility.

## Architecture

### Core Components

1. **Document Fetcher** (`fetcher.py`)
   - Retrieves HTML content from URLs
   - Converts HTML to clean text
   - Handles common patterns (modals, JavaScript-rendered content)
   - Caches fetched documents to avoid redundant requests
   - No content truncation - processes full documents

2. **Document Analyzer** (`analyzer.py`)
   - Uses Gemini to evaluate documents against criteria
   - Implements structured evaluation prompts with Jinja2 templates
   - Returns scores and detailed reasoning
   - Supports custom evaluation criteria
   - Processes complete documents without truncation

3. **Data Models** (`models.py`)
   - Pydantic models for type safety
   - Clear data structures for tools, evaluations, and scores
   - JSON serialization for storage
   - Simple, flat structures to avoid Gemini API limitations

4. **Prompt Templates** (`templates/`)
   - Jinja2 templates for all prompts
   - Maintainable and customizable evaluation criteria
   - Consistent formatting across different analysis types

5. **Main Application** (`main.py`)
   - Command-line interface
   - Orchestrates fetching and analysis
   - Handles configuration and output

## Implementation Details

### 1. Data Models
```python
# models.py
from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional

class EvaluationCriteria(BaseModel):
    """Scores for each evaluation criterion (0-10 scale)"""
    data_privacy: float = Field(ge=0, le=10)
    user_consent: float = Field(ge=0, le=10)
    transparency: float = Field(ge=0, le=10)
    data_retention: float = Field(ge=0, le=10)
    copyright_compliance: float = Field(ge=0, le=10)

class EvaluationReasoning(BaseModel):
    """Detailed reasoning for each criterion score"""
    data_privacy: str
    user_consent: str
    transparency: str
    data_retention: str
    copyright_compliance: str

class Evaluation(BaseModel):
    """Complete evaluation result for a tool"""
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
    """Configuration for an AI tool to monitor"""
    name: str
    terms_url: str
    privacy_url: Optional[str] = None
    last_checked: Optional[datetime] = None
```

### 2. Document Fetcher
```python
# fetcher.py
import httpx
from bs4 import BeautifulSoup
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
import logging

class DocumentFetcher:
    def __init__(self, cache_dir: Path = Path(".cache"), cache_hours: int = 24):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(exist_ok=True)
        self.cache_hours = cache_hours
        self.logger = logging.getLogger(__name__)

    async def fetch(self, url: str) -> str:
        """Fetch document content without truncation"""
        # Check cache first
        cache_path = self._get_cache_path(url)
        if self._is_cache_valid(cache_path):
            self.logger.info(f"Using cached content for {url}")
            return cache_path.read_text(encoding='utf-8')

        # Fetch fresh content
        self.logger.info(f"Fetching fresh content from {url}")
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(url, headers={
                'User-Agent': 'Mozilla/5.0 (Terms Monitor Bot)'
            })
            response.raise_for_status()

        # Extract and clean text - no truncation
        text = self._extract_text(response.text)
        self.logger.info(f"Extracted {len(text)} characters from {url}")

        # Cache the full result
        cache_path.write_text(text, encoding='utf-8')
        return text

    def _extract_text(self, html: str) -> str:
        """Extract clean text from HTML without truncation"""
        soup = BeautifulSoup(html, 'html.parser')

        # Remove script and style elements
        for script in soup(['script', 'style', 'meta', 'link']):
            script.decompose()

        # Get text and clean it
        text = soup.get_text(separator='\n', strip=True)

        # Clean up excessive whitespace
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return '\n'.join(lines)

    def _get_cache_path(self, url: str) -> Path:
        """Generate cache filename from URL"""
        url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return self.cache_dir / f"{url_hash}.txt"

    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cache file exists and is recent"""
        if not cache_path.exists():
            return False

        cache_time = datetime.fromtimestamp(cache_path.stat().st_mtime)
        return datetime.now() - cache_time < timedelta(hours=self.cache_hours)
```

### 3. Prompt Templates
```jinja2
# templates/evaluation_prompt.j2
Analyze this terms and conditions/privacy policy document and evaluate it based on these criteria:

{% for criterion in criteria %}
{{ loop.index }}. **{{ criterion.name }}** (0-10): {{ criterion.description }}
{% endfor %}

Provide:
- A score for each criterion (0-10, where 10 is best)
- Detailed reasoning for each score (at least 2-3 sentences)
- An overall score (average of all criteria)
- A comprehensive summary of the document's stance
- Key concerns that users should be aware of
- Positive aspects that protect users

IMPORTANT:
- Read and analyze the ENTIRE document, not just the beginning
- Be specific in your reasoning, citing actual clauses when relevant
- Consider the cumulative effect of all policies
- Focus on practical implications for users

Return your analysis as JSON with this exact structure:
{
    "scores": {
        {% for criterion in criteria %}
        "{{ criterion.key }}": <float>{% if not loop.last %},{% endif %}
        {% endfor %}
    },
    "reasoning": {
        {% for criterion in criteria %}
        "{{ criterion.key }}": "<detailed reasoning>"{% if not loop.last %},{% endif %}
        {% endfor %}
    },
    "summary": "<comprehensive summary>",
    "key_concerns": ["<concern1>", "<concern2>", ...],
    "positive_aspects": ["<positive1>", "<positive2>", ...]
}

Document to analyze ({{ document_length }} characters):
{{ content }}
```

### 4. Document Analyzer
```python
# analyzer.py
from google import genai
from typing import Dict, List
import json
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
import logging
from models import Evaluation, EvaluationCriteria, EvaluationReasoning
from datetime import datetime

class DocumentAnalyzer:
    def __init__(self, api_key: str, template_dir: Path = Path("templates")):
        self.client = genai.Client(api_key=api_key)
        self.logger = logging.getLogger(__name__)

        # Set up Jinja2 environment
        self.template_env = Environment(
            loader=FileSystemLoader(template_dir),
            trim_blocks=True,
            lstrip_blocks=True
        )

        # Default evaluation criteria
        self.default_criteria = [
            {
                "key": "data_privacy",
                "name": "Data Privacy",
                "description": "How well does it protect user data? Consider encryption, third-party sharing, data minimization, and user control."
            },
            {
                "key": "user_consent",
                "name": "User Consent",
                "description": "How clear and fair is the consent mechanism? Look for opt-in/opt-out options, granular controls, and clarity of consent requests."
            },
            {
                "key": "transparency",
                "name": "Transparency",
                "description": "How transparent is it about data usage? Check for clear explanations of data processing, purposes, and third-party involvement."
            },
            {
                "key": "data_retention",
                "name": "Data Retention",
                "description": "How reasonable are the data retention policies? Look for specific timeframes, deletion policies, and user control over data lifespan."
            },
            {
                "key": "copyright_compliance",
                "name": "Copyright & IP Compliance",
                "description": "How does it handle user-generated content and intellectual property rights? Consider ownership, licensing, and usage rights."
            }
        ]

    async def analyze(self, content: str, tool_name: str, url: str,
                     custom_criteria: List[Dict] = None) -> Evaluation:
        """Analyze document without truncation"""
        criteria = custom_criteria or self.default_criteria

        # Build prompt using Jinja2 template
        prompt = self._build_evaluation_prompt(content, criteria)

        self.logger.info(f"Analyzing {tool_name} document ({len(content)} chars)")

        try:
            # Generate content with structured output
            response = await self.client.aio.models.generate_content(
                model='gemini-2.0-flash',
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,  # Low temperature for consistent evaluation
                    max_output_tokens=8192,  # Ensure we get complete analysis
                )
            )

            # Parse structured response
            result = json.loads(response.text)
            return self._parse_evaluation(result, tool_name, url, len(content))

        except Exception as e:
            self.logger.error(f"Error analyzing {tool_name}: {e}")
            raise

    def _build_evaluation_prompt(self, content: str, criteria: List[Dict]) -> str:
        """Build evaluation prompt using Jinja2 template"""
        template = self.template_env.get_template('evaluation_prompt.j2')
        return template.render(
            content=content,
            criteria=criteria,
            document_length=len(content)
        )

    def _parse_evaluation(self, result: Dict, tool_name: str,
                         url: str, doc_length: int) -> Evaluation:
        """Parse JSON response into Evaluation model"""
        # Calculate overall score
        scores = result['scores']
        overall_score = sum(scores.values()) / len(scores)

        # Create evaluation object
        return Evaluation(
            tool_name=tool_name,
            url=url,
            timestamp=datetime.now(),
            overall_score=round(overall_score, 2),
            criteria_scores=EvaluationCriteria(**scores),
            reasoning=EvaluationReasoning(**result['reasoning']),
            summary=result['summary'],
            key_concerns=result.get('key_concerns', []),
            positive_aspects=result.get('positive_aspects', []),
            document_length=doc_length
        )
```

### 5. Main Application
```python
# main.py
import asyncio
from pathlib import Path
import json
from typing import List
import click

class TermsMonitor:
    def __init__(self, api_key: str):
        self.fetcher = DocumentFetcher()
        self.analyzer = DocumentAnalyzer(api_key)
        self.config_path = Path("tools_config.json")

    async def evaluate_tool(self, tool: AITool) -> Evaluation:
        # Fetch documents
        terms_content = await self.fetcher.fetch(tool.terms_url)

        # Analyze
        evaluation = await self.analyzer.analyze(terms_content, tool.name)

        # Save results
        self._save_evaluation(evaluation)

        return evaluation

    def generate_report(self, evaluations: List[Evaluation]) -> str:
        # Create a formatted report
        pass

@click.command()
@click.option('--tool', help='Specific tool to evaluate')
@click.option('--all', 'evaluate_all', is_flag=True, help='Evaluate all configured tools')
def main(tool: str, evaluate_all: bool):
    # CLI entry point
    pass
```

## Configuration

### Tool Configuration (`tools_config.json`)
```json
{
  "tools": [
    {
      "name": "OpenAI ChatGPT",
      "terms_url": "https://openai.com/policies/terms-of-use",
      "privacy_url": "https://openai.com/policies/privacy-policy"
    },
    {
      "name": "Anthropic Claude",
      "terms_url": "https://www.anthropic.com/legal/consumer-terms",
      "privacy_url": "https://www.anthropic.com/legal/privacy"
    },
    {
      "name": "Google Gemini",
      "terms_url": "https://ai.google.dev/gemini-api/terms",
      "privacy_url": "https://policies.google.com/privacy"
    }
  ],
  "evaluation_criteria": {
    "weights": {
      "data_privacy": 1.5,
      "user_consent": 1.2,
      "transparency": 1.0,
      "data_retention": 1.0,
      "copyright_compliance": 1.0
    }
  },
  "analyzer": {
    "model": "gemini-2.0-flash",
    "temperature": 0.1,
    "max_output_tokens": 8192
  },
  "fetcher": {
    "cache_hours": 24,
    "timeout_seconds": 30
  }
}
```

### Environment Configuration (`.env`)
```bash
# Gemini API Key
GOOGLE_API_KEY=your-gemini-api-key-here

# Optional: Override default model
GENAI_MODEL=gemini-2.0-flash

# Optional: Logging level
LOG_LEVEL=INFO
```

### Custom Evaluation Templates
You can create custom evaluation templates by adding new Jinja2 templates:

```jinja2
# templates/custom_evaluation.j2
Evaluate this {{ document_type }} for {{ company_name }}:

Focus Areas:
{% for focus in custom_focus_areas %}
- {{ focus }}
{% endfor %}

{{ base_criteria_prompt }}

Additional considerations:
- Industry-specific regulations
- Regional compliance requirements
- Company-specific concerns

{{ json_structure_prompt }}
```

## Important Considerations

### Gemini API Limitations
Based on known limitations of the google-genai library:
1. **No arbitrary dictionary keys** - Use fixed field names only
2. **No union types** - Avoid Optional fields where possible
3. **No self-referencing models** - Keep models flat
4. **No sets** - Use Lists instead
5. **Simple data types only** - Stick to str, int, float, bool, List

### Content Processing
1. **No truncation** - Process complete documents
2. **Token limits** - Monitor API token usage for large documents
3. **Rate limiting** - Implement proper retry logic
4. **Caching** - Cache documents to minimize API calls

### Handling Large Documents
Since we don't truncate content, we need strategies for large documents:

```python
# strategies.py
class DocumentProcessor:
    def __init__(self, max_tokens: int = 100000):
        self.max_tokens = max_tokens

    async def process_large_document(self, content: str, analyzer: DocumentAnalyzer):
        \"\"\"Process documents that might exceed token limits\"\"\"
        # Estimate tokens (rough approximation: 1 token ≈ 4 characters)
        estimated_tokens = len(content) / 4

        if estimated_tokens <= self.max_tokens:
            # Process normally
            return await analyzer.analyze(content, tool_name, url)
        else:
            # For very large documents, use chunking with overlap
            # Each chunk gets evaluated, then we aggregate results
            chunks = self._create_overlapping_chunks(content)
            chunk_evaluations = []

            for chunk in chunks:
                eval = await analyzer.analyze(chunk, tool_name, url)
                chunk_evaluations.append(eval)

            # Aggregate evaluations
            return self._aggregate_evaluations(chunk_evaluations)
```

## Extensibility Points

1. **Custom Evaluation Criteria**: Add new criteria by modifying Jinja2 templates
2. **Output Formats**: Support JSON, CSV, Markdown reports
3. **Notification System**: Add email/Slack alerts for score changes
4. **Web Dashboard**: Future Flask/FastAPI web interface
5. **Batch Processing**: Evaluate multiple tools in parallel
6. **Historical Tracking**: Store evaluations over time for trend analysis
7. **Template Customization**: Easy prompt modification via Jinja2

## Development Phases

### Phase 1: Core Functionality (MVP)
- Basic document fetching
- Gemini-based analysis
- CLI interface
- JSON output

### Phase 2: Enhanced Features
- Caching system
- Better HTML parsing
- Customizable criteria
- Markdown reports

### Phase 3: Dashboard & Automation
- Web interface
- Scheduled evaluations
- Change detection
- Email notifications

## Testing Strategy

1. **Unit Tests**: Test each component in isolation
2. **Integration Tests**: Test the full pipeline
3. **Mock Gemini Responses**: For consistent testing
4. **Real-world Testing**: Test with actual T&C documents

## Security Considerations

1. **API Key Management**: Use environment variables
2. **Rate Limiting**: Respect website rate limits
3. **Caching**: Avoid excessive requests
4. **Data Storage**: Encrypt sensitive evaluation data

## Dependencies

```toml
[tool.poetry]
name = "terms-monitor"
version = "0.1.0"
description = "AI Terms and Conditions Monitor"

[tool.poetry.dependencies]
python = "^3.10"
google-genai = "^0.1.0"
httpx = "^0.26.0"
beautifulsoup4 = "^4.12.0"
pydantic = "^2.5.0"
click = "^8.1.0"
rich = "^13.7.0"  # For beautiful CLI output
jinja2 = "^3.1.0"  # For prompt templates
python-dotenv = "^1.0.0"  # For environment variables

[tool.poetry.dev-dependencies]
pytest = "^7.4.0"
pytest-asyncio = "^0.21.0"
black = "^23.0.0"
ruff = "^0.1.0"
```

## Sample Usage

```bash
# Evaluate a specific tool
python main.py --tool "OpenAI ChatGPT"

# Evaluate all configured tools
python main.py --all

# Generate a report
python main.py --report

# Watch for changes (future feature)
python main.py --watch --interval 24h
```

This implementation prioritizes:
- **Simplicity**: Clean, readable code structure with Jinja2 templates
- **Modularity**: Each component has a single responsibility
- **Extensibility**: Easy to add new features and customize prompts
- **Type Safety**: Pydantic models with Gemini API compatibility in mind
- **Async First**: Built for performance and concurrent processing
- **User Experience**: Clear CLI with helpful output
- **Full Document Analysis**: No content truncation - processes complete documents
- **Template-Based Prompts**: Maintainable and customizable evaluation criteria
- **Robust Error Handling**: Proper logging and graceful degradation
- **Smart Caching**: Reduces API calls and improves performance