"""Repository handling - clone from GitHub or use local path."""

import re
import subprocess
from pathlib import Path
from typing import Tuple
from urllib.parse import urlparse


class RepositoryError(Exception):
    """Raised when repository operations fail."""

    pass


# Default directory for cloned repos
CLONE_DIR = Path(__file__).parent.parent / "candidate_repos"


def ensure_clone_directory() -> Path:
    """Ensure the clone directory exists.

    Returns:
        Path: The clone directory path.
    """
    CLONE_DIR.mkdir(parents=True, exist_ok=True)
    return CLONE_DIR


def is_github_url(repo_input: str) -> bool:
    """Check if the input is a GitHub URL.

    Args:
        repo_input: The repository input (URL or path).

    Returns:
        bool: True if it's a GitHub URL.
    """
    # Handle scp-like SSH URLs: git@github.com:user/repo.git
    if re.match(r"^git@github\.com:", repo_input):
        return True

    parsed = urlparse(repo_input)
    if parsed.hostname != "github.com":
        return False

    return parsed.scheme in {"http", "https", "git", "ssh"}


def _sanitize_path_component(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", value).strip("._-")
    if not cleaned:
        raise RepositoryError("Invalid repository component after sanitization.")
    return cleaned


def parse_github_owner_repo(github_url: str) -> Tuple[str, str]:
    """Extract owner and repo from a GitHub URL."""
    # Handle scp-like SSH URLs: git@github.com:user/repo.git
    if re.match(r"^git@github\.com:", github_url):
        path = github_url.split(":", 1)[1]
    else:
        parsed = urlparse(github_url)
        path = parsed.path.lstrip("/")

    parts = [part for part in path.split("/") if part]
    if len(parts) < 2:
        raise RepositoryError(f"Could not parse owner/repo from: {github_url}")

    owner = parts[0]
    repo = parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    return owner, repo


def extract_repo_name(github_url: str) -> str:
    """Extract repository name from GitHub URL.

    Args:
        github_url: GitHub URL.

    Returns:
        str: Repository name (e.g., 'john-doe-venmito').

    Examples:
        >>> extract_repo_name("https://github.com/user/repo-name.git")
        'repo-name'
        >>> extract_repo_name("git@github.com:user/my-project.git")
        'my-project'
    """
    _, repo = parse_github_owner_repo(github_url)
    return repo


def clone_repository(
    github_url: str, target_dir: Path = None, candidate_name: str = None
) -> Path:
    """Clone a GitHub repository using git.

    Args:
        github_url: GitHub repository URL.
        target_dir: Optional target directory. If None, uses CLONE_DIR.

    Returns:
        Path: Path to the cloned repository.

    Raises:
        RepositoryError: If cloning fails.
    """
    if target_dir is None:
        target_dir = ensure_clone_directory()
    target_dir = Path(target_dir).resolve()

    owner, repo = parse_github_owner_repo(github_url)
    owner_dir = _sanitize_path_component(candidate_name or owner)
    repo_dir = _sanitize_path_component(repo)
    clone_path = (target_dir / owner_dir / repo_dir).resolve()

    if not clone_path.is_relative_to(target_dir):
        raise RepositoryError(
            f"Unsafe clone path detected: {clone_path} is outside {target_dir}"
        )

    # If already exists, remove it for a fresh clone
    if clone_path.exists():
        if not clone_path.is_dir():
            raise RepositoryError(
                f"Clone path exists but is not a directory: {clone_path}"
            )
        import shutil

        shutil.rmtree(clone_path)

    try:
        # Use git clone
        result = subprocess.run(
            ["git", "clone", github_url, str(clone_path)],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minute timeout
        )

        if result.returncode != 0:
            raise RepositoryError(
                f"Failed to clone repository: {result.stderr}\n"
                f"Make sure you have access to the repository and git is configured."
            )

        return clone_path

    except subprocess.TimeoutExpired:
        raise RepositoryError("Repository cloning timed out (5 minutes).")
    except FileNotFoundError:
        raise RepositoryError(
            "Git is required for cloning repositories.\n"
            "Make sure it's installed and in your PATH."
        )


def get_repo_name_for_review(
    repo_input: str, candidate_name: str = None
) -> str:
    """Get a clean repository name for organizing reviews.

    Args:
        repo_input: Either a local path or GitHub URL.
        candidate_name: Optional candidate/owner name for organizing reviews.

    Returns:
        str: Clean repository name suitable for folder names.

    Examples:
        >>> get_repo_name_for_review("https://github.com/user/my-project")
        'user'
        >>> get_repo_name_for_review("/path/to/john-doe-submission", "john-doe")
        'john-doe'
    """
    if is_github_url(repo_input):
        owner, repo = parse_github_owner_repo(repo_input)
        owner_dir = _sanitize_path_component(candidate_name or owner)
        return owner_dir

    repo_path = Path(repo_input).resolve()
    if candidate_name:
        owner_dir = _sanitize_path_component(candidate_name)
        return owner_dir
    return _sanitize_path_component(repo_path.name)


def get_repository_path(
    repo_input: str, candidate_name: str = None
) -> Tuple[Path, bool]:
    """Get the repository path, cloning if necessary.

    Args:
        repo_input: Either a local path or GitHub URL.
        candidate_name: Optional candidate/owner name for organizing clones.

    Returns:
        Tuple[Path, bool]: (repository path, was_cloned)
            - repository path: Path to the repository
            - was_cloned: True if repository was cloned, False if local path

    Raises:
        RepositoryError: If repository cannot be accessed.
        FileNotFoundError: If local path doesn't exist.
    """
    if is_github_url(repo_input):
        # Clone the repository
        clone_path = clone_repository(repo_input, candidate_name=candidate_name)
        return clone_path, True
    else:
        # Treat as local path
        repo_path = Path(repo_input).resolve()

        if not repo_path.exists():
            raise FileNotFoundError(
                f"Local repository path does not exist: {repo_path}"
            )

        if not repo_path.is_dir():
            raise ValueError(f"Repository path must be a directory: {repo_path}")

        return repo_path, False


if __name__ == "__main__":
    """Test repository handling."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python repo_handler.py <github_url_or_path>")
        sys.exit(1)

    repo_input = sys.argv[1]

    try:
        repo_path, was_cloned = get_repository_path(repo_input)

        if was_cloned:
            print(f"✅ Repository cloned to: {repo_path}")
        else:
            print(f"✅ Using local repository: {repo_path}")

    except (RepositoryError, FileNotFoundError, ValueError) as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
