import os
from pathlib import Path
from secrets import token_urlsafe


def create_local_environment(path: Path) -> None:
    password = token_urlsafe(32)
    values = {
        "SECRET_KEY": token_urlsafe(48),
        "POSTGRES_PASSWORD": password,
        "DATABASE_URL": f"postgresql://hookkeeper:{password}@127.0.0.1:55432/hookkeeper",
        "INTERNAL_RECEIVER_TOKEN": token_urlsafe(32),
        "DEMO_SOURCE_SECRET": token_urlsafe(32),
        "DJANGO_SETTINGS_MODULE": "backend.configuration.settings",
    }
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write("".join(f"{name}={value}\n" for name, value in values.items()))


if __name__ == "__main__":
    create_local_environment(Path(".env"))
    print("Created .env with local-only credentials. Existing files are never overwritten.")
