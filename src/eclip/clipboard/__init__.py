"""Native clipboard operations for supported desktop platforms."""

import sys


class ClipboardError(Exception):
    """Raised when the native clipboard cannot be accessed safely."""


def read_text() -> str:
    if sys.platform == "win32":
        from .windows import read_text as read_windows

        return read_windows()
    if sys.platform.startswith("linux"):
        from .linux import read_text as read_linux

        return read_linux()
    raise ClipboardError("Clipboard access is supported only on Windows and Linux.")


def write_text(value: str) -> None:
    if sys.platform == "win32":
        from .windows import write_text as write_windows

        write_windows(value)
        return
    if sys.platform.startswith("linux"):
        from .linux import write_text as write_linux

        write_linux(value)
        return
    raise ClipboardError("Clipboard access is supported only on Windows and Linux.")


def clear_text() -> None:
    if sys.platform == "win32":
        from .windows import write_text as write_windows

        write_windows("")
        return
    if sys.platform.startswith("linux"):
        from .linux import clear_text as clear_linux

        clear_linux()
        return
    raise ClipboardError("Clipboard access is supported only on Windows and Linux.")
