"""Dijkstra pathfinding over the travel graph (docs/architecture.md §26).

Deliberately ignorant of terrain/weather/army-size cost modifiers (§26
lists them as later refinements) — for the vertical slice, edge weight is
just travel time in days for whichever mode is fastest (or the caller's
requested mode).
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class RouteEdge:
    id: str
    from_id: str
    to_id: str
    modes: tuple[str, ...]
    travel_days: Mapping[str, float]

    def days_for(self, mode: str | None) -> float | None:
        """Days to cross this edge by `mode`, or the fastest available
        mode if `mode` is None. `None` if `mode` isn't available here."""
        if mode is not None:
            return self.travel_days.get(mode) if mode in self.modes else None
        if not self.travel_days:
            return None
        return min(self.travel_days.values())

    def fastest_mode(self) -> str | None:
        if not self.travel_days:
            return None
        return min(self.travel_days, key=self.travel_days.get)  # type: ignore[arg-type]


@dataclass(frozen=True)
class RoutePlan:
    origin: str
    destination: str
    hops: tuple[str, ...]
    """Location ids visited in order, including origin and destination."""
    modes_used: tuple[str, ...]
    """The mode used for each edge in `hops` — one entry per hop minus one."""
    total_days: float


class RouteGraph:
    """An undirected graph of locations connected by `RouteEdge`s."""

    def __init__(self, edges: Iterable[RouteEdge]) -> None:
        self._adjacency: dict[str, list[RouteEdge]] = defaultdict(list)
        for edge in edges:
            self._adjacency[edge.from_id].append(edge)
            self._adjacency[edge.to_id].append(
                RouteEdge(edge.id, edge.to_id, edge.from_id, edge.modes, edge.travel_days)
            )

    def shortest_path(
        self, origin: str, destination: str, *, mode: str | None = None
    ) -> RoutePlan | None:
        """Dijkstra's algorithm. Returns `None` if `destination` is
        unreachable from `origin` (at all, or by `mode` specifically)."""
        if origin == destination:
            return RoutePlan(origin, destination, (origin,), (), 0.0)

        best_days: dict[str, float] = {origin: 0.0}
        best_path: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
            origin: ((origin,), ())
        }
        frontier: list[tuple[float, str]] = [(0.0, origin)]
        visited: set[str] = set()

        while frontier:
            days_so_far, node = heapq.heappop(frontier)
            if node in visited:
                continue
            visited.add(node)
            if node == destination:
                hops, modes_used = best_path[node]
                return RoutePlan(origin, destination, hops, modes_used, days_so_far)

            for edge in self._adjacency.get(node, ()):
                edge_days = edge.days_for(mode)
                if edge_days is None:
                    continue
                candidate_days = days_so_far + edge_days
                if candidate_days < best_days.get(edge.to_id, float("inf")):
                    best_days[edge.to_id] = candidate_days
                    prior_hops, prior_modes = best_path[node]
                    used_mode = mode if mode is not None else edge.fastest_mode()
                    best_path[edge.to_id] = (
                        (*prior_hops, edge.to_id),
                        (*prior_modes, used_mode),
                    )
                    heapq.heappush(frontier, (candidate_days, edge.to_id))

        return None
