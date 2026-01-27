from pathlib import Path

import pytest

from src import reviewer


def test_load_review_guidelines_success():
    guidelines = reviewer.load_review_guidelines()
    assert "".join(guidelines.split()) != ""


def test_load_review_guidelines_missing(monkeypatch):
    real_exists = Path.exists

    def fake_exists(self):
        if self.name == "review_guidelines.md":
            return False
        return real_exists(self)

    monkeypatch.setattr(Path, "exists", fake_exists)

    with pytest.raises(FileNotFoundError):
        reviewer.load_review_guidelines()


def test_generate_report(monkeypatch, tmp_path):
    class _FakeDateTime:
        @classmethod
        def now(cls):
            class _FakeNow:
                def strftime(self, _fmt):
                    return "2024-01-02 03:04:05"

            return _FakeNow()

    monkeypatch.setattr(reviewer, "datetime", _FakeDateTime)

    report = reviewer.generate_report(
        repo_path=str(tmp_path / "repo"),
        model="gpt-4",
        review_content="CONTENT",
    )

    assert "Repository: repo" in report
    assert "Reviewer: GitHub Copilot (gpt-4)" in report
    assert "Date: 2024-01-02 03:04:05" in report
    assert report.strip().endswith("CONTENT")
