"""Pure helpers for keyboard navigation in the Sightware UI."""


def move_selection(current: int | None, count: int, delta: int) -> int | None:
    """Move a selection by one or more rows, clamped to available results."""
    if count <= 0:
        return None
    if current is None:
        return 0 if delta >= 0 else count - 1
    return max(0, min(count - 1, current + delta))



def valid_window_geometry(value: object) -> bool:
    """Accept only a bounded Tk geometry string before restoring it."""
    import re
    return (isinstance(value, str)
            and re.fullmatch(r"[0-9]{3,5}x[0-9]{3,5}[+-][0-9]{1,6}[+-][0-9]{1,6}", value) is not None)
