import pytest

from .messages import CATALOG, catalog, describe


class TestCatalog:
    @staticmethod
    def test_reads_the_default_locale():
        assert CATALOG.name == "en.json"
        assert CATALOG.parent.name == "locale"
        assert CATALOG.exists()
        assert catalog()

    @staticmethod
    def test_returns_the_text_for_an_id():
        assert describe("schema.Port.description") == (
            "A port published by a Minecraft server container")

    @staticmethod
    def test_an_unknown_id_names_itself_in_the_error():
        with pytest.raises(KeyError) as error:
            describe("schema.Port.nonexistent")

        assert "schema.Port.nonexistent" in str(error.value)

    @staticmethod
    def test_every_id_is_a_non_empty_sentence():
        for message_id, text in catalog().items():
            assert message_id == message_id.strip()
            assert text == text.strip()
            assert text, f"{message_id} has no text"
