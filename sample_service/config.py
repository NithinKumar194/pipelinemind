"""Settings, validated at startup so a missing variable fails with a clear message."""
import os

REQUIRED = ["DATABASE_URL"]


def load_config(env=None) -> dict:
    env = os.environ if env is None else env
    missing = [k for k in REQUIRED if not env.get(k)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    return {k: env[k] for k in REQUIRED}
