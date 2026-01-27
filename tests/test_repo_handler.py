import subprocess
from pathlib import Path

import pytest

from src import repo_handler as rh


def test_is_github_url_variants():
    assert rh.is_github_url("https://github.com/user/repo") is True
    assert rh.is_github_url("ssh://github.com/user/repo") is True
    assert rh.is_github_url("git@github.com:user/repo.git") is True
    assert rh.is_github_url("https://gitlab.com/user/repo") is False
    assert rh.is_github_url("not a url") is False


def test_ensure_clone_directory_creates(tmp_path, monkeypatch):
    clone_root = tmp_path / "candidate_repos"
    monkeypatch.setattr(rh, "CLONE_DIR", clone_root)

    result = rh.ensure_clone_directory()

    assert result == clone_root
    assert clone_root.exists()


def test_parse_github_owner_repo_https():
    owner, repo = rh.parse_github_owner_repo("https://github.com/user/repo.git")
    assert owner == "user"
    assert repo == "repo"


def test_parse_github_owner_repo_ssh():
    owner, repo = rh.parse_github_owner_repo("git@github.com:user/repo.git")
    assert owner == "user"
    assert repo == "repo"


def test_parse_github_owner_repo_invalid():
    with pytest.raises(rh.RepositoryError):
        rh.parse_github_owner_repo("https://github.com/user")


def test_sanitize_path_component():
    assert rh._sanitize_path_component("valid-name") == "valid-name"
    assert rh._sanitize_path_component("John Doe") == "John_Doe"
    with pytest.raises(rh.RepositoryError):
        rh._sanitize_path_component("...")


def test_get_repo_name_for_review_local_and_candidate(tmp_path):
    repo_dir = tmp_path / "My Repo"
    repo_dir.mkdir()
    assert rh.get_repo_name_for_review(str(repo_dir)) == "My_Repo"
    assert (
        rh.get_repo_name_for_review(str(repo_dir), candidate_name="Jane Doe")
        == "Jane_Doe"
    )


def test_get_repo_name_for_review_github():
    assert (
        rh.get_repo_name_for_review("https://github.com/user/repo") == "user"
    )
    assert (
        rh.get_repo_name_for_review(
            "https://github.com/user/repo", candidate_name="candidate"
        )
        == "candidate"
    )


def test_validate_local_repo_path_errors(tmp_path):
    missing = tmp_path / "missing"
    with pytest.raises(FileNotFoundError):
        rh._validate_local_repo_path(str(missing))

    file_path = tmp_path / "file.txt"
    file_path.write_text("data")
    with pytest.raises(ValueError):
        rh._validate_local_repo_path(str(file_path))


def test_get_repository_path_local(tmp_path):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    resolved, was_cloned = rh.get_repository_path(str(repo_dir))
    assert resolved == repo_dir.resolve()
    assert was_cloned is False


def test_get_repository_path_github(monkeypatch, tmp_path):
    expected_path = tmp_path / "user" / "repo"

    def fake_clone(url, candidate_name=None, target_dir=None):
        assert url == "https://github.com/user/repo"
        assert candidate_name == "candidate"
        return expected_path

    monkeypatch.setattr(rh, "clone_repository", fake_clone)

    resolved, was_cloned = rh.get_repository_path(
        "https://github.com/user/repo", candidate_name="candidate"
    )

    assert resolved == expected_path
    assert was_cloned is True


def test_clone_repository_success(tmp_path, monkeypatch):
    calls = []

    def fake_run(cmd, capture_output, text, timeout):
        calls.append(cmd)
        class Result:
            returncode = 0
            stderr = ""
        return Result()

    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    clone_path = rh.clone_repository(
        "https://github.com/user/repo.git", target_dir=tmp_path
    )

    assert clone_path == (tmp_path / "user" / "repo")
    assert calls and calls[0][:2] == ["git", "clone"]


def test_clone_repository_uses_default_target_dir(tmp_path, monkeypatch):
    def fake_ensure_clone_directory():
        return tmp_path

    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            returncode = 0
            stderr = ""

        return Result()

    monkeypatch.setattr(rh, "ensure_clone_directory", fake_ensure_clone_directory)
    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    clone_path = rh.clone_repository("https://github.com/user/repo")

    assert clone_path == tmp_path / "user" / "repo"


def test_clone_repository_existing_dir_removed(tmp_path, monkeypatch):
    clone_path = tmp_path / "user" / "repo"
    clone_path.mkdir(parents=True)
    (clone_path / "old.txt").write_text("old")

    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            returncode = 0
            stderr = ""
        return Result()

    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    result = rh.clone_repository(
        "https://github.com/user/repo", target_dir=tmp_path
    )

    assert result == clone_path
    assert not clone_path.exists()


def test_clone_repository_existing_not_dir(tmp_path, monkeypatch):
    clone_path = tmp_path / "user" / "repo"
    clone_path.parent.mkdir(parents=True)
    clone_path.write_text("not a dir")

    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            returncode = 0
            stderr = ""

        return Result()

    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    with pytest.raises(rh.RepositoryError):
        rh.clone_repository("https://github.com/user/repo", target_dir=tmp_path)


def test_clone_repository_unsafe_path(monkeypatch, tmp_path):
    def fake_is_relative_to(self, other):  # noqa: ARG001
        return False

    monkeypatch.setattr(Path, "is_relative_to", fake_is_relative_to)

    with pytest.raises(rh.RepositoryError):
        rh.clone_repository("https://github.com/user/repo", target_dir=tmp_path)


def test_clone_repository_failure(monkeypatch, tmp_path):
    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            returncode = 1
            stderr = "boom"
        return Result()

    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    with pytest.raises(rh.RepositoryError):
        rh.clone_repository("https://github.com/user/repo", target_dir=tmp_path)


def test_clone_repository_timeout(monkeypatch, tmp_path):
    def fake_run(cmd, capture_output, text, timeout):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout)

    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    with pytest.raises(rh.RepositoryError):
        rh.clone_repository("https://github.com/user/repo", target_dir=tmp_path)


def test_clone_repository_missing_git(monkeypatch, tmp_path):
    def fake_run(cmd, capture_output, text, timeout):
        raise FileNotFoundError()

    monkeypatch.setattr(rh.subprocess, "run", fake_run)

    with pytest.raises(rh.RepositoryError):
        rh.clone_repository("https://github.com/user/repo", target_dir=tmp_path)
