"""Production entry point; migrations are invoked as a separate task."""
import os
import subprocess
import sys

from app.database_url import normalized_database_url


def database_url(environ):
    value = environ.get("DATABASE_URL")
    if not value:
        raise ValueError("DATABASE_URL es obligatoria.")
    return normalized_database_url(value).render_as_string(hide_password=False)


def main():
    os.environ["DATABASE_URL"] = database_url(os.environ)
    if sys.argv[1:] == ["migrate"]:
        return subprocess.call([sys.executable, "-m", "alembic", "upgrade", "head"])
    os.execvp(sys.executable, [sys.executable, "-m", "uvicorn", "app.production:app",
                             "--host", "0.0.0.0", "--port", os.environ.get("PORT", "8000")])


if __name__ == "__main__":
    sys.exit(main())
