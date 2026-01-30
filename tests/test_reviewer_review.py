import asyncio

import pytest

from src import reviewer


HEADER = "# Venmito Data Engineering Project - Review Report"


class _Event:
    def __init__(self, event_type, data=None):
        self.type = event_type
        self.data = data


class _EventData:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


class _FakeSession:
    def __init__(self, event_plan):
        self._event_plan = list(event_plan)
        self._handler = None
        self.sent_prompts = []
        self.destroyed = False

    def on(self, handler):
        self._handler = handler

    async def send(self, payload):
        self.sent_prompts.append(payload)
        events = self._event_plan.pop(0)
        for event in events:
            self._handler(event)
        await asyncio.sleep(0)

    async def destroy(self):
        self.destroyed = True


class _FakeClient:
    def __init__(self, session):
        self._session = session
        self.started = False
        self.stopped = False
        self.config = None

    async def start(self):
        self.started = True

    async def stop(self):
        self.stopped = True

    async def create_session(self, config):
        self.config = config
        return self._session


@pytest.mark.asyncio
async def test_review_repository_success(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    output_file = tmp_path / "out.md"

    event_plan = [
        [
            _Event(
                "TOOL_EXECUTION_START",
                _EventData(tool_name="read_file", arguments={"path": "file.py"}),
            ),
            _Event("TOOL_EXECUTION_COMPLETE"),
            _Event(
                "ASSISTANT_MESSAGE_DELTA",
                _EventData(delta_content="PART1 "),
            ),
            _Event(
                "ASSISTANT_MESSAGE",
                _EventData(content=f"{HEADER}\nFINAL REPORT"),
            ),
            _Event("SESSION_IDLE"),
        ]
    ]

    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)
    monkeypatch.setattr(reviewer, "convert_report_to_pdf", lambda *_args, **_kwargs: None)

    report = await reviewer.review_repository(
        repo_path=str(repo_dir),
        repo_name="repo",
        model="gpt-4",
        output_file=str(output_file),
        quiet=False,
    )

    assert "Repository: repo" in report
    assert "FINAL REPORT" in report
    assert output_file.read_text().strip() == report.strip()
    assert fake_client.started is True
    assert fake_client.stopped is True
    assert fake_client.config is not None
    assert fake_client.config.get("model") == "gpt-4"
    assert session.destroyed is True


@pytest.mark.asyncio
async def test_review_repository_retry_on_empty_response(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    event_plan = [
        [_Event("SESSION_IDLE")],
        [
            _Event("ASSISTANT_MESSAGE", _EventData(content=f"{HEADER}\nRETRY OK")),
            _Event("SESSION_IDLE"),
        ],
    ]

    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)
    monkeypatch.setattr(reviewer, "convert_report_to_pdf", lambda *_args, **_kwargs: None)

    report = await reviewer.review_repository(
        repo_path=str(repo_dir),
        repo_name="repo",
        model=None,
        output_file=str(tmp_path / "out.md"),
        quiet=True,
    )

    assert "RETRY OK" in report
    assert len(session.sent_prompts) == 2


@pytest.mark.asyncio
async def test_review_repository_invalid_path(tmp_path):
    missing = tmp_path / "missing"
    with pytest.raises(FileNotFoundError):
        await reviewer.review_repository(
            repo_path=str(missing),
            repo_name="repo",
            model=None,
            output_file=None,
            quiet=True,
        )


@pytest.mark.asyncio
async def test_review_repository_path_not_dir(tmp_path):
    file_path = tmp_path / "file.txt"
    file_path.write_text("data")

    with pytest.raises(ValueError):
        await reviewer.review_repository(
            repo_path=str(file_path),
            repo_name="repo",
            model=None,
            output_file=None,
            quiet=True,
        )


@pytest.mark.asyncio
async def test_review_repository_timeout_no_response(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    event_plan = [[]]
    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)

    async def fake_wait_for(_awaitable, timeout):  # noqa: ARG001
        raise asyncio.TimeoutError()

    monkeypatch.setattr(reviewer.asyncio, "wait_for", fake_wait_for)

    with pytest.raises(Exception) as exc:
        await reviewer.review_repository(
            repo_path=str(repo_dir),
            repo_name="repo",
            model=None,
            output_file=str(tmp_path / "out.md"),
            quiet=True,
        )

    assert "No response received from Copilot" in str(exc.value)


@pytest.mark.asyncio
async def test_review_repository_timeout_missing_idle(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    event_plan = [
        [_Event("ASSISTANT_MESSAGE_DELTA", _EventData(delta_content=f"{HEADER}\nHi"))]
    ]
    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)

    async def fake_wait_for(_awaitable, timeout):  # noqa: ARG001
        raise asyncio.TimeoutError()

    monkeypatch.setattr(reviewer.asyncio, "wait_for", fake_wait_for)

    with pytest.raises(Exception) as exc:
        await reviewer.review_repository(
            repo_path=str(repo_dir),
            repo_name="repo",
            model=None,
            output_file=str(tmp_path / "out.md"),
            quiet=True,
        )

    assert "Copilot did not signal completion" in str(exc.value)


@pytest.mark.asyncio
async def test_review_repository_default_output_file(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    monkeypatch.chdir(tmp_path)

    event_plan = [
        [
            _Event("ASSISTANT_MESSAGE", _EventData(content=f"{HEADER}\nOK")),
            _Event("SESSION_IDLE"),
        ]
    ]

    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)
    monkeypatch.setattr(reviewer, "convert_report_to_pdf", lambda *_args, **_kwargs: None)

    report = await reviewer.review_repository(
        repo_path=str(repo_dir),
        repo_name="repo",
        model=None,
        output_file=None,
        quiet=True,
    )

    output_path = tmp_path / "reviews" / "repo" / "review_report.md"
    assert output_path.exists()
    assert "OK" in report


@pytest.mark.asyncio
async def test_review_repository_tool_execution_variants(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    class _BadArgs:
        def __bool__(self):
            return True

    long_command = "cd /tmp && " + ("x" * 60)
    event_plan = [
        [
            _Event(
                "TOOL_EXECUTION_START",
                _EventData(tool_name="bash", arguments={"command": long_command}),
            ),
            _Event(
                "TOOL_EXECUTION_START",
                _EventData(tool_name="grep", arguments={"pattern": "p" * 40}),
            ),
            _Event(
                "TOOL_EXECUTION_START",
                _EventData(tool_name="fallback", arguments={"value": "v" * 60}),
            ),
            _Event(
                "TOOL_EXECUTION_START",
                _EventData(tool_name="oops", arguments=_BadArgs()),
            ),
            _Event("TOOL_EXECUTION_COMPLETE"),
            _Event("ASSISTANT_MESSAGE", _EventData(content=f"{HEADER}\nREPORT")),
            _Event("SESSION_IDLE"),
        ]
    ]

    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)
    monkeypatch.setattr(reviewer, "convert_report_to_pdf", lambda *_args, **_kwargs: None)

    report = await reviewer.review_repository(
        repo_path=str(repo_dir),
        repo_name="repo",
        model=None,
        output_file=str(tmp_path / "out.md"),
        quiet=False,
    )

    assert "REPORT" in report


@pytest.mark.asyncio
async def test_review_repository_exhausts_retries(tmp_path, monkeypatch):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    event_plan = [
        [_Event("SESSION_IDLE")],
        [_Event("SESSION_IDLE")],
    ]

    session = _FakeSession(event_plan)
    fake_client = _FakeClient(session)
    monkeypatch.setattr(reviewer, "CopilotClient", lambda: fake_client)

    with pytest.raises(Exception) as exc:
        await reviewer.review_repository(
            repo_path=str(repo_dir),
            repo_name="repo",
            model=None,
            output_file=str(tmp_path / "out.md"),
            quiet=True,
        )

    assert "Copilot returned an empty response" in str(exc.value)


def test_run_review(monkeypatch):
    async def _fake_review(*args, **kwargs):
        return "ok"

    def _fake_run(coro):
        return "ok"

    monkeypatch.setattr(reviewer, "review_repository", _fake_review)
    monkeypatch.setattr(reviewer.asyncio, "run", _fake_run)

    assert (
        reviewer.run_review(
            repo_path="/tmp/repo",
            repo_name="repo",
            model=None,
            output_file=None,
            quiet=True,
        )
        == "ok"
    )
