# Venmito Reviewer

Automated candidate take-home submission reviewer powered by GitHub Copilot. This tool provides comprehensive, consistent code reviews using AI to evaluate candidate submissions against standardized criteria.

## Features

- 🤖 **AI-Powered Reviews**: Leverages GitHub Copilot for intelligent code analysis
- 📊 **Structured Evaluation**: Scores across the Venmito rubric categories (ingestion, matching, output, analysis, code quality, deliverables)
- 📝 **Rubric-Based Feedback**: Produces structured rubric scores and comments
- 🎯 **Consistent Criteria**: Uses standardized rubric for fair evaluation across all candidates
- 💬 **Streaming Logs (Optional)**: Show tool execution details with `--stream`
- 📄 **Markdown Reports**: Clean, readable reports with metadata

## Prerequisites

1. **Git** - For cloning repositories
2. **GitHub Copilot CLI/SDK** - Handles authentication automatically
3. **Python 3.10+** - Required for running the tool

## Installation

### 1. Install Dependencies

```bash
# Clone the repository
git clone <repository-url>
cd venmito-reviewer

# Install Python dependencies
uv sync
```

### 2. Verify Git Installation

```bash
git --version
```

You should see your git version. If not, install git from [git-scm.com](https://git-scm.com/)

**Note:** GitHub Copilot CLI/SDK authentication is handled automatically when you run reviews.

## Usage

### Basic Review

Review a candidate submission from either a **GitHub URL** or a **local path**:

```bash
# Review from GitHub URL (automatically clones to candidate_repos/{owner}/)
python main.py https://github.com/candidate/venmito-submission

# Review from local path
python main.py ./path/to/candidate-repo

# Review from local path with candidate name for organized output
python main.py ./path/to/candidate-repo --candidate john-doe
```

### API (FastAPI + Uvicorn)

Run the API server:

```bash
uvicorn src.api:app --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/health
```

Review a repo (returns both the report text and saved file path):

```bash
curl -X POST http://localhost:8000/review \\
  -H "Content-Type: application/json" \\
  -d '{
    "repo_input": "https://github.com/candidate/venmito-submission",
    "candidate": "candidate",
    "model": null,
    "output": null,
    "stream": false
  }'
```

**GitHub URL Review Process:**
1. Clones the repository to `candidate_repos/{owner}/{repo}` (gitignored)
2. Analyzes the repository using GitHub Copilot
3. Generates a comprehensive review report
4. Saves to `reviews/{owner}/review_report.md`

**Local Path Review Process:**
1. Validates the local repository path exists
2. Analyzes the repository using GitHub Copilot
3. Generates a comprehensive review report
4. Saves to `reviews/{repo-name}/review_report.md` (or `reviews/{candidate}/review_report.md` if `--candidate` is provided)

### Advanced Options

```bash
# Review from GitHub URL with specific model
python main.py https://github.com/user/repo --model claude-sonnet-4.5

# Review local repo with custom output file (overrides default path)
python main.py ./candidate-repo --output reviews/john-doe-2024-01-26.md

# Review local repo and organize output under candidate name
python main.py ./candidate-repo --candidate john-doe

# Review GitHub URL but group under a custom candidate name
python main.py https://github.com/user/repo --candidate john-doe

# Show tool execution details
python main.py https://github.com/user/repo --stream

# Combine options
python main.py https://github.com/candidate/venmito-project \
    --model gpt-4 \
    --candidate jane-smith \
    --output reviews/jane-smith.md
```

### Available Models

Available models are controlled by your GitHub Copilot Enterprise settings. Any model enabled there is accessible from this tool. The current default model is `claude-sonnet-4.5`.

### Configuration (config.yaml)

The app reads configuration from `config.yaml` in the project root.

```yaml
model: null
output_root: reviews
stream_default: false
candidate_default: null
```

- `model`: default model to use when `--model` is not provided.
- `output_root`: base folder for review reports.
- `stream_default`: default for `--stream` when not specified.
- `candidate_default`: default candidate name for grouping output paths.

## Review Structure

The tool evaluates submissions using the Venmito rubric with weighted categories:

- Data Ingestion (20%)
- Data Matching & Conforming (20%)
- Data Output (20%)
- Data Analysis (20%)
- Code Quality (10%)
- Deliverables (10%)

## Output Format

Reviews are generated in Markdown format with the following structure:

```markdown
---
Repository: candidate-repo
Full Path: /path/to/candidate-repo
Reviewer: GitHub Copilot (gpt-4)
Date: 2024-01-26 14:30:00
---

# Venmito Data Engineering Project - Review Report

## Executive Summary
[2-3 sentence summary of submission quality and completeness]

## Rubric Table
[Rubric table with scores (0-5) and comments for each row]

**Final Score: X/5**

## Recommendation
[STRONG HIRE / HIRE / MAYBE / NO HIRE]
```

## Customizing Review Guidelines

The review criteria are defined in `src/prompts/review_guidelines.md`. You can customize:

1. Evaluation criteria and weights
2. Scoring thresholds
3. Output format requirements
4. Review process steps

To customize:
1. Edit `src/prompts/review_guidelines.md`
2. Adjust criteria, weights, or instructions as needed
3. Run reviews - changes take effect immediately

## Troubleshooting

### "Git is not installed"

Install Git from [git-scm.com](https://git-scm.com/)

### "Failed to clone repository"

Ensure:
- You have access to the repository (for private repos)
- Git is properly configured
- The repository URL is correct

### "Review guidelines not found"

Ensure the `src/prompts/review_guidelines.md` file exists and hasn't been moved or deleted.

### Model Not Available

If a specific model is unavailable:
- Omit the `--model` flag to use the default
- Check your organization's Copilot settings
- Try alternative models like `claude-sonnet-4.5`

## Project Structure

```
venmito-reviewer/
├── src/
│   ├── __init__.py
│   ├── repo_handler.py  # Repository cloning and validation
│   ├── reviewer.py      # Core review logic with Copilot SDK
│   └── prompts/
│       └── review_guidelines.md  # Review criteria (customizable)
├── candidate_repos/     # Cloned repositories (gitignored)
│   └── {owner}/
│       └── {repo}/
├── reviews/             # Generated review reports (gitignored)
│   └── {owner}/
│       └── review_report.md
├── tests/
│   └── test_reviewer.py
├── main.py              # CLI entry point
├── pyproject.toml       # Dependencies
└── README.md
```
