from click.testing import CliRunner

import main


def test_cli_success(monkeypatch, tmp_path):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    def fake_get_repository_path(repo_input, candidate_name=None):
        return repo_dir, False

    def fake_get_repo_name_for_review(repo_input, candidate_name=None):
        return "repo"

    def fake_run_review(**kwargs):
        return "REPORT"

    monkeypatch.setattr(main, "get_repository_path", fake_get_repository_path)
    monkeypatch.setattr(main, "get_repo_name_for_review", fake_get_repo_name_for_review)
    monkeypatch.setattr(main, "run_review", fake_run_review)

    runner = CliRunner()
    result = runner.invoke(main.cli, [str(repo_dir)])

    assert result.exit_code == 0


def test_cli_success_cloned(monkeypatch, tmp_path):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    def fake_get_repository_path(repo_input, candidate_name=None):
        return repo_dir, True

    def fake_get_repo_name_for_review(repo_input, candidate_name=None):
        return "repo"

    def fake_run_review(**kwargs):
        return "REPORT"

    monkeypatch.setattr(main, "get_repository_path", fake_get_repository_path)
    monkeypatch.setattr(main, "get_repo_name_for_review", fake_get_repo_name_for_review)
    monkeypatch.setattr(main, "run_review", fake_run_review)

    runner = CliRunner()
    result = runner.invoke(main.cli, [str(repo_dir)])

    assert result.exit_code == 0


def test_cli_repository_error(monkeypatch):
    def fake_get_repository_path(*_args, **_kwargs):
        raise main.RepositoryError("boom")

    monkeypatch.setattr(main, "get_repository_path", fake_get_repository_path)

    runner = CliRunner()
    result = runner.invoke(main.cli, ["/tmp/repo"])

    assert result.exit_code == 1


def test_cli_file_not_found(monkeypatch):
    def fake_get_repository_path(*_args, **_kwargs):
        raise FileNotFoundError("missing")

    monkeypatch.setattr(main, "get_repository_path", fake_get_repository_path)

    runner = CliRunner()
    result = runner.invoke(main.cli, ["/tmp/repo"])

    assert result.exit_code == 1


def test_cli_value_error(monkeypatch):
    def fake_get_repository_path(*_args, **_kwargs):
        raise ValueError("bad")

    monkeypatch.setattr(main, "get_repository_path", fake_get_repository_path)

    runner = CliRunner()
    result = runner.invoke(main.cli, ["/tmp/repo"])

    assert result.exit_code == 1


def test_cli_unexpected_error_stream_print_exception(monkeypatch, tmp_path):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    called = {"value": False}

    def fake_get_repository_path(repo_input, candidate_name=None):
        return repo_dir, False

    def fake_get_repo_name_for_review(repo_input, candidate_name=None):
        return "repo"

    def fake_run_review(**kwargs):
        raise RuntimeError("boom")

    def fake_print_exception():
        called["value"] = True

    monkeypatch.setattr(main, "get_repository_path", fake_get_repository_path)
    monkeypatch.setattr(main, "get_repo_name_for_review", fake_get_repo_name_for_review)
    monkeypatch.setattr(main, "run_review", fake_run_review)
    monkeypatch.setattr(main.console, "print_exception", fake_print_exception)

    runner = CliRunner()
    result = runner.invoke(main.cli, [str(repo_dir), "--stream"])

    assert result.exit_code == 1
    assert called["value"] is True
