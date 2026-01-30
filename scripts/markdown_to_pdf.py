#!/usr/bin/env python3
"""Convert a Markdown file to PDF using pandoc + wkhtmltopdf.

Defaults to <parent-folder>_Venmito_Report.pdf and applies a small CSS baseline
for consistent typography and tables.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile


def _require_tool(name: str) -> None:
    if shutil.which(name) is None:
        raise FileNotFoundError(f"Required tool not found in PATH: {name}")


def convert_markdown_to_pdf(
    input_path: Path, output_path: Path, margin_in: float
) -> None:
    _require_tool("pandoc")
    _require_tool("wkhtmltopdf")

    margin_value = f"{margin_in}in"
    css = (
        "body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', "
        "Helvetica, Arial, sans-serif; font-size: 11pt; line-height: 1.4; text-align: justify; }\n"
        "table { border-collapse: collapse; width: 100%; }\n"
        "th, td { border: 1px solid #cccccc; padding: 4px 6px; vertical-align: top; }\n"
        "code, pre { font-family: Menlo, Consolas, monospace; font-size: 10pt; }\n"
        "h1, h2, h3 { margin-top: 1.0em; }\n"
        "header, h1:first-of-type { text-align: left; }\n"
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        html_path = tmpdir_path / f"{input_path.stem}.html"
        css_path = tmpdir_path / "report.css"
        css_path.write_text(css)

        pandoc_cmd = [
            "pandoc",
            str(input_path),
            "--from=gfm",
            "--standalone",
            f"--css={css_path}",
            "-o",
            str(html_path),
        ]

        result = subprocess.run(pandoc_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            stderr = result.stderr.strip() or "(no stderr)"
            stdout = result.stdout.strip() or "(no stdout)"
            raise RuntimeError(f"pandoc failed\nstdout: {stdout}\nstderr: {stderr}")

        wk_cmd = [
            "wkhtmltopdf",
            "--print-media-type",
            "--disable-smart-shrinking",
            "--enable-local-file-access",
            "--margin-top",
            margin_value,
            "--margin-left",
            margin_value,
            "--margin-right",
            margin_value,
            "--margin-bottom",
            margin_value,
            str(html_path),
            str(output_path),
        ]
        result = subprocess.run(wk_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            stderr = result.stderr.strip() or "(no stderr)"
            stdout = result.stdout.strip() or "(no stdout)"
            raise RuntimeError(
                f"wkhtmltopdf failed\nstdout: {stdout}\nstderr: {stderr}"
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert a Markdown file to PDF using pandoc + wkhtmltopdf."
    )
    parser.add_argument("input", type=Path, help="Path to a Markdown file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output PDF path (defaults to same folder/name as input)",
    )
    parser.add_argument(
        "--margin",
        type=float,
        default=0.5,
        help="Left/right margin in inches (default: 0.5)",
    )

    args = parser.parse_args()
    input_path: Path = args.input
    if not input_path.is_file():
        print(f"Input file not found: {input_path}", file=sys.stderr)
        return 1

    output_path = args.output
    if output_path is None:
        base_name = input_path.parent.name or input_path.stem
        output_path = input_path.parent / f"{base_name}_Venmito_Report.pdf"

    try:
        convert_markdown_to_pdf(input_path, output_path, args.margin)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"PDF saved to: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
