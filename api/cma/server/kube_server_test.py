from types import SimpleNamespace

import pytest
from kubernetes.client import ApiException

from . import ServerNotFoundError
from .kube_server import KubernetesServer, parse_deployment


def raising(error):
    """A stand-in for a client method that raises, so the test reads as data."""
    def call(*_args, **_kwargs):
        raise error
    return call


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
    def test_missing_deployment_raises_server_not_found():
        client = SimpleNamespace(
            read_namespaced_deployment=raising(
                ApiException(status=404, reason="Not Found")))

        with pytest.raises(ServerNotFoundError):
            KubernetesServer(user=None, client=client).get_server("gone")

    @staticmethod
    def test_other_api_errors_still_propagate():
        client = SimpleNamespace(
            read_namespaced_deployment=raising(
                ApiException(status=403, reason="Forbidden")))

        with pytest.raises(ApiException):
            KubernetesServer(user=None, client=client).get_server("denied")
