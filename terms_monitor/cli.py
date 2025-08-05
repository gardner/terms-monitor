"""Command-line interface for Terms and Conditions Monitor.

AIDEV-NOTE: Main CLI interface using Click
- Supports evaluating single tools or all configured tools
- Generates reports in various formats
- Handles configuration and environment setup
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from .analyzer import DocumentAnalyzer
from .fetcher import DocumentFetcher
from .models import AITool, AppConfig, Evaluation


# Load environment variables
load_dotenv()

# Set up console for rich output
console = Console()


class TermsMonitor:
    """Main application class for Terms Monitor."""

    def __init__(self, api_key: str, config_path: Path = Path("tools_config.json")):
        """Initialize the Terms Monitor.

        Args:
            api_key: Gemini API key
            config_path: Path to configuration file
        """
        self.api_key = api_key
        self.config_path = config_path
        self.logger = logging.getLogger(__name__)

        # Load configuration
        self.config = self._load_config()

        # Initialize components
        self.fetcher = DocumentFetcher(
            cache_hours=self.config.fetcher.cache_hours,
        )
        self.analyzer = DocumentAnalyzer(api_key=api_key)

    def _load_config(self) -> AppConfig:
        """Load configuration from file.

        Returns:
            Application configuration
        """
        if self.config_path.exists():
            with open(self.config_path) as f:
                data = json.load(f)
                return AppConfig(**data)
        else:
            # Return default config if file doesn't exist
            return AppConfig(tools=[])

    async def evaluate_tool(self, tool: AITool) -> Evaluation:
        """Evaluate a single tool.

        Args:
            tool: Tool to evaluate

        Returns:
            Evaluation result
        """
        console.print(f"\n[bold blue]Evaluating {tool.name}...[/bold blue]")

        # Fetch documents
        content = await self.fetcher.fetch(tool.terms_url)

        # If privacy URL is provided, fetch and combine
        if tool.privacy_url:
            privacy_content = await self.fetcher.fetch(tool.privacy_url)
            content = f"TERMS AND CONDITIONS:\n\n{content}\n\n\nPRIVACY POLICY:\n\n{privacy_content}"

        # Analyze
        evaluation = await self.analyzer.analyze_with_retry(
            content, tool.name, tool.terms_url
        )

        # Save evaluation
        self._save_evaluation(evaluation)

        return evaluation

    def _save_evaluation(self, evaluation: Evaluation) -> None:
        """Save evaluation to file.

        Args:
            evaluation: Evaluation to save
        """
        # Create evaluations directory
        eval_dir = Path("evaluations")
        eval_dir.mkdir(exist_ok=True)

        # Save as JSON
        filename = f"{evaluation.tool_name.lower().replace(' ', '_')}_{evaluation.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        filepath = eval_dir / filename

        with open(filepath, "w") as f:
            json.dump(evaluation.model_dump(mode="json"), f, indent=2, default=str)

        self.logger.info(f"Saved evaluation to {filepath}")

    def display_evaluation(self, evaluation: Evaluation) -> None:
        """Display evaluation results in a nice format.

        Args:
            evaluation: Evaluation to display
        """
        # Display header
        console.print(f"\n[bold green]Evaluation Results for {evaluation.tool_name}[/bold green]")
        console.print(f"URL: {evaluation.url}")
        console.print(f"Document Length: {evaluation.document_length:,} characters")
        console.print(f"Evaluated at: {evaluation.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")

        # Display overall score
        score_color = "green" if evaluation.overall_score >= 7 else "yellow" if evaluation.overall_score >= 5 else "red"
        console.print(f"\n[bold {score_color}]Overall Score: {evaluation.overall_score}/10[/bold {score_color}]")

        # Display criteria scores
        table = Table(title="Evaluation Criteria Scores")
        table.add_column("Criterion", style="cyan")
        table.add_column("Score", justify="right")
        table.add_column("Reasoning", style="dim", width=50)

        criteria_mapping = [
            ("Data Privacy", "data_privacy"),
            ("User Consent", "user_consent"),
            ("Transparency", "transparency"),
            ("Data Retention", "data_retention"),
            ("Copyright Compliance", "copyright_compliance"),
        ]

        for display_name, key in criteria_mapping:
            score = getattr(evaluation.criteria_scores, key)
            reasoning = getattr(evaluation.reasoning, key)
            score_color = "green" if score >= 7 else "yellow" if score >= 5 else "red"
            table.add_row(
                display_name,
                f"[{score_color}]{score}/10[/{score_color}]",
                reasoning[:100] + "..." if len(reasoning) > 100 else reasoning,
            )

        console.print(table)

        # Display summary
        console.print(f"\n[bold]Summary:[/bold]\n{evaluation.summary}")

        # Display concerns and positives
        if evaluation.key_concerns:
            console.print("\n[bold red]Key Concerns:[/bold red]")
            for concern in evaluation.key_concerns:
                console.print(f"  • {concern}")

        if evaluation.positive_aspects:
            console.print("\n[bold green]Positive Aspects:[/bold green]")
            for positive in evaluation.positive_aspects:
                console.print(f"  • {positive}")

    async def evaluate_all(self) -> List[Evaluation]:
        """Evaluate all configured tools.

        Returns:
            List of evaluations
        """
        evaluations = []
        for tool in self.config.tools:
            try:
                evaluation = await self.evaluate_tool(tool)
                self.display_evaluation(evaluation)
                evaluations.append(evaluation)
            except Exception as e:
                console.print(f"[bold red]Error evaluating {tool.name}: {e}[/bold red]")
                self.logger.error(f"Error evaluating {tool.name}", exc_info=True)

        return evaluations

    def generate_report(self, evaluations: List[Evaluation], format: str = "markdown") -> str:
        """Generate a report from evaluations.

        Args:
            evaluations: List of evaluations
            format: Report format (markdown, json, csv)

        Returns:
            Report content
        """
        if format == "markdown":
            return self._generate_markdown_report(evaluations)
        elif format == "json":
            return json.dumps(
                [eval.model_dump(mode="json") for eval in evaluations],
                indent=2,
                default=str,
            )
        else:
            raise ValueError(f"Unsupported format: {format}")

    def _generate_markdown_report(self, evaluations: List[Evaluation]) -> str:
        """Generate markdown report.

        Args:
            evaluations: List of evaluations

        Returns:
            Markdown report
        """
        report = ["# Terms and Conditions Evaluation Report"]
        report.append(f"\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # Summary table
        report.append("## Summary\n")
        report.append("| Tool | Overall Score | Data Privacy | User Consent | Transparency | Data Retention | Copyright |")
        report.append("|------|---------------|--------------|--------------|--------------|----------------|-----------|")

        for eval in evaluations:
            scores = eval.criteria_scores
            report.append(
                f"| {eval.tool_name} | "
                f"**{eval.overall_score}/10** | "
                f"{scores.data_privacy}/10 | "
                f"{scores.user_consent}/10 | "
                f"{scores.transparency}/10 | "
                f"{scores.data_retention}/10 | "
                f"{scores.copyright_compliance}/10 |"
            )

        # Detailed evaluations
        report.append("\n## Detailed Evaluations\n")
        for eval in evaluations:
            report.append(f"### {eval.tool_name}")
            report.append(f"\n**URL:** {eval.url}")
            report.append(f"**Document Length:** {eval.document_length:,} characters")
            report.append(f"**Overall Score:** {eval.overall_score}/10\n")
            report.append(f"**Summary:** {eval.summary}\n")

            if eval.key_concerns:
                report.append("**Key Concerns:**")
                for concern in eval.key_concerns:
                    report.append(f"- {concern}")
                report.append("")

            if eval.positive_aspects:
                report.append("**Positive Aspects:**")
                for positive in eval.positive_aspects:
                    report.append(f"- {positive}")
                report.append("")

        return "\n".join(report)


@click.command()
@click.option("--tool", help="Specific tool to evaluate")
@click.option("--all", "evaluate_all", is_flag=True, help="Evaluate all configured tools")
@click.option("--report", is_flag=True, help="Generate a report from existing evaluations")
@click.option("--format", default="markdown", help="Report format (markdown, json)")
@click.option("--clear-cache", is_flag=True, help="Clear document cache")
@click.option("--config", default="tools_config.json", help="Configuration file path")
@click.option("--verbose", is_flag=True, help="Enable verbose logging")
def main(
    tool: Optional[str],
    evaluate_all: bool,
    report: bool,
    format: str,
    clear_cache: bool,
    config: str,
    verbose: bool,
):
    """Terms and Conditions Monitor - Evaluate AI tool policies."""
    # Set up logging
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Get API key
    api_key = os.getenv("GENAI_API_KEY")
    if not api_key:
        console.print("[bold red]Error: GENAI_API_KEY environment variable not set[/bold red]")
        console.print("Please set your Gemini API key: export GENAI_API_KEY=your-api-key")
        sys.exit(1)

    # Initialize monitor
    monitor = TermsMonitor(api_key, Path(config))

    # Handle cache clearing
    if clear_cache:
        monitor.fetcher.clear_cache()
        console.print("[bold green]Cache cleared successfully[/bold green]")
        return

    # Handle report generation
    if report:
        # Load existing evaluations
        eval_dir = Path("evaluations")
        if not eval_dir.exists():
            console.print("[bold red]No evaluations found[/bold red]")
            return

        evaluations = []
        for eval_file in sorted(eval_dir.glob("*.json"), reverse=True):
            with open(eval_file) as f:
                data = json.load(f)
                # Convert timestamp string back to datetime
                data["timestamp"] = datetime.fromisoformat(data["timestamp"])
                evaluations.append(Evaluation(**data))

        # Generate report
        report_content = monitor.generate_report(evaluations, format)
        
        # Save report
        report_path = Path(f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{format if format != 'json' else 'json'}")
        report_path.write_text(report_content)
        console.print(f"[bold green]Report saved to {report_path}[/bold green]")
        return

    # Handle evaluation
    async def run_evaluation():
        if evaluate_all:
            await monitor.evaluate_all()
        elif tool:
            # Find tool in config
            tool_obj = None
            for t in monitor.config.tools:
                if t.name.lower() == tool.lower():
                    tool_obj = t
                    break

            if not tool_obj:
                console.print(f"[bold red]Tool '{tool}' not found in configuration[/bold red]")
                console.print("Available tools:")
                for t in monitor.config.tools:
                    console.print(f"  - {t.name}")
                return

            evaluation = await monitor.evaluate_tool(tool_obj)
            monitor.display_evaluation(evaluation)
        else:
            console.print("[bold red]Please specify --tool or --all[/bold red]")
            console.print("Run 'python -m terms_monitor --help' for usage")

    # Run async evaluation
    asyncio.run(run_evaluation())


if __name__ == "__main__":
    main()