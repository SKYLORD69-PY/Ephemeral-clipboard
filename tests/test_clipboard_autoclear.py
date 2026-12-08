import asyncio

import pytest

import eclip.client as client


@pytest.mark.asyncio
async def test_auto_clear_waits_30_seconds_and_clears_only_matching_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    waits: list[float] = []
    cleared: list[bool] = []
    monkeypatch.setattr(client, "_CLIPBOARD_CLEAR_SECONDS", 30)

    async def record_wait(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr("eclip.client.asyncio.sleep", record_wait)
    monkeypatch.setattr("eclip.client.clipboard.read_text", lambda: "sëcret")
    monkeypatch.setattr("eclip.client.clipboard.clear_text", lambda: cleared.append(True))

    await client._clear_clipboard_after_delay("sëcret")

    assert waits == [30]
    assert cleared == [True]


@pytest.mark.asyncio
async def test_auto_clear_keeps_a_newer_clipboard_value(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(client, "_CLIPBOARD_CLEAR_SECONDS", 0)
    monkeypatch.setattr("eclip.client.clipboard.read_text", lambda: "new user text")
    monkeypatch.setattr(
        "eclip.client.clipboard.clear_text",
        lambda: pytest.fail("new clipboard contents must not be cleared"),
    )

    await client._clear_clipboard_after_delay("received secret")

    assert "leaving it untouched" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_auto_clear_surfaces_clipboard_read_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from eclip.clipboard import ClipboardError

    def fail_read() -> str:
        raise ClipboardError

    monkeypatch.setattr("eclip.client.clipboard.read_text", fail_read)
    monkeypatch.setattr(
        "eclip.client.clipboard.clear_text",
        lambda: pytest.fail("clipboard read failure must not clear anything"),
    )

    with pytest.raises(client.ClientError, match="not cleared"):
        await client._clear_clipboard_after_delay("secret")


@pytest.mark.asyncio
async def test_ctrl_c_during_the_wait_still_clears_matching_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cleared: list[bool] = []
    monkeypatch.setattr(client, "_CLIPBOARD_CLEAR_SECONDS", 30)
    monkeypatch.setattr("eclip.client.clipboard.read_text", lambda: "secret")
    monkeypatch.setattr("eclip.client.clipboard.clear_text", lambda: cleared.append(True))

    wait = asyncio.create_task(client._clear_clipboard_after_delay("secret"))
    await asyncio.sleep(0)
    wait.cancel()

    with pytest.raises(asyncio.CancelledError):
        await wait
    assert cleared == [True]
