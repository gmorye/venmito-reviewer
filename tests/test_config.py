from src.config import load_settings


def test_load_settings_from_file(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "model: gpt-4\n"
        "output_root: reviews_out\n"
        "stream_default: true\n"
        "candidate_default: Jane\n"
        "extra_key: ignored\n"
    )

    settings = load_settings(str(config))

    assert settings.model == "gpt-4"
    assert settings.output_root == "reviews_out"
    assert settings.stream_default is True
    assert settings.candidate_default == "Jane"


def test_load_settings_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    settings = load_settings()

    assert settings.model is None
    assert settings.output_root == "reviews"
    assert settings.stream_default is False
    assert settings.candidate_default is None
