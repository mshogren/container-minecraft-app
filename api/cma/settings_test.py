import pytest
from pydantic import ValidationError
from pytest import MonkeyPatch

from .settings import Settings

SETTINGS = ("DEFAULT_IMAGE", "ALLOWED_ORIGIN", "CURSEFORGE_API_KEY",
            "KUBERNETES_SERVICE_HOST", "KUBERNETES_NAMESPACE", "AUTHORITY",
            "CLIENT_ID", "CLIENT_SECRET")


@pytest.fixture(autouse=True)
def clean_settings():
    with MonkeyPatch.context() as env:
        for name in SETTINGS:
            env.delenv(name, raising=False)
        yield


class TestSettings:
    @staticmethod
    def test_defaults():
        settings = Settings()

        assert settings.default_image == "itzg/minecraft-server"
        assert settings.allowed_origin is None
        assert settings.curseforge_api_key == ""
        assert settings.kubernetes_service_host is None
        assert settings.kubernetes_namespace == "default"
        assert settings.authority == ""
        assert settings.client_id == ""
        assert settings.client_secret is None

    @staticmethod
    def test_reads_values_from_the_environment(monkeypatch):
        monkeypatch.setenv("AUTHORITY", "https://issuer.example/")
        monkeypatch.setenv("CLIENT_ID", "cma-client")
        monkeypatch.setenv("CLIENT_SECRET", "secret")
        monkeypatch.setenv("KUBERNETES_NAMESPACE", "minecraft")
        monkeypatch.setenv("KUBERNETES_SERVICE_HOST", "10.0.0.1")
        monkeypatch.setenv("ALLOWED_ORIGIN", "https://cma.example/")
        monkeypatch.setenv("CURSEFORGE_API_KEY", "key")
        monkeypatch.setenv("DEFAULT_IMAGE", "custom/image")

        settings = Settings()

        assert settings.authority == "https://issuer.example/"
        assert settings.client_id == "cma-client"
        assert settings.client_secret == "secret"
        assert settings.kubernetes_namespace == "minecraft"
        assert settings.kubernetes_service_host == "10.0.0.1"
        assert settings.allowed_origin == "https://cma.example/"
        assert settings.curseforge_api_key == "key"
        assert settings.default_image == "custom/image"

    @staticmethod
    def test_authority_without_client_id_fails(monkeypatch):
        monkeypatch.setenv("AUTHORITY", "https://issuer.example/")

        with pytest.raises(ValidationError):
            Settings()

    @staticmethod
    def test_authority_with_empty_client_id_fails(monkeypatch):
        monkeypatch.setenv("AUTHORITY", "https://issuer.example/")
        monkeypatch.setenv("CLIENT_ID", "")

        with pytest.raises(ValidationError):
            Settings()

    @staticmethod
    def test_client_id_without_authority_is_allowed(monkeypatch):
        monkeypatch.setenv("CLIENT_ID", "cma-client")

        assert Settings().client_id == "cma-client"

    @staticmethod
    def test_empty_authority_is_allowed(monkeypatch):
        monkeypatch.setenv("AUTHORITY", "")
        monkeypatch.setenv("CLIENT_ID", "")

        settings = Settings()

        assert settings.authority == ""
        assert settings.client_id == ""

    @staticmethod
    def test_authority_with_client_id_is_allowed(monkeypatch):
        monkeypatch.setenv("AUTHORITY", "https://issuer.example/")
        monkeypatch.setenv("CLIENT_ID", "cma-client")

        assert Settings().authority == "https://issuer.example/"
