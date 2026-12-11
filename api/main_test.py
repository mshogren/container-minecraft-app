import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from pytest import MonkeyPatch

import main

# The settings /config.js reads. A test clears them so it sees only what it sets,
# and does so inside a MonkeyPatch context so the change is undone on exit.
SETTINGS = ("AUTHORITY", "CLIENT_ID", "CLIENT_SECRET", "ALLOWED_ORIGIN")


def without_settings(env: MonkeyPatch) -> MonkeyPatch:
    for name in SETTINGS:
        env.delenv(name, raising=False)
    return env


class TestConfig:
    @staticmethod
    def test_returns_the_settings_as_json():
        with MonkeyPatch.context() as env:
            without_settings(env).setenv("AUTHORITY", "https://login.example/")
            env.setenv("CLIENT_ID", "client-123")

            body = json.loads(main.config().body)

            assert body == {
                "authority": "https://login.example/",
                "client_id": "client-123",
            }

    @staticmethod
    def test_includes_the_secret_when_set():
        with MonkeyPatch.context() as env:
            without_settings(env).setenv("AUTHORITY", "https://login.example/")
            env.setenv("CLIENT_ID", "client-123")
            env.setenv("CLIENT_SECRET", "s3cret")

            body = json.loads(main.config().body)

            assert body["client_secret"] == "s3cret"

    @staticmethod
    def test_a_value_containing_a_quote_is_still_valid_json():
        with MonkeyPatch.context() as env:
            without_settings(env).setenv("AUTHORITY", 'https://example/with"quote')
            env.setenv("CLIENT_ID", "client-123")

            body = json.loads(main.config().body)

            assert body["authority"] == 'https://example/with"quote'


class TestStatic:
    @staticmethod
    def test_serves_index_html_for_spa_routes():
        response = main.static("servers")
        assert Path(response.path).name == "index.html"

    @staticmethod
    def test_serves_index_html_for_a_resource_without_a_dot():
        # a path whose last segment has no extension is an SPA route, so this
        # never reaches the filesystem at all
        response = main.static("/etc/passwd")
        assert Path(response.path).name == "index.html"

    @staticmethod
    def test_serves_a_file_inside_the_app():
        response = main.static("package.json")
        assert Path(response.path).name == "package.json"
        assert Path(response.path).parent == main.APP_PATH

    @staticmethod
    @pytest.mark.parametrize("resource", [
        "../api/pyproject.toml",
        "../../api/pyproject.toml",
        "../../../etc/passwd",
        "assets/../../api/pyproject.toml",
        "/etc/passwd.json",
        "..",
        ".",
    ])
    def test_rejects_paths_outside_the_app(resource):
        with pytest.raises(HTTPException) as exception:
            main.static(resource)
        assert exception.value.status_code == 404
