from fastapi.testclient import TestClient
import pytest

from src import api


@pytest.fixture()
def client():
    return TestClient(api.app)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_review_success(client, monkeypatch, tmp_path):
    captured = {}

    def fake_get_repository_path(repo_input, candidate_name=None):
        captured["repo_input"] = repo_input
        captured["candidate_name"] = candidate_name
        return tmp_path / "repo", True

    def fake_get_repo_name_for_review(repo_input, candidate_name=None):
        return "candidate"

    def fake_run_review(**kwargs):
        captured["run_review_kwargs"] = kwargs
        return "REPORT"

    monkeypatch.setattr(api, "get_repository_path", fake_get_repository_path)
    monkeypatch.setattr(api, "get_repo_name_for_review", fake_get_repo_name_for_review)
    monkeypatch.setattr(api, "run_review", fake_run_review)

    api.settings.output_root = "reviews"
    api.settings.model = "gpt-4"
    api.settings.candidate_default = "fallback"
    api.settings.stream_default = False

    response = client.post("/review", json={"repo_input": "/tmp/repo"})

    assert response.status_code == 200
    data = response.json()
    assert data["report"] == "REPORT"
    assert data["report_path"] == "reviews/candidate/review_report.md"
    assert data["repo_path"] == str(tmp_path / "repo")
    assert data["was_cloned"] is True

    assert captured["run_review_kwargs"]["quiet"] is True
    assert captured["run_review_kwargs"]["model"] == "gpt-4"


def test_review_bad_request(client, monkeypatch):
    def fake_get_repository_path(*_args, **_kwargs):
        raise api.RepositoryError("bad input")

    monkeypatch.setattr(api, "get_repository_path", fake_get_repository_path)

    response = client.post("/review", json={"repo_input": "/tmp/repo"})

    assert response.status_code == 400
    assert "bad input" in response.json()["detail"]


def test_review_server_error(client, monkeypatch, tmp_path):
    def fake_get_repository_path(*_args, **_kwargs):
        return tmp_path / "repo", False

    def fake_get_repo_name_for_review(*_args, **_kwargs):
        return "repo"

    def fake_run_review(**_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(api, "get_repository_path", fake_get_repository_path)
    monkeypatch.setattr(api, "get_repo_name_for_review", fake_get_repo_name_for_review)
    monkeypatch.setattr(api, "run_review", fake_run_review)

    response = client.post("/review", json={"repo_input": "/tmp/repo"})

    assert response.status_code == 500
    assert "boom" in response.json()["detail"]
