def count(text: str) -> int:
    """Return a rough token estimate of four characters per token."""
    return max(1, (len(text) + 3) // 4)
