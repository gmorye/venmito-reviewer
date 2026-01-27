#!/usr/bin/env python3
"""Venmito Reviewer - CLI for automated candidate submission reviews."""

import sys
from pathlib import Path

import click
from rich.console import Console

from src.config import load_settings
from src.repo_handler import (
    get_repository_path,
    get_repo_name_for_review,
    RepositoryError,
)
from src.reviewer import run_review

console = Console()


@click.command()
@click.version_option(version="0.1.0")
@click.argument("repo_input")
@click.option(
    "--model",
    "-m",
    default=None,
    help="Model to use for review (e.g., gpt-4, claude-sonnet-4.5). Uses Copilot CLI default if not specified.",
)
@click.option(
    "--output",
    "-o",
    default=None,
    help=(
        "Output file path for the review report (default: "
        "reviews/{owner}/review_report.md for GitHub URLs, or "
        "reviews/{repo-name}/review_report.md for local paths unless "
        "--candidate is provided)."
    ),
)
@click.option(
    "--stream/--no-stream",
    default=None,
    help="Show tool execution details during review.",
)
@click.option(
    "--candidate",
    "-c",
    default=None,
    help="Candidate/owner name to organize local path reviews (optional).",
)
def cli(
    repo_input: str,
    model: str,
    output: str,
    stream: bool,
    candidate: str,
):
    """Venmito Reviewer - Automated candidate take-home submission reviewer.

    This tool uses GitHub Copilot to review code submissions and generate
    comprehensive feedback reports.

    REPO_INPUT: GitHub URL or local path to the repository

    Examples:

        # Review from GitHub URL (will be cloned)
        venmito-reviewer https://github.com/candidate/venmito-submission

        # Review from local path
        venmito-reviewer ./candidate-submission

        # Use a specific model
        venmito-reviewer https://github.com/user/repo --model claude-sonnet-4.5

        # Specify custom output file
        venmito-reviewer ./candidate-submission --output custom-reviews/john-doe.md

        # Group local path review under candidate name
        venmito-reviewer ./candidate-submission --candidate john-doe

        # Override GitHub owner grouping with candidate name
        venmito-reviewer https://github.com/user/repo --candidate john-doe

        # Show tool execution details
        venmito-reviewer https://github.com/user/repo --stream
    """
    try:
        # Step 1: Get repository path (clone if URL, validate if local path)
        console.print("[bold]Preparing repository...[/bold]")

        settings = load_settings()
        candidate = candidate or settings.candidate_default
        model = model or settings.model
        if stream is None:
            stream = settings.stream_default

        repo_path_obj, was_cloned = get_repository_path(
            repo_input, candidate_name=candidate
        )
        repo_name = get_repo_name_for_review(repo_input, candidate_name=candidate)
        output = output or f"{settings.output_root}/{repo_name}/review_report.md"

        if was_cloned:
            console.print(
                f"[green]✓[/green] Repository cloned to: {repo_path_obj}\n"
            )
        else:
            console.print(
                f"[green]✓[/green] Using local repository: {repo_path_obj}\n"
            )

        # Step 3: Run the review
        run_review(
            repo_path=str(repo_path_obj),
            repo_name=repo_name,
            model=model,
            output_file=output,
            quiet=not stream,
        )

    except RepositoryError as e:
        console.print(f"[bold red]Repository Error:[/bold red] {e}")
        sys.exit(1)

    except FileNotFoundError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)

    except ValueError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)

    except Exception as e:
        console.print(f"[bold red]Unexpected Error:[/bold red] {e}")
        if stream:
            console.print_exception()
        sys.exit(1)


if __name__ == "__main__":
    cli()
