
import os
import secrets
import subprocess
import sys

from pathlib import Path

secret_file = Path("/app/runtime/jwt_secret")

if not secret_file.exists():
    fd = os.open(
        secret_file,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )

    with os.fdopen(fd, "w") as file:
        file.write(secrets.token_urlsafe(48))

subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    check=True
)

subprocess.run(
    [sys.executable, "seed.py"],
    check=True
)

print("Application initialization completed")
