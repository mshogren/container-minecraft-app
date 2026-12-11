from types import SimpleNamespace

import pytest
from docker.errors import APIError, NotFound

from . import ServerNotFoundError, docker_server
from .docker_server import is_container_relevant


class TestIsContainerRelevant:
    @staticmethod
    def test_is_container_relevant_with_no_container():
        actual = is_container_relevant(None, None)
        assert actual is False

    @staticmethod
    def test_is_container_relevant_with_container_with_no_image():
        container = SimpleNamespace()
        actual = is_container_relevant(container, None)  # type: ignore
        assert actual is False

    @staticmethod
    def test_is_container_relevant_with_matching_image_name():
        container = SimpleNamespace()
        container.image = "'image1:tag1'"
        actual = is_container_relevant(container, "image1")  # type: ignore
        assert actual is True

    @staticmethod
    def test_is_container_relevant_with_partial_matching_image_name():
        container = SimpleNamespace()
        container.image = "'image1:tag1'"
        actual = is_container_relevant(container, "age1")  # type: ignore
        assert actual is False

    @staticmethod
    def test_is_container_relevant_without_image_name():
        container = SimpleNamespace()
        container.image = "'image1:tag1'"
        actual = is_container_relevant(container, None)  # type: ignore
        assert actual is False


class TestGetServerById:
    @staticmethod
    def test_a_missing_container_raises_server_not_found(monkeypatch):
        def missing(*_args, **_kwargs):
            raise NotFound("no such container")

        monkeypatch.setattr(
            docker_server, "get_client",
            lambda: SimpleNamespace(containers=SimpleNamespace(get=missing)))

        with pytest.raises(ServerNotFoundError):
            docker_server.get_server_by_id("gone")

    @staticmethod
    def test_other_docker_errors_still_propagate(monkeypatch):
        def forbidden(*_args, **_kwargs):
            raise APIError("daemon said no")

        monkeypatch.setattr(
            docker_server, "get_client",
            lambda: SimpleNamespace(containers=SimpleNamespace(get=forbidden)))

        with pytest.raises(APIError):
            docker_server.get_server_by_id("any")
