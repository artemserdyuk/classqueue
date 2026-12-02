import os
import secrets
import sys
from pathlib import Path

SECRET_FILE = Path("/var/lib/classqueue/jwt-secret")


def main() -> None:
    command = sys.argv[1:]
    if not command:
        raise SystemExit("Expected a command to run.")

    if not os.environ.get("CLASSQUEUE_JWT_SECRET"):
        # Compose запускает migrate первым, поэтому он создаёт локальный ключ.
        if command[0] == "alembic" and not SECRET_FILE.exists():
            os.umask(0o077)
            temporary_file = SECRET_FILE.with_suffix(".tmp")
            temporary_file.write_text(secrets.token_hex(32), encoding="utf-8")
            temporary_file.replace(SECRET_FILE)

        os.environ["CLASSQUEUE_JWT_SECRET"] = SECRET_FILE.read_text(
            encoding="utf-8"
        ).strip()

    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
