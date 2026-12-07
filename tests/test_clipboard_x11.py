import pytest


class FakeRequestor:
    def __init__(self) -> None:
        self.properties: list[tuple[int, int, int, bytes | list[int]]] = []

    def change_property(
        self,
        property_atom: int,
        property_type: int,
        format_bits: int,
        data: bytes | list[int],
    ) -> None:
        self.properties.append((property_atom, property_type, format_bits, data))


class FakeConnection:
    def __init__(self) -> None:
        self.requestor = FakeRequestor()
        self.sent_event: object | None = None

    def create_resource_object(self, resource_type: str, resource_id: int) -> FakeRequestor:
        assert resource_type == "window"
        assert resource_id == 42
        return self.requestor

    def send_event(self, destination: int, event: object) -> None:
        assert destination == 42
        self.sent_event = event

    def flush(self) -> None:
        pass


def test_kde_mime_advertises_and_serves_secret_hint() -> None:
    pytest.importorskip("Xlib")
    import eclip.clipboard.x11 as x11

    owner = x11._SelectionOwner("clipboard value")
    connection = FakeConnection()
    request = type(
        "SelectionRequest",
        (),
        {
            "property": 15,
            "target": 14,
            "requestor": 42,
            "selection": 7,
            "time": 1,
        },
    )()

    owner._handle_request(
        connection,
        request,
        targets=10,
        utf8_string=11,
        plain_text=12,
        password_hint=14,
        offered_targets=[10, 11, 12, 13, 14],
    )

    assert connection.requestor.properties == [(15, 14, 8, b"secret")]
    assert connection.sent_event is not None
