import json
import os
import sys
import tempfile
from pathlib import Path

import click
import requests

CONFIG_DIR = Path(
    os.environ.get("ODA_CONFIG_DIR", "~/.config/oda")
).expanduser()

SESSION_FILE = CONFIG_DIR / "session.json"

BASE_URL = "https://oda.com"

_STANDARD_HEADERS = {
    "x-country": "no",
    "x-language": "nb",
    "x-client-app": "tienda-web",
    "accept": "application/json",
}


def save_session(session: requests.Session) -> None:
    """Persist session cookies to disk with restricted permissions.

    Uses an atomic write (temp file + rename) to avoid a race window
    where the file exists but is not yet chmod-restricted.
    """
    CONFIG_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    cookies = dict(session.cookies)
    fd, tmp_path = tempfile.mkstemp(dir=CONFIG_DIR)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(cookies))
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, SESSION_FILE)
    except Exception:
        os.unlink(tmp_path)
        raise


def load_session() -> requests.Session:
    """Return a requests.Session with saved cookies and standard headers.

    Exits with code 1 if no session file exists or the file is unreadable.
    """
    if not SESSION_FILE.exists():
        click.echo("Not logged in. Run: oda login", err=True)
        sys.exit(1)

    try:
        cookies = json.loads(SESSION_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        click.echo("Session file is corrupted. Run: oda login", err=True)
        sys.exit(1)

    session = requests.Session()
    session.headers.update(_STANDARD_HEADERS)
    for name, value in cookies.items():
        session.cookies.set(name, value)
    return session


def login(email: str, password: str) -> requests.Session:
    """Authenticate with Oda, persist session cookies, and return the session."""
    session = requests.Session()
    session.headers.update(_STANDARD_HEADERS)

    # Step 1: GET homepage to receive csrftoken cookie
    resp = session.get(f"{BASE_URL}/")
    if not resp.ok:
        click.echo(f"Failed to reach Oda.no: {resp.status_code}", err=True)
        sys.exit(1)

    csrftoken = session.cookies.get("csrftoken", "")

    # Step 2: POST login with credentials and CSRF token
    resp = session.post(
        f"{BASE_URL}/api/v1/user/login/",
        json={"username": email, "password": password},
        headers={"x-csrftoken": csrftoken, "content-type": "application/json"},
    )
    if not resp.ok:
        click.echo(f"Login failed: {resp.status_code}", err=True)
        sys.exit(1)

    save_session(session)
    return session


def get_session() -> requests.Session:
    """Return an authenticated session using saved cookies."""
    return load_session()
