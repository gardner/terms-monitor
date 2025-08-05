# Terms and Conditions Monitor

An AI-powered tool that automatically fetches, analyzes, and evaluates terms of service and privacy policies for AI tools using Google's Gemini API.

## Features

- 🔍 **Automated Document Fetching**: Retrieves T&C and privacy policies from configured URLs
- 🤖 **AI-Powered Analysis**: Uses Google's Gemini API for intelligent document evaluation
- 📊 **Comprehensive Scoring**: Evaluates based on 5 key criteria (data privacy, user consent, transparency, data retention, copyright compliance)
- 💾 **Smart Caching**: Reduces API calls with configurable cache TTL
- 📝 **Multiple Output Formats**: Generate reports in Markdown or JSON
- 🎨 **Rich CLI Interface**: Beautiful console output with tables and colors
- ⚡ **Async Processing**: Efficient concurrent evaluation of multiple tools

## Installation

### Prerequisites

- Python 3.10 or higher
- Poetry or pip for dependency management
- Google Gemini API key

### Using Poetry (Recommended)

```bash
# Clone the repository
git clone https://github.com/yourusername/terms-monitor.git
cd terms-monitor

# Install dependencies
poetry install

# Activate virtual environment
poetry shell
```

### Using pip

```bash
# Clone the repository
git clone https://github.com/yourusername/terms-monitor.git
cd terms-monitor

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install package
pip install -e .
```

### Using uv (Fast Python Package Manager)

```bash
# Install dependencies
uv pip install -e .
```

## Configuration

### 1. Set up your Gemini API Key

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Edit `.env` and add your Gemini API key:

```bash
GENAI_API_KEY=your-gemini-api-key-here
```

### 2. Configure Tools to Monitor

Edit `tools_config.json` to add or modify AI tools:

```json
{
  "tools": [
    {
      "name": "Tool Name",
      "terms_url": "https://example.com/terms",
      "privacy_url": "https://example.com/privacy"
    }
  ]
}
```

## Usage

### Evaluate a Single Tool

```bash
python -m terms_monitor --tool "OpenAI ChatGPT"
```

### Evaluate All Configured Tools

```bash
python -m terms_monitor --all
```

### Generate a Report

```bash
# Generate report from existing evaluations
python -m terms_monitor --report

# Generate JSON report
python -m terms_monitor --report --format json
```

### Clear Cache

```bash
python -m terms_monitor --clear-cache
```

### Verbose Mode

```bash
python -m terms_monitor --all --verbose
```

## Evaluation Criteria

The tool evaluates documents based on five key criteria:

1. **Data Privacy** (0-10): How well the service protects user data
2. **User Consent** (0-10): Clarity and fairness of consent mechanisms
3. **Transparency** (0-10): How transparent the service is about data usage
4. **Data Retention** (0-10): Reasonableness of data retention policies
5. **Copyright Compliance** (0-10): Handling of user-generated content and IP rights

## Project Structure

```
terms-monitor/
├── terms_monitor/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py          # CLI interface
│   ├── models.py       # Pydantic data models
│   ├── fetcher.py      # Document fetching and caching
│   └── analyzer.py     # Gemini-powered analysis
├── templates/
│   └── evaluation_prompt.j2  # Jinja2 prompt template
├── .cache/             # Cached documents
├── evaluations/        # Saved evaluation results
├── tools_config.json   # Tool configuration
├── pyproject.toml      # Project dependencies
└── README.md
```

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=terms_monitor

# Run specific test
pytest tests/test_analyzer.py::test_analyze_document
```

### Code Formatting

```bash
# Format code
black terms_monitor tests

# Lint code
ruff check terms_monitor tests

# Fix linting issues
ruff check --fix terms_monitor tests
```

### Adding New Evaluation Criteria

1. Update the `default_criteria` in `analyzer.py`
2. Add corresponding fields to models in `models.py`
3. Update the Jinja2 template in `templates/evaluation_prompt.j2`

## Limitations

Due to Google Gemini API constraints, the data models are designed with:
- No arbitrary dictionary keys (fixed field names only)
- No union types (avoiding Optional where possible)
- No self-referencing models
- Lists instead of sets
- Simple, flat data structures

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Acknowledgments

- Google Gemini API for powerful document analysis
- Click for the excellent CLI framework
- Rich for beautiful console output
- Pydantic for robust data validation