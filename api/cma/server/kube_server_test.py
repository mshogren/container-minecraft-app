from types import SimpleNamespace

import pytest
from kubernetes.client import ApiException

from . import ServerNotFoundError, kube_server
from .kube_server import parse_deployment


def deployment(labels, environment=None):
    return SimpleNamespace(
        metadata=SimpleNamespace(name="cypress-vanilla-test", labels=labels,
                                 creation_timestamp=None),
        status=SimpleNamespace(
            conditions=[], available_replicas=0),
        spec=SimpleNamespace(template=SimpleNamespace(spec=SimpleNamespace(
            containers=[SimpleNamespace(
                image="itzg/minecraft-server:latest", env=environment)]))))


class TestParseDeployment:
    # A Deployment created by add_server has no labels when the request is
    # anonymous; Kubernetes omits the empty map, so metadata.labels is None.
    @staticmethod
    def test_parse_deployment_without_labels():
        server = parse_deployment(deployment(None))

        assert server.owner == ""
        assert server.id == "cypress-vanilla-test"

    @staticmethod
    def test_parse_deployment_with_owner_label():
        server = parse_deployment(
            deployment({"container-minecraft-app.owner.name": "Michael"}))

        assert server.owner == "Michael"


class TestGetServerNotFound:
    @staticmethod
    def test_missing_deployment_raises_server_not_found(monkeypatch):
        def missing(*_args, **_kwargs):
            raise ApiException(status=404, reason="Not Found")

        monkeypatch.setattr(kube_server, "get_client",
                            lambda: SimpleNamespace(read_namespaced_deployment=missing))

        with pytest.raises(ServerNotFoundError):
            kube_server.KubernetesServer(user=None).get_server("gone")

    @staticmethod
    def test_other_api_errors_still_propagate(monkeypatch):
        def forbidden(*_args, **_kwargs):
            raise ApiException(status=403, reason="Forbidden")

        monkeypatch.setattr(kube_server, "get_client",
                            lambda: SimpleNamespace(read_namespaced_deployment=forbidden))

        with pytest.raises(ApiException):
            kube_server.KubernetesServer(user=None).get_server("denied")
