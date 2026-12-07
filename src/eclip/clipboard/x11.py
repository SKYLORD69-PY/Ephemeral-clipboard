"""X11 clipboard owner that advertises KDE's sensitive-content MIME type."""

from __future__ import annotations

import select
import threading
from typing import Any

from Xlib import X, Xatom, display, protocol

from . import ClipboardError

_owner: _SelectionOwner | None = None


class _SelectionOwner:
    def __init__(self, value: str) -> None:
        self._value = value.encode("utf-8")
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._error: Exception | None = None
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def start(self) -> None:
        self._thread.start()
        if not self._ready.wait(timeout=5):
            self._stop.set()
            raise ClipboardError("Could not start the KDE-aware X11 clipboard.")
        if self._error is not None:
            raise ClipboardError("Could not set the KDE-aware X11 clipboard.") from None

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1)

    def _serve(self) -> None:
        try:
            connection = display.Display()
            window = connection.screen().root.create_window(
                0,
                0,
                1,
                1,
                0,
                0,
                X.InputOnly,
                0,
            )
            clipboard = connection.intern_atom("CLIPBOARD")
            targets = connection.intern_atom("TARGETS")
            utf8_string = connection.intern_atom("UTF8_STRING")
            plain_text = connection.intern_atom("text/plain;charset=utf-8")
            password_hint = connection.intern_atom("x-kde-passwordManagerHint")
            window.set_selection_owner(clipboard, X.CurrentTime)
            connection.sync()
            if connection.get_selection_owner(clipboard) != window:
                raise OSError("clipboard ownership was rejected")
            self._ready.set()
            offered_targets = [targets, utf8_string, plain_text, Xatom.STRING, password_hint]

            while not self._stop.is_set():
                readable, _, _ = select.select([connection.fileno()], [], [], 0.1)
                if not readable:
                    continue
                while connection.pending_events():
                    event = connection.next_event()
                    if event.type == X.SelectionClear:
                        self._stop.set()
                    elif event.type == X.SelectionRequest:
                        self._handle_request(
                            connection,
                            event,
                            targets,
                            utf8_string,
                            plain_text,
                            password_hint,
                            offered_targets,
                        )

            connection.close()
        except Exception as error:
            self._error = error
            self._ready.set()

    def _handle_request(
        self,
        connection: Any,
        request: Any,
        targets: int,
        utf8_string: int,
        plain_text: int,
        password_hint: int,
        offered_targets: list[int],
    ) -> None:
        property_atom = request.property or request.target
        accepted = True
        requestor = connection.create_resource_object("window", request.requestor)
        if request.target == targets:
            requestor.change_property(property_atom, Xatom.ATOM, 32, offered_targets)
        elif request.target == password_hint:
            requestor.change_property(property_atom, password_hint, 8, b"secret")
        elif request.target in (utf8_string, plain_text):
            requestor.change_property(property_atom, request.target, 8, self._value)
        elif request.target == Xatom.STRING:
            try:
                value = self._value.decode("utf-8").encode("latin-1")
            except UnicodeError:
                accepted = False
            else:
                requestor.change_property(property_atom, Xatom.STRING, 8, value)
        else:
            accepted = False

        if not accepted:
            property_atom = X.NONE
        connection.send_event(
            request.requestor,
            protocol.event.SelectionNotify(
                time=request.time,
                requestor=request.requestor,
                selection=request.selection,
                target=request.target,
                property=property_atom,
            ),
        )
        connection.flush()


def write_text(value: str) -> None:
    global _owner
    if _owner is not None:
        _owner.stop()
    _owner = _SelectionOwner(value)
    _owner.start()


def stop_owner() -> None:
    global _owner
    if _owner is not None:
        _owner.stop()
        _owner = None
