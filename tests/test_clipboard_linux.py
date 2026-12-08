import subprocess

import pytest

from eclip.clipboard import ClipboardError
from eclip.clipboard import linux as linux_clipboard


def test_wayland_write_sends_text_on_stdin_without_capturing_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[list[str], bytes | None, int]] = []
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr("eclip.clipboard.linux.shutil.which", lambda tool: f"/bin/{tool}")

    def run(
        args: list[str],
        *,
        input: bytes | None,
        stdout: int,
        stderr: int,
        check: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append((args, input, stdout))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr("eclip.clipboard.linux.subprocess.run", run)
    linux_clipboard.write_text("demo secret")

    # A captured stdout would hang: wl-copy's background server keeps the pipe open.
    assert calls == [
        (
            ["/bin/wl-copy", "--type", "text/plain;charset=utf-8"],
            b"demo secret",
            subprocess.DEVNULL,
        )
    ]


def test_wayland_read_preserves_newlines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setattr("eclip.clipboard.linux.shutil.which", lambda tool: f"/bin/{tool}")
    calls: list[list[str]] = []

    def run(
        args: list[str],
        *,
        input: bytes | None,
        stdout: int,
        stderr: int,
        check: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout=b"secret\n")

    monkeypatch.setattr("eclip.clipboard.linux.subprocess.run", run)

    assert linux_clipboard.read_text() == "secret\n"
    assert calls == [["/bin/wl-paste", "--no-newline"]]


def test_x11_uses_xclip_utf8_target(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr("eclip.clipboard.linux.shutil.which", lambda tool: f"/bin/{tool}")
    calls: list[tuple[list[str], bytes | None]] = []

    def run(
        args: list[str],
        *,
        input: bytes | None,
        stdout: int,
        stderr: int,
        check: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append((args, input))
        return subprocess.CompletedProcess(args, 0, stdout=b"")

    monkeypatch.setattr("eclip.clipboard.linux.subprocess.run", run)
    linux_clipboard.write_text("secret")

    assert calls == [(["/bin/xclip", "-selection", "clipboard", "-in"], b"secret")]


def test_kde_x11_uses_mime_aware_clipboard_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("Xlib")
    writes: list[str] = []
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr("eclip.clipboard.linux._is_kde_session", lambda: True)
    monkeypatch.setattr("eclip.clipboard.x11.write_text", writes.append)

    linux_clipboard.write_text("secret")

    assert writes == ["secret"]


def test_missing_wayland_tool_suggests_package_manager_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setattr("eclip.clipboard.linux.shutil.which", lambda tool: None)

    with pytest.raises(ClipboardError, match=r"wl-clipboard.*sudo apt install wl-clipboard"):
        linux_clipboard.write_text("secret")
