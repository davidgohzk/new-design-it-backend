from collections.abc import Sequence


def unanimous[T](values: Sequence[T]) -> T | None:
    """The one value every run gave. Any disagreement means no verdict rather than a guess."""
    return values[0] if values and all(value == values[0] for value in values) else None
