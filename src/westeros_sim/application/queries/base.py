"""Query and QueryHandler contracts (docs/architecture.md §39).

A `Query` never opens a `WorldTransaction` for writing and a `QueryHandler`
must never call `WorldTransaction.commit`/`append_event` — read and write
are different call paths on purpose, so it is structurally impossible for
an MCP query tool to mutate state.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pydantic


class Query(pydantic.BaseModel):
    """A read-only request for information the caller is entitled to see."""

    model_config = pydantic.ConfigDict(frozen=True)


class QueryHandler[TQuery: Query, TResult](ABC):
    @abstractmethod
    def handle(self, query: TQuery) -> TResult: ...
