import pytest
from pydantic import ValidationError

from .model import EnvironmentModel, TypeEnum


class TestEnvironmentModel:
    @staticmethod
    def test_parses_paper_type_and_default_version():
        actual = EnvironmentModel(TYPE="PAPER")

        assert actual.type == TypeEnum.PAPER
        assert actual.version == "latest"

    @staticmethod
    def test_parses_each_supported_type():
        for server_type in TypeEnum:
            actual = EnvironmentModel(
                TYPE=server_type.value, VERSION="1.21.10")

            assert actual.type == server_type
            assert actual.version == "1.21.10"

    @staticmethod
    def test_rejects_unknown_type():
        with pytest.raises(ValidationError):
            EnvironmentModel(TYPE="NOT_A_SERVER_TYPE")
