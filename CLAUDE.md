# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Terms and Conditions Monitor - an AI-powered tool that automatically fetches, analyzes, and evaluates terms of service and privacy policies for AI tools using Google's Gemini API.

## Development Environment

### Package Management
- Use `uv` instead of `pip` for Python package management
- The project uses standard pyproject.toml (PEP 517/518 format)

### Git Configuration
```bash
git config user.name "Gardner Bickford"
git config user.email "gardner@aifactory.nz"
```

## Key Architecture Components

1. **Document Fetcher** (`terms_monitor/fetcher.py`)
   - Fetches and caches T&C/privacy policy documents
   - No content truncation - processes full documents
   - Implements smart caching with configurable TTL

2. **Document Analyzer** (`terms_monitor/analyzer.py`)
   - Uses Gemini API (model: `gemini-2.0-flash`)
   - Jinja2 templates for prompt management
   - Structured JSON output for evaluations

3. **Data Models** (`terms_monitor/models.py`)
   - Pydantic models designed to avoid Gemini API limitations
   - Simple, flat structures (no dicts with arbitrary keys, no unions)
   - Focus on str, int, float, bool, List types only

4. **Templates** (`templates/`)
   - Jinja2 templates for evaluation prompts
   - Main template: `evaluation_prompt.j2`

## Common Development Commands

### Setup and Dependencies
```bash
# Install dependencies with uv
uv pip install -e .

# Install with dev dependencies
uv pip install -e ".[dev]"
```

### Running Tests
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=terms_monitor

# Run specific test
pytest tests/test_analyzer.py::test_analyze_document
```

### Linting and Formatting
```bash
# Format code
black terms_monitor tests

# Lint code
ruff check terms_monitor tests

# Fix linting issues
ruff check --fix terms_monitor tests
```

### Running the Application
```bash
# Set environment variable
export GOOGLE_API_KEY=your-gemini-api-key

# Evaluate specific tool
python -m terms_monitor --tool "OpenAI ChatGPT"

# Evaluate all configured tools
python -m terms_monitor --all

# Generate report
python -m terms_monitor --report
```

## Critical Implementation Notes

### Gemini API Limitations
- No arbitrary dictionary keys - use fixed field names
- No union types (avoid Optional where possible)
- No self-referencing models
- No sets - use Lists instead
- Keep data models flat and simple

### Document Processing
- Never truncate content - process complete documents
- Monitor token limits (approx. 1 token = 4 characters)
- Implement chunking strategy for very large documents
- Cache documents to minimize API calls

### Code Anchors
When adding complex code or important notes, use:
- `AIDEV-NOTE:` for implementation notes
- `AIDEV-TODO:` for pending tasks
- `AIDEV-QUESTION:` for design questions

Always grep for existing `AIDEV-` comments before scanning files.

## Testing Guidelines
- Write meaningful unit tests, not just for coverage
- Avoid over-mocking - test real behavior where possible
- Focus on integration tests for the full pipeline
- Mock Gemini API responses for consistent testing

## Configuration Files
- `tools_config.json` - AI tools to monitor
- `.env` - API keys and environment settings
- `pyproject.toml` - Project dependencies and tool configs