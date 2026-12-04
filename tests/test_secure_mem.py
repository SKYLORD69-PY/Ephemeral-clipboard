import ctypes
import warnings

import pytest

from eclip import secure_mem
from eclip.secure_mem import SecureBuffer


def test_context_manager_zeroes_and_unlocks_buffer(monkeypatch: pytest.MonkeyPatch) -> None:
    unlocked: list[tuple[int, int]] = []

    def record_unlock(address: int, size: int) -> bool:
        unlocked.append((address, size))
        return True

    monkeypatch.setattr(secure_mem, "_lock_memory", lambda address, size: True)
    monkeypatch.setattr(secure_mem, "_unlock_memory", record_unlock)
    buffer = SecureBuffer(b"secret-key")
    address = ctypes.addressof(buffer._buffer)

    with buffer as entered:
        assert entered.copy_bytes() == b"secret-key"
        assert entered.is_locked

    assert ctypes.string_at(address, len(b"secret-key")) == bytes(len(b"secret-key"))
    assert unlocked == [(address, len(b"secret-key"))]
    with pytest.raises(ValueError, match="closed"):
        buffer.copy_bytes()


def test_lock_failure_warns_only_once_without_exposing_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(secure_mem, "_lock_memory", lambda address, size: False)
    monkeypatch.setattr(secure_mem, "_lock_warning_emitted", False)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        first = SecureBuffer(b"first-secret")
        second = SecureBuffer(b"second-secret")

    assert not first.is_locked
    assert not second.is_locked
    assert len(caught) == 1
    assert "key material may be paged" in str(caught[0].message)
    assert "secret" not in str(caught[0].message)
    first.close()
    second.close()


def test_empty_buffer_is_rejected() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        SecureBuffer(b"")


def test_failed_unlock_can_be_retried_after_zeroing(monkeypatch: pytest.MonkeyPatch) -> None:
    unlock_results = iter((False, True))
    monkeypatch.setattr(secure_mem, "_lock_memory", lambda address, size: True)
    monkeypatch.setattr(
        secure_mem,
        "_unlock_memory",
        lambda address, size: next(unlock_results),
    )
    buffer = SecureBuffer(b"secret-key")
    address = ctypes.addressof(buffer._buffer)

    with pytest.raises(OSError, match="could not unlock"):
        buffer.close()

    assert ctypes.string_at(address, len(b"secret-key")) == bytes(len(b"secret-key"))
    buffer.close()
    assert not buffer.is_locked
