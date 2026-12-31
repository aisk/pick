"""Text helpers that measure strings in terminal columns, not code points."""

import re
import textwrap
import unicodedata


def display_width(text: str) -> int:
    """Return the number of terminal columns *text* occupies."""
    width = 0
    for char in text:
        if unicodedata.category(char) in ("Cc", "Cf", "Mn", "Me"):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("F", "W") else 1
    return width


def truncate(text: str, max_width: int) -> str:
    """Return the longest prefix of *text* that fits in *max_width* columns."""
    width = 0
    for i, char in enumerate(text):
        width += display_width(char)
        if width > max_width:
            return text[:i]
    return text


def wrap(text: str, max_width: int, *, drop_whitespace: bool = True) -> list[str]:
    """Like textwrap.wrap(), but *max_width* is in terminal columns."""
    max_width = max(max_width, 1)
    text = re.sub(r"[\n\v\f\r]", " ", text.expandtabs())
    # Use the same word boundaries as textwrap, reversed to pop from the end.
    chunks = [c for c in textwrap.TextWrapper.wordsep_re.split(text) if c][::-1]

    lines: list[str] = []
    while chunks:
        if drop_whitespace and lines and chunks[-1].isspace():
            chunks.pop()
        line = ""
        while chunks and display_width(line + chunks[-1]) <= max_width:
            line += chunks.pop()
        # The next chunk doesn't fit on any line, so fill this one and split it.
        if chunks and display_width(chunks[-1]) > max_width:
            chunk = chunks.pop()
            head = truncate(chunk, max_width - display_width(line))
            if not line and not head:
                head = chunk[0]  # always make progress
            line += head
            if chunk[len(head):]:
                chunks.append(chunk[len(head):])
        if drop_whitespace:
            line = line.rstrip()
        if line:
            lines.append(line)
    return lines
