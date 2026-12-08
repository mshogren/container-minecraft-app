from types import SimpleNamespace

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
