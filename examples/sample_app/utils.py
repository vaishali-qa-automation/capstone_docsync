"""Helper functions for the sample application."""


def add(x, y=1):
    """Add two numbers.

    The second number is optional.
    """
    return x + y


def greet(name: str) -> str:
    """Return a greeting."""
    return f"Hello, {name}"


def _internal():
    """Private helpers are not documented."""


def normalise(value, *extra, strict=False):
    return value
