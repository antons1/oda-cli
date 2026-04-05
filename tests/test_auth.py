import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
import responses as rsps_lib

from oda.auth import save_session, load_session, login, get_session


class TestSaveSession:
    def test_writes_cookies_to_json(self, tmp_path):
        session = requests.Session()
        session.cookies.set("sessionid", "abc123")
        session.cookies.set("csrftoken", "xyz789")

        with patch("oda.auth.SESSION_FILE", tmp_path / "session.json"), \
             patch("oda.auth.CONFIG_DIR", tmp_path):
            save_session(session)

        data = json.loads((tmp_path / "session.json").read_text())
        assert data["sessionid"] == "abc123"
        assert data["csrftoken"] == "xyz789"

    def test_creates_dir_if_missing(self, tmp_path):
        config_dir = tmp_path / "subdir"
        session = requests.Session()
        session.cookies.set("sessionid", "abc")

        with patch("oda.auth.SESSION_FILE", config_dir / "session.json"), \
             patch("oda.auth.CONFIG_DIR", config_dir):
            save_session(session)

        assert (config_dir / "session.json").exists()

    def test_sets_file_permissions_to_600(self, tmp_path):
        session = requests.Session()
        session.cookies.set("sessionid", "abc")

        with patch("oda.auth.SESSION_FILE", tmp_path / "session.json"), \
             patch("oda.auth.CONFIG_DIR", tmp_path):
            save_session(session)

        permissions = oct((tmp_path / "session.json").stat().st_mode)[-3:]
        assert permissions == "600"

    def test_overwrites_existing_session(self, tmp_path):
        session_file = tmp_path / "session.json"
        session_file.write_text(json.dumps({"sessionid": "old"}))

        session = requests.Session()
        session.cookies.set("sessionid", "new123")

        with patch("oda.auth.SESSION_FILE", session_file), \
             patch("oda.auth.CONFIG_DIR", tmp_path):
            save_session(session)

        data = json.loads(session_file.read_text())
        assert data["sessionid"] == "new123"


class TestLoadSession:
    def test_returns_session_with_cookies(self, tmp_path):
        session_file = tmp_path / "session.json"
        session_file.write_text(json.dumps({"sessionid": "abc123", "csrftoken": "xyz"}))

        with patch("oda.auth.SESSION_FILE", session_file):
            session = load_session()

        assert session.cookies.get("sessionid") == "abc123"
        assert session.cookies.get("csrftoken") == "xyz"

    def test_session_has_standard_headers(self, tmp_path):
        session_file = tmp_path / "session.json"
        session_file.write_text(json.dumps({"sessionid": "abc"}))

        with patch("oda.auth.SESSION_FILE", session_file):
            session = load_session()

        assert session.headers["x-country"] == "no"
        assert session.headers["x-language"] == "nb"
        assert session.headers["x-client-app"] == "tienda-web"

    def test_exits_when_no_session_file(self, tmp_path):
        with patch("oda.auth.SESSION_FILE", tmp_path / "session.json"):
            with pytest.raises(SystemExit) as exc_info:
                load_session()
        assert exc_info.value.code == 1

    def test_exits_on_corrupted_session_file(self, tmp_path):
        session_file = tmp_path / "session.json"
        session_file.write_text("not valid json{{{")

        with patch("oda.auth.SESSION_FILE", session_file):
            with pytest.raises(SystemExit) as exc_info:
                load_session()
        assert exc_info.value.code == 1


class TestLogin:
    @rsps_lib.activate
    def test_gets_csrf_then_posts_login(self, tmp_path):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/no/user/login/", status=200,
                     headers={"Set-Cookie": "csrftoken=testcsrf; Path=/"})
        rsps_lib.add(rsps_lib.POST, "https://oda.com/api/v1/user/login/", status=200,
                     json={"id": 1, "email": "user@example.com"},
                     headers={"Set-Cookie": "sessionid=sess123; Path=/"})

        with patch("oda.auth.CONFIG_DIR", tmp_path), \
             patch("oda.auth.SESSION_FILE", tmp_path / "session.json"):
            login("user@example.com", "secret")

        assert len(rsps_lib.calls) == 2
        body = json.loads(rsps_lib.calls[1].request.body)
        assert body["username"] == "user@example.com"
        assert body["password"] == "secret"

    @rsps_lib.activate
    def test_login_sends_csrftoken_header(self, tmp_path):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/no/user/login/", status=200,
                     headers={"Set-Cookie": "csrftoken=testcsrf; Path=/"})
        rsps_lib.add(rsps_lib.POST, "https://oda.com/api/v1/user/login/", status=200,
                     json={}, headers={"Set-Cookie": "sessionid=sess123; Path=/"})

        with patch("oda.auth.CONFIG_DIR", tmp_path), \
             patch("oda.auth.SESSION_FILE", tmp_path / "session.json"):
            login("user@example.com", "secret")

        assert rsps_lib.calls[1].request.headers.get("x-csrftoken") == "testcsrf"

    @rsps_lib.activate
    def test_login_saves_session(self, tmp_path):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/no/user/login/", status=200,
                     headers={"Set-Cookie": "csrftoken=testcsrf; Path=/"})
        rsps_lib.add(rsps_lib.POST, "https://oda.com/api/v1/user/login/", status=200,
                     json={}, headers={"Set-Cookie": "sessionid=sess123; Path=/"})

        session_file = tmp_path / "session.json"
        with patch("oda.auth.CONFIG_DIR", tmp_path), \
             patch("oda.auth.SESSION_FILE", session_file):
            login("user@example.com", "secret")

        assert session_file.exists()

    @rsps_lib.activate
    def test_login_exits_on_failed_login_response(self, tmp_path):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/no/user/login/", status=200,
                     headers={"Set-Cookie": "csrftoken=testcsrf; Path=/"})
        rsps_lib.add(rsps_lib.POST, "https://oda.com/api/v1/user/login/", status=401,
                     json={"detail": "Invalid credentials"})

        with patch("oda.auth.CONFIG_DIR", tmp_path), \
             patch("oda.auth.SESSION_FILE", tmp_path / "session.json"):
            with pytest.raises(SystemExit) as exc_info:
                login("user@example.com", "wrongpass")

        assert exc_info.value.code == 1
        assert not (tmp_path / "session.json").exists()

    @rsps_lib.activate
    def test_login_exits_if_homepage_unreachable(self, tmp_path):
        rsps_lib.add(rsps_lib.GET, "https://oda.com/no/user/login/", status=503)

        with patch("oda.auth.CONFIG_DIR", tmp_path), \
             patch("oda.auth.SESSION_FILE", tmp_path / "session.json"):
            with pytest.raises(SystemExit) as exc_info:
                login("user@example.com", "secret")

        assert exc_info.value.code == 1


class TestGetSession:
    def test_returns_session_with_cookies_and_headers(self, tmp_path):
        session_file = tmp_path / "session.json"
        session_file.write_text(json.dumps({"sessionid": "abc123", "csrftoken": "xyz"}))

        with patch("oda.auth.SESSION_FILE", session_file):
            session = get_session()

        assert isinstance(session, requests.Session)
        assert session.cookies.get("sessionid") == "abc123"
        assert session.headers["x-country"] == "no"

    def test_exits_when_not_logged_in(self, tmp_path):
        with patch("oda.auth.SESSION_FILE", tmp_path / "session.json"):
            with pytest.raises(SystemExit):
                get_session()
