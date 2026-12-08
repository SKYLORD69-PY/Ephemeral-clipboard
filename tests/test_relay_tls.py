import json
import ssl
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import pytest_asyncio
import websockets
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from eclip.protocol import VERSION
from eclip.relay import Relay


@pytest.fixture
def tls_contexts(tmp_path: Path) -> tuple[ssl.SSLContext, ssl.SSLContext]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(private_key, hashes.SHA256())
    )
    certificate_path = tmp_path / "localhost.pem"
    key_path = tmp_path / "localhost-key.pem"
    certificate_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )

    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(certificate_path, key_path)
    client_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client_context.load_verify_locations(cafile=str(certificate_path))
    return server_context, client_context


@pytest_asyncio.fixture
async def tls_relay(
    tls_contexts: tuple[ssl.SSLContext, ssl.SSLContext],
) -> AsyncIterator[tuple[str, ssl.SSLContext]]:
    server_context, client_context = tls_contexts
    relay = Relay()
    async with websockets.serve(relay.handler, "localhost", 0, ssl=server_context) as server:
        port = server.sockets[0].getsockname()[1]
        yield f"wss://localhost:{port}", client_context


@pytest.mark.asyncio
async def test_relay_accepts_authenticated_wss(
    tls_relay: tuple[str, ssl.SSLContext],
) -> None:
    url, client_context = tls_relay
    async with websockets.connect(url, ssl=client_context) as websocket:
        await websocket.send(json.dumps({"action": "claim", "version": VERSION}))
        response = json.loads(await websocket.recv())

    assert response["type"] == "claimed"
    assert isinstance(response["nameplate"], str)


@pytest.mark.asyncio
async def test_plain_ws_is_rejected_by_tls_relay(
    tls_relay: tuple[str, ssl.SSLContext],
) -> None:
    url, _ = tls_relay
    plain_url = url.replace("wss://", "ws://", 1)

    with pytest.raises((OSError, websockets.exceptions.WebSocketException)):
        async with websockets.connect(plain_url):
            pytest.fail("the TLS relay must reject a plain WebSocket connection")
