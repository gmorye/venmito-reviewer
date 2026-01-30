"""Core code review functionality using GitHub Copilot SDK."""

import asyncio
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from copilot import CopilotClient
from rich.console import Console
from rich.panel import Panel

console = Console()

MAX_REPORT_ATTEMPTS = 2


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

    start_time = time.monotonic()

    # Set default output file with repo-specific folder
    if output_file is None:
        output_file = f"reviews/{repo_name}/review_report.md"

    # Load review guidelines
    guidelines = load_review_guidelines()

    # Determine model display name
    model_display = model if model else "default"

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

        console.print("[dim]Review session created[/dim]\n")

        # Accumulate the full response
        full_response = []
        review_complete = asyncio.Event()
        streamed_output = {"value": False}
        assistant_message_received = {"value": False}
        required_header = "# Venmito Data Engineering Project - Review Report"
        started_report = {"value": False}
        preamble_buffer = {"value": ""}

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
                        if not started_report["value"]:
                            preamble_buffer["value"] += delta
                            header_index = preamble_buffer["value"].find(
                                required_header
                            )
                            if header_index != -1:
                                started_report["value"] = True
                                content = preamble_buffer["value"][header_index:]
                                preamble_buffer["value"] = ""
                                if content:
                                    full_response.append(content)
                                    console.print(content, end="")
                                    streamed_output["value"] = True
                            else:
                                if len(preamble_buffer["value"]) > len(
                                    required_header
                                ):
                                    preamble_buffer["value"] = preamble_buffer[
                                        "value"
                                    ][-len(required_header) :]
                        else:
                            full_response.append(delta)
                            console.print(delta, end="")
                            streamed_output["value"] = True

                # Handle ASSISTANT_MESSAGE - full message (also contains content)
                elif "ASSISTANT_MESSAGE" in event_type_str and event_data:
                    content = getattr(event_data, "content", None)
                    if content:
                        if full_response:
                            full_response.clear()
                        preamble_buffer["value"] = ""
                        header_index = content.find(required_header)
                        if header_index != -1:
                            started_report["value"] = True
                            content = content[header_index:]
                            full_response.append(content)
                            if not streamed_output["value"]:
                                console.print(content)
                        else:
                            started_report["value"] = False
                        assistant_message_received["value"] = True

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
            "Follow the review guidelines below exactly. Start your response with "
            "the required report header and include the rubric table. Do not add "
            "preamble or narration.\n\n"
            "REVIEW GUIDELINES:\n"
            f"{guidelines}\n\n"
            f"Repository path: {repo_path_display}\n"
            "Only review files under that repository path and ignore any other "
            "repositories or directories."
        )

        console.print("[bold cyan]🔍 Analyzing repository...[/bold cyan]\n")
        report = ""
        attempt = 1
        while attempt <= MAX_REPORT_ATTEMPTS:
            await session.send({"prompt": review_prompt})

            # Wait for SESSION_IDLE event or timeout
            try:
                await asyncio.wait_for(review_complete.wait(), timeout=1200)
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
                if not assistant_message_received["value"]:
                    raise Exception(
                        "Copilot did not signal completion (SESSION_IDLE missing)."
                    )

            # Combine all response chunks
            report = "".join(full_response)
            if report.strip():
                break

            console.print(
                "[dim yellow]Empty response; requesting full report...[/dim yellow]"
            )

            attempt += 1
            if attempt > MAX_REPORT_ATTEMPTS:
                break

            full_response.clear()
            review_complete = asyncio.Event()
            streamed_output["value"] = False
            assistant_message_received["value"] = False
            started_report["value"] = False
            preamble_buffer["value"] = ""
            review_prompt = (
                "Your previous response did not follow the required format. "
                "Provide the complete report now, starting with the required report "
                "header and including the rubric table and all sections. Do not add "
                "preamble or narration.\n\n"
                "REVIEW GUIDELINES:\n"
                f"{guidelines}\n\n"
                f"Repository path: {repo_path_display}\n"
                "Only review files under that repository path and ignore any other "
                "repositories or directories."
            )

        if not report.strip():
            raise Exception("Copilot returned an empty response. No report was written.")

        report = report.strip()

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

        # Convert markdown report to PDF
        convert_report_to_pdf(output_path)

        elapsed_seconds = time.monotonic() - start_time
        elapsed_display = f"{elapsed_seconds:.1f}s"

        if quiet:
            console.print(
                f"[bold green]✅ Review completed successfully![/bold green]\n"
                f"Report saved to: [blue]{output_file}[/blue]\n"
                f"Time elapsed: [green]{elapsed_display}[/green]"
            )
        else:
            console.print(
                f"\n[bold green]✅ Review completed successfully![/bold green]\n"
                f"Report saved to: [blue]{output_file}[/blue]\n"
                f"Time elapsed: [green]{elapsed_display}[/green]"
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


def convert_report_to_pdf(markdown_path: Path) -> None:
    """Convert a markdown report to PDF using the standalone converter script."""
    script_path = Path(__file__).parent.parent / "scripts" / "markdown_to_pdf.py"
    if not script_path.is_file():
        raise FileNotFoundError(f"PDF converter script not found: {script_path}")

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            str(markdown_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip() or "(no stderr)"
        stdout = result.stdout.strip() or "(no stdout)"
        raise Exception(
            f"PDF conversion failed\nstdout: {stdout}\nstderr: {stderr}"
        )

    return None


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
