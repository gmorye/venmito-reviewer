# Venmito Reviewer

Automated candidate take-home submission reviewer powered by GitHub Copilot. This tool provides comprehensive, consistent code reviews using AI to evaluate candidate submissions against standardized criteria.

## Features

- 🤖 **AI-Powered Reviews**: Leverages GitHub Copilot for intelligent code analysis
- 📊 **Structured Evaluation**: Scores across 5 key dimensions (Code Quality, Functionality, Testing, Documentation, Architecture)
- 📝 **Detailed Feedback**: Provides specific examples and actionable improvement suggestions
- 🎯 **Consistent Criteria**: Uses standardized rubric for fair evaluation across all candidates
- 💬 **Real-time Streaming**: Watch the review generate in real-time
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
pip install -e .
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

# Review local repo with custom output file
python main.py ./candidate-repo --output reviews/john-doe-2024-01-26.md

# Review local repo and organize output under candidate name
python main.py ./candidate-repo --candidate john-doe

# Quiet mode (no streaming output)
python main.py https://github.com/user/repo --quiet

# Combine options
python main.py https://github.com/candidate/venmito-project \
    --model gpt-4 \
    --output reviews/jane-smith.md
```

### Available Models

Your organization's GitHub Copilot subscription determines available models:
- Default model (if not specified) - Uses Copilot CLI's default
- `gpt-4`
- `gpt-4o`
- `claude-sonnet-4.5`
- `claude-opus-4.1`

Check your organization's Copilot settings for the full list.

## Review Structure

The tool evaluates submissions across 5 key criteria:

### 1. Code Quality (30%)
- Clean, readable code with consistent style
- Proper error handling and validation
- DRY principles and best practices

### 2. Functionality (25%)
- Requirements met
- Edge cases handled
- No obvious bugs

### 3. Testing (20%)
- Test coverage (>70% target)
- Meaningful test cases
- Tests pass and are runnable

### 4. Documentation (15%)
- Clear README with setup instructions
- Code comments for complex logic
- API documentation where applicable

### 5. Architecture & Design (10%)
- Logical project structure
- Appropriate design patterns
- Separation of concerns

## Output Format

Reviews are generated in Markdown format with the following structure:

```markdown
---
Repository: candidate-repo
Full Path: /path/to/candidate-repo
Reviewer: GitHub Copilot (gpt-4)
Date: 2024-01-26 14:30:00
---

# Candidate Review Report

## Overall Assessment
[Summary and final score]

## Detailed Evaluation
[Scores and feedback for each criterion]

## Strengths
[3-5 key strengths with examples]

## Areas for Improvement
[3-5 improvements with actionable suggestions]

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

## Development

### Running Tests

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=src
```

### Code Quality

```bash
# Format code
black .

# Lint code
ruff check .

# Type checking
mypy src/
```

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

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

## Support

For issues or questions:
- Check the Troubleshooting section above
- Review GitHub Copilot documentation
- Contact your organization's Copilot administrator
