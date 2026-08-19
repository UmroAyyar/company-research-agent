import os

from backend.config import load_backend_environment


def test_backend_env_loads_missing_values_without_overwriting_system_values(
    tmp_path, monkeypatch
):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "OPENAI_API_KEY=from-dotenv\nDOTENV_TEST_ONLY=loaded\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENAI_API_KEY", "from-system")
    monkeypatch.delenv("DOTENV_TEST_ONLY", raising=False)

    load_backend_environment(env_path)

    assert os.environ["OPENAI_API_KEY"] == "from-system"
    assert os.environ["DOTENV_TEST_ONLY"] == "loaded"
