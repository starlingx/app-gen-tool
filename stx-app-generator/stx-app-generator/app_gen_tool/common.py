"""Module for common methods accross entire codebase."""


def to_camel_case(s: str) -> str:
    """Convert String to camel case."""
    return s[0].lower() + s.title().replace('_', '')[1:] if s else s


def uppercase_name(name: str) -> str:
    '''Function that transform all letters of a name in uppercase'''

    return name.upper().replace(" ", "_").replace("-", "_")
