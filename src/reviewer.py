"""Core code review functionality using GitHub Copilot SDK."""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

from copilot import CopilotClient
from rich.console import Console
from rich.panel import Panel

console = Console()


def _looks_like_full_report(report: str) -> bool:
    return "# Venmito Data Engineering Project - Review Report" in report


def load_review_guidelines() -> str:
    """Load the review guidelines from the prompts directory.

    Returns:
        str: The review guidelines text.
    """
    guidelines_path = Path(__file__).parent / "prompts" / "review_guidelines.md"

    if not guidelines_path.exists():
        raise FileNotFoundError(f"Review guidelines not found at {guidelines_path}")

    return guidelines_path.read_text()


async def review_repository(
    repo_path: str,
    repo_name: str,
    model: Optional[str] = None,
    output_file: Optional[str] = None,
    quiet: bool = False,
) -> str:
    """Review a repository using GitHub Copilot.

    Args:
        repo_path: Path to the repository to review.
        repo_name: Name of the repository (used for organizing reviews).
        model: Model to use for review. If None, uses Copilot CLI default model.
        output_file: Path to save the review report (default: reviews/{repo_name}/review_report.md).
        quiet: If True, suppress streaming output.

    Returns:
        str: The complete review report.

    Raises:
        FileNotFoundError: If repo_path doesn't exist.
        Exception: If review fails.
    """
    # Validate repository path
    repo_path_obj = Path(repo_path).resolve()
    if not repo_path_obj.exists():
        raise FileNotFoundError(f"Repository path does not exist: {repo_path}")

    if not repo_path_obj.is_dir():
        raise ValueError(f"Repository path must be a directory: {repo_path}")

    # Set default output file with repo-specific folder
    if output_file is None:
        output_file = f"reviews/{repo_name}/review_report.md"

    # Load review guidelines
    guidelines = load_review_guidelines()

    # Determine model display name
    model_display = model if model else "default"

    if not quiet:
        console.print(
            Panel.fit(
                "[bold cyan]Starting Code Review[/bold cyan]\n"
                f"Repository: [yellow]{repo_path}[/yellow]\n"
                f"Model: [green]{model_display}[/green]\n"
                f"Output: [blue]{output_file}[/blue]",
                border_style="cyan",
            )
        )

    # Initialize Copilot client
    client = CopilotClient()

    try:
        await client.start()

        if not quiet:
            console.print("[dim]Copilot client started successfully[/dim]")

        # Create session with custom reviewer agent
        session_config = {
            "streaming": True,
            "custom_agents": [
                {
                    "name": "code-reviewer",
                    "display_name": "Code Reviewer",
                    "description": "Expert code reviewer for candidate take-home assignments",
                    "prompt": guidelines,
                }
            ],
        }

        # Only add model if explicitly provided
        if model:
            session_config["model"] = model

        session = await client.create_session(session_config)

        if not quiet:
            console.print("[dim]Review session created[/dim]\n")

        # Accumulate the full response
        full_response = []
        review_complete = asyncio.Event()

        # Event handler for streaming
        def handle_event(event):
            try:
                event_type = event.type if hasattr(event, "type") else "unknown"
                event_data = event.data if hasattr(event, "data") else None

                # Convert enum to string for comparison
                event_type_str = str(event_type)

                # Handle ASSISTANT_MESSAGE_DELTA - streaming response chunks
                if "ASSISTANT_MESSAGE_DELTA" in event_type_str and event_data:
                    delta = getattr(event_data, "delta_content", None)
                    if delta:
                        full_response.append(delta)
                        if not quiet:
                            console.print(delta, end="")

                # Handle ASSISTANT_MESSAGE - full message (also contains content)
                elif "ASSISTANT_MESSAGE" in event_type_str and event_data:
                    content = getattr(event_data, "content", None)
                    # Only use this if we haven't collected streaming chunks
                    if content and not full_response:
                        full_response.append(content)
                        if not quiet:
                            console.print(content)

                # Handle TOOL_EXECUTION events
                elif "TOOL_EXECUTION_START" in event_type_str and event_data:
                    tool_name = getattr(event_data, "tool_name", "unknown tool")
                    arguments = getattr(event_data, "arguments", {})

                    if not quiet:
                        # Show tool name with a smart summary of arguments
                        arg_display = ""
                        if arguments:
                            # Look for common argument keys and format smartly
                            if "path" in arguments and arguments["path"]:
                                from pathlib import Path

                                # Show just the filename for paths
                                path_val = arguments["path"]
                                filename = Path(path_val).name
                                arg_display = f": {filename}"
                            elif "command" in arguments and arguments["command"]:
                                # For bash commands, show the actual command (max 50 chars)
                                cmd = arguments["command"]
                                # Remove leading cd commands
                                if cmd.startswith("cd "):
                                    parts = cmd.split("&&", 1)
                                    if len(parts) > 1:
                                        cmd = parts[1].strip()
                                if len(cmd) > 50:
                                    arg_display = f": {cmd[:50]}..."
                                else:
                                    arg_display = f": {cmd}"
                            elif "pattern" in arguments and arguments["pattern"]:
                                # For grep, show the pattern
                                pattern = str(arguments["pattern"])
                                if len(pattern) > 30:
                                    arg_display = f": {pattern[:30]}..."
                                else:
                                    arg_display = f": {pattern}"
                            else:
                                # Fallback: show first non-empty value (max 40 chars)
                                for key, value in arguments.items():
                                    if value:
                                        str_val = str(value)
                                        if len(str_val) > 40:
                                            arg_display = f": {str_val[:40]}..."
                                        else:
                                            arg_display = f": {str_val}"
                                        break

                        console.print(
                            f"[dim cyan]🔧 {tool_name}{arg_display}[/dim cyan]", end=" "
                        )

                elif "TOOL_EXECUTION_COMPLETE" in event_type_str:
                    if not quiet:
                        console.print(f"[dim green]✓[/dim green]")

                # Handle SESSION_IDLE - signals review is complete
                elif "SESSION_IDLE" in event_type_str:
                    if not quiet:
                        console.print("\n")
                    review_complete.set()

            except Exception as e:
                if not quiet:
                    console.print(f"\n[dim red]Event handler error: {e}[/dim red]")

        # Register event handler
        session.on(handle_event)

        # Send review request
        repo_path_display = str(repo_path_obj)
        review_prompt = (
            f"Please review the code repository located at: {repo_path_display}\n\n"
            "Follow the review guidelines provided in your instructions. "
            "Explore the repository structure, read the key files, and provide "
            "a comprehensive review with specific examples and actionable feedback. "
            "Only review files under that repository path and ignore any other "
            "repositories or directories."
        )

        if not quiet:
            console.print("[bold cyan]🔍 Analyzing repository...[/bold cyan]\n")

        await session.send({"prompt": review_prompt})

        # Wait for SESSION_IDLE event or timeout
        try:
            await asyncio.wait_for(review_complete.wait(), timeout=600)
        except asyncio.TimeoutError:
            # After 10 minutes, check if we got a response
            if not full_response:
                raise Exception(
                    "No response received from Copilot after 10 minutes.\n"
                    "Possible issues:\n"
                    "- Copilot CLI not authenticated properly\n"
                    "- Repository path not accessible\n"
                    "- Copilot service temporarily unavailable"
                )
            # If we have content, the review completed but SESSION_IDLE wasn't detected
            # This is fine - continue with the response

        # Combine all response chunks
        report = "".join(full_response)

        if not _looks_like_full_report(report):
            if not quiet:
                console.print(
                    "[dim yellow]Response incomplete; requesting full report...[/dim yellow]"
                )
            full_response.clear()
            review_complete = asyncio.Event()
            await session.send(
                {
                    "prompt": (
                        "Your previous response did not follow the required output "
                        "format. Please provide the complete report now, starting "
                        "with the required report header and including all sections. "
                        f"Review the repository located at: {repo_path_display}. "
                        "Only review files under that repository path."
                    )
                }
            )
            try:
                await asyncio.wait_for(review_complete.wait(), timeout=600)
            except asyncio.TimeoutError:
                if not full_response:
                    raise Exception(
                        "No response received from Copilot after retrying for 10 minutes."
                    )
            report = "".join(full_response)

        # Generate final report with metadata
        final_report = generate_report(
            repo_path=str(repo_path_obj),
            model=model_display,
            review_content=report,
        )

        # Save to file
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(final_report)

        if not quiet:
            console.print(
                f"\n[bold green]✅ Review completed successfully![/bold green]\n"
                f"Report saved to: [blue]{output_file}[/blue]"
            )

        # Cleanup
        await session.destroy()

        return final_report

    except Exception as e:
        console.print(f"[bold red]Error during review: {e}[/bold red]")
        raise

    finally:
        await client.stop()


def generate_report(repo_path: str, model: str, review_content: str) -> str:
    """Generate the final report with metadata.

    Args:
        repo_path: Path to the reviewed repository.
        model: Model used for the review.
        review_content: The review content from Copilot.

    Returns:
        str: Complete report with metadata header.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    repo_name = Path(repo_path).name

    report_header = f"""---
Repository: {repo_name}
Full Path: {repo_path}
Reviewer: GitHub Copilot ({model})
Date: {timestamp}
---

"""

    return report_header + review_content


def run_review(
    repo_path: str,
    repo_name: str,
    model: Optional[str] = None,
    output_file: Optional[str] = None,
    quiet: bool = False,
) -> str:
    """Synchronous wrapper for review_repository.

    Args:
        repo_path: Path to the repository to review.
        repo_name: Name of the repository (used for organizing reviews).
        model: Model to use for review. If None, uses Copilot CLI default model.
        output_file: Path to save the review report.
        quiet: If True, suppress streaming output.

    Returns:
        str: The complete review report.
    """
    return asyncio.run(
        review_repository(repo_path, repo_name, model, output_file, quiet)
    )


if __name__ == "__main__":
    """Test the reviewer directly."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python reviewer.py <repo_path> [model] [output_file]")
        sys.exit(1)

    repo = sys.argv[1]
    repo_name = Path(repo).resolve().name
    model = sys.argv[2] if len(sys.argv) > 2 else None
    output = sys.argv[3] if len(sys.argv) > 3 else None

    try:
        run_review(repo, repo_name, model, output)
    except Exception as e:
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)
