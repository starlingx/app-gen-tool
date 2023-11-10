"""Module for common methods accross entire codebase."""


def to_camel_case(s: str) -> str:
    """Convert String to camel case."""
    return s[0].lower() + s.title().replace('_', '')[1:] if s else s
