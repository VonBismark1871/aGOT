from westeros_sim.application.queries.base import Query, QueryHandler


class _KnownCharacterQuery(Query):
    character_id: str


class _EchoHandler(QueryHandler[_KnownCharacterQuery, str]):
    def handle(self, query: _KnownCharacterQuery) -> str:
        return f"known:{query.character_id}"


def test_query_handler_returns_result() -> None:
    handler = _EchoHandler()
    result = handler.handle(_KnownCharacterQuery(character_id="corlys"))
    assert result == "known:corlys"


def test_query_is_frozen() -> None:
    query = _KnownCharacterQuery(character_id="corlys")
    import pydantic
    import pytest

    with pytest.raises(pydantic.ValidationError):
        query.character_id = "jacaerys"  # type: ignore[misc]
