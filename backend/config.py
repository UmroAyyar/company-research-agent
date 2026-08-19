from pathlib import Path

from dotenv import load_dotenv

BACKEND_ENV_PATH = Path(__file__).resolve().parent / ".env"


def load_backend_environment(env_path: Path = BACKEND_ENV_PATH) -> None:
    """Load backend-local configuration without replacing system variables."""
    load_dotenv(dotenv_path=env_path, override=False)
