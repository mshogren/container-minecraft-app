import json
from pathlib import Path

import pytest
from fastapi import HTTPException, Request
from pytest import MonkeyPatch

import main
from cma.auth import AuthError
from cma.server.docker_server import DockerServer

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


def make_request(authorization=None):
    headers = []
    if authorization is not None:
        headers.append((b"authorization", authorization.encode()))
    return Request({"type": "http", "method": "POST", "path": "/graphql",
                    "headers": headers})


class TestContext:
    @staticmethod
    def test_without_authority_skips_authentication():
        with MonkeyPatch.context() as env:
            without_settings(env)
            env.delenv("KUBERNETES_SERVICE_HOST", raising=False)

            context = main.custom_context_dependency(make_request())

        assert context.user is None
        assert isinstance(context.server_helper, DockerServer)
        assert context.server_helper.user is None

    @staticmethod
    def test_missing_authorization_header_returns_401():
        with MonkeyPatch.context() as env:
            without_settings(env).setenv(
                "AUTHORITY", "https://issuer.example/")
            env.setenv("CLIENT_ID", "cma-client")

            with pytest.raises(HTTPException) as exception:
                main.custom_context_dependency(make_request())

        assert exception.value.status_code == 401
        assert exception.value.detail["code"] == "authorization_header_missing"

    @staticmethod
    def test_invalid_authorization_header_returns_401():
        with MonkeyPatch.context() as env:
            without_settings(env).setenv(
                "AUTHORITY", "https://issuer.example/")
            env.setenv("CLIENT_ID", "cma-client")

            with pytest.raises(HTTPException) as exception:
                main.custom_context_dependency(make_request("Basic abc"))

        assert exception.value.status_code == 401
        assert exception.value.detail["code"] == "invalid_header"

    @staticmethod
    def test_invalid_token_returns_401(monkeypatch):
        def raise_auth_error(*_args):
            raise AuthError({"code": "token_expired",
                             "description": "token is expired"}, 401)

        monkeypatch.setattr(main, "get_payload", raise_auth_error)
        with MonkeyPatch.context() as env:
            without_settings(env).setenv(
                "AUTHORITY", "https://issuer.example/")
            env.setenv("CLIENT_ID", "cma-client")

            with pytest.raises(HTTPException) as exception:
                main.custom_context_dependency(make_request("Bearer token"))

        assert exception.value.status_code == 401
        assert exception.value.detail["code"] == "token_expired"

    @staticmethod
    def test_metadata_outage_returns_503(monkeypatch):
        def raise_auth_error(*_args):
            raise AuthError({"code": "metadata_unavailable",
                             "description": "unavailable"}, 503)

        monkeypatch.setattr(main, "get_payload", raise_auth_error)
        with MonkeyPatch.context() as env:
            without_settings(env).setenv(
                "AUTHORITY", "https://issuer.example/")
            env.setenv("CLIENT_ID", "cma-client")

            with pytest.raises(HTTPException) as exception:
                main.custom_context_dependency(make_request("Bearer token"))

        assert exception.value.status_code == 503

    @staticmethod
    def test_valid_token_builds_the_user(monkeypatch):
        calls = []

        def fake_payload(token, authority, audience):
            calls.append((token, authority, audience))
            return {"iss": authority, "aud": audience, "sub": "user-1",
                    "name": "Test User"}

        monkeypatch.setattr(main, "get_payload", fake_payload)
        with MonkeyPatch.context() as env:
            without_settings(env).setenv(
                "AUTHORITY", "https://issuer.example/")
            env.setenv("CLIENT_ID", "cma-client")
            env.delenv("KUBERNETES_SERVICE_HOST", raising=False)

            context = main.custom_context_dependency(
                make_request("Bearer abc"))

        assert calls == [("abc", "https://issuer.example/", "cma-client")]
        assert context.user["sub"] == "user-1"
        assert isinstance(context.server_helper, DockerServer)
        assert context.server_helper.user.sub == "user-1"
        assert context.server_helper.user.iss == "https://issuer.example/"
