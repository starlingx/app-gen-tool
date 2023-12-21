"""Module for common methods accross entire codebase."""


def to_camel_case(s: str) -> str:
    """Convert String to camel case.

    Args:
        s (str): String that will be converted to camel case.

    Returns:
        str: String converted to camel case.
    """
    return s[0].lower() + s.title().replace('_', '')[1:] if s else s


def uppercase_name(name: str) -> str:
    """Transform all letters of a name in uppercase.

    Args:
        name (str): String that will be converted to uppercase.

    Returns:
        str: String converted to uppercase.
    """
    return name.upper().replace(" ", "_").replace("-", "_")
