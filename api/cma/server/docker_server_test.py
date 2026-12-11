from types import SimpleNamespace

import pytest
from docker.errors import APIError, NotFound

from . import ServerNotFoundError
from .docker_server import get_server_by_id, is_container_relevant


def raising(error):
    """A stand-in for a client method that raises, so the test reads as data."""
    def call(*_args, **_kwargs):
        raise error
    return call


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
    def test_a_missing_container_raises_server_not_found():
        client = SimpleNamespace(
            containers=SimpleNamespace(get=raising(NotFound("no such container"))))

        with pytest.raises(ServerNotFoundError):
            get_server_by_id("gone", client=client)

    @staticmethod
    def test_other_docker_errors_still_propagate():
        client = SimpleNamespace(
            containers=SimpleNamespace(get=raising(APIError("daemon said no"))))

        with pytest.raises(APIError):
            get_server_by_id("any", client=client)
