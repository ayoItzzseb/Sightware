"""Pure helpers for keyboard navigation in the Sightware UI."""


def move_selection(current: int | None, count: int, delta: int) -> int | None:
    """Move a selection by one or more rows, clamped to available results."""
    if count <= 0:
        return None
    if current is None:
        return 0 if delta >= 0 else count - 1
    return max(0, min(count - 1, current + delta))
