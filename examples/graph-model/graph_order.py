from graphlib import CycleError, TopologicalSorter


def order_nodes(dependencies: dict[str, list[str]]) -> list[str]:
    """Order an external model's dependencies and reject cycles."""
    try:
        return list(TopologicalSorter(dependencies).static_order())
    except CycleError as exc:
        raise ValueError("dependency cycle") from exc
