from pathlib import Path
from secrets import token_hex
from shutil import copyfile

from dotenv import dotenv_values, set_key


def main() -> None:
    env_path = Path(".env")

    if not env_path.exists():
        copyfile(".env.example", env_path)

    # Preserve the signing key across restarts and repeated make dev calls.
    if not dotenv_values(env_path).get("CLASSQUEUE_JWT_SECRET"):
        set_key(str(env_path), "CLASSQUEUE_JWT_SECRET", token_hex(32))


if __name__ == "__main__":
    main()
