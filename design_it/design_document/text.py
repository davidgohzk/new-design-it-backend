r"""The browser's idea of whitespace and of a line, which differ from Python's `\s`, `.` and strip()."""

_SPACES = "\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"

WS = f"[{_SPACES}]"
CHAR = "[^\n\r\u2028\u2029]"

_ALL_SPACES = _SPACES.replace("\u2000-\u200a", "".join(map(chr, range(0x2000, 0x200B))))


def trim(text: str) -> str:
    return text.strip(_ALL_SPACES)


def dedent(line: str, indent: str) -> str:
    return line[len(indent) :] if line.startswith(indent) else line.lstrip(_ALL_SPACES)
