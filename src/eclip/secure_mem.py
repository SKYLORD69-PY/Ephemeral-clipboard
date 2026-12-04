"""Locked, zeroed storage for sensitive key material."""

from __future__ import annotations

import ctypes
import sys
import warnings
from types import TracebackType
from typing import cast

_lock_warning_emitted = False


def _lock_memory(address: int, size: int) -> bool:
    try:
        if sys.platform == "win32":
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            virtual_lock = kernel32.VirtualLock
            virtual_lock.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            virtual_lock.restype = ctypes.c_int
            return cast(int, virtual_lock(address, size)) != 0
        if sys.platform.startswith("linux"):
            libc = ctypes.CDLL(None, use_errno=True)
            mlock = libc.mlock
            mlock.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            mlock.restype = ctypes.c_int
            return cast(int, mlock(address, size)) == 0
    except (AttributeError, OSError):
        return False
    return False


def _unlock_memory(address: int, size: int) -> bool:
    try:
        if sys.platform == "win32":
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            virtual_unlock = kernel32.VirtualUnlock
            virtual_unlock.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            virtual_unlock.restype = ctypes.c_int
            return cast(int, virtual_unlock(address, size)) != 0
        if sys.platform.startswith("linux"):
            libc = ctypes.CDLL(None, use_errno=True)
            munlock = libc.munlock
            munlock.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            munlock.restype = ctypes.c_int
            return cast(int, munlock(address, size)) == 0
    except (AttributeError, OSError):
        return False
    return False


def _warn_lock_failure() -> None:
    global _lock_warning_emitted
    if not _lock_warning_emitted:
        _lock_warning_emitted = True
        warnings.warn(
            "Could not lock secure memory; key material may be paged to disk.",
            RuntimeWarning,
            stacklevel=3,
        )


class SecureBuffer:
    """A fixed-size ctypes buffer that is locked when possible and zeroed on close."""

    def __init__(self, value: bytes) -> None:
        if not value:
            raise ValueError("secure buffer must not be empty")

        self._size = len(value)
        self._buffer = ctypes.create_string_buffer(self._size)
        self._address = ctypes.addressof(self._buffer)
        ctypes.memmove(self._address, value, self._size)
        self._closed = False
        self._locked = _lock_memory(self._address, self._size)
        if not self._locked:
            _warn_lock_failure()

    @property
    def is_locked(self) -> bool:
        """Whether the operating system locked this buffer in memory."""
        return self._locked

    def copy_bytes(self) -> bytes:
        """Return a temporary immutable copy for APIs that require bytes."""
        self._ensure_open()
        return ctypes.string_at(self._address, self._size)

    def close(self) -> None:
        """Zero the buffer and unlock it if it was successfully locked."""
        if not self._closed:
            ctypes.memset(self._address, 0, self._size)
            self._closed = True
        if self._locked and not _unlock_memory(self._address, self._size):
            raise OSError("could not unlock secure memory")
        self._locked = False

    def __enter__(self) -> SecureBuffer:
        self._ensure_open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _ensure_open(self) -> None:
        if self._closed:
            raise ValueError("secure buffer is closed")
