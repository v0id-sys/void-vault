import asyncio
import base64
import hashlib
import socket
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import relay

SECRET = b"void:test-only-not-a-real-password"
DIGEST = hashlib.sha256(SECRET).hexdigest()
AUTH = base64.b64encode(SECRET).decode()

def request(host="example.com:443", auth=AUTH, method="CONNECT", extra=""):
    return (f"{method} {host} HTTP/1.1\r\nHost: {host}\r\nProxy-Authorization: Basic {auth}\r\n{extra}\r\n").encode()

class PolicyTests(unittest.TestCase):
    def test_valid_and_wrong_password(self):
        self.assertEqual(relay.parse_request(request(), DIGEST), "example.com")
        for raw in (request(auth="bogus"), request(auth=base64.b64encode(b"void:wrong").decode())):
            with self.assertRaises(relay.RelayError) as e:
                relay.parse_request(raw, DIGEST)
            self.assertEqual(e.exception.status, 407)
    def test_denies_unsafe_destinations_and_methods(self):
        for host in ["127.0.0.1:443", "169.254.169.254:443", "100.64.0.1:443", "10.0.0.1:443",
                     "192.168.1.1:443", "224.0.0.1:443", "0.0.0.0:443", "test.local:443",
                     "[::1]:443", "example.com:22", "foo@bar.com:443", "127.1:443"]:
            with self.subTest(host=host), self.assertRaises(relay.RelayError):
                relay.parse_request(request(host), DIGEST)
        for raw in (request(method="GET"), request(extra="Content-Length: 1\r\n"),
                    request(extra="Proxy-Authorization: Basic x\r\n")):
            with self.assertRaises(relay.RelayError):
                relay.parse_request(raw, DIGEST)
    def test_auth_required_before_destination_validation(self):
        with self.assertRaises(relay.RelayError) as e:
            relay.parse_request(request("169.254.169.254:443", auth="bad"), DIGEST)
        self.assertEqual(e.exception.status, 407)

class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_dns_rebinding_and_relay_self_blocked(self):
        fake=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("93.184.216.34",443)),
              (socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443))]
        with patch.object(asyncio.get_running_loop(), "getaddrinfo", new=AsyncMock(return_value=fake)):
            with self.assertRaises(relay.RelayError):
                await relay.resolve_public("example.com", {"1.1.1.1"})
        with self.assertRaises(relay.RelayError):
            await relay.resolve_public("1.1.1.1", {"1.1.1.1"})
    async def test_pins_resolved_public_address(self):
        with patch.object(relay, "resolve_public", new=AsyncMock(return_value=["93.184.216.34"])), patch.object(asyncio,"open_connection", new=AsyncMock(return_value=("reader","writer"))) as connect:
            self.assertEqual(await relay.open_destination("example.com",{"1.1.1.1"}),("reader","writer"))
            connect.assert_awaited_once_with("93.184.216.34",443,family=socket.AF_INET,flags=socket.AI_NUMERICHOST)
    async def test_real_tls_and_auth_gated_tunnel(self):
        with tempfile.TemporaryDirectory() as d:
            cert=Path(d)/"cert.pem";key=Path(d)/"key.pem"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=localhost",
                            "-addext","subjectAltName=DNS:localhost","-keyout",str(key),"-out",str(cert)],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            async def echo(reader,writer):
                data=await reader.read(32)
                writer.write(data[::-1]);await writer.drain()
                writer.close();await writer.wait_closed()
            upstream=await asyncio.start_server(echo,"127.0.0.1",0)
            port=upstream.sockets[0].getsockname()[1]
            async def fake_destination(host,blocked):
                # Only the test substitutes a local upstream. Production rejects local IPs.
                self.assertEqual(host,"example.com")
                return await asyncio.open_connection("127.0.0.1",port)
            relay_server=await asyncio.start_server(relay.Relay(DIGEST,{"1.1.1.1"}).handle,"127.0.0.1",0,
                ssl=relay.tls_context(cert,key),limit=relay.LIMIT)
            client_context=ssl.create_default_context(cafile=str(cert))
            relay_port=relay_server.sockets[0].getsockname()[1]
            async def client(raw):
                reader,writer=await asyncio.open_connection("127.0.0.1",relay_port,ssl=client_context,server_hostname="localhost")
                writer.write(raw);await writer.drain()
                answer=await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"),3)
                return reader,writer,answer
            async with upstream,relay_server:
                with patch.object(relay,"open_destination",new=AsyncMock(side_effect=fake_destination)) as connect:
                    r,w,answer=await client(request(auth="invalid"))
                    self.assertIn(b"407",answer)
                    connect.assert_not_awaited()
                    await relay.close_writer(w)
                    r,w,answer=await client(request())
                    self.assertIn(b"200",answer)
                    w.write(b"hello");await w.drain()
                    self.assertEqual(await asyncio.wait_for(r.readexactly(5),3),b"olleh")
                    await relay.close_writer(w)
                    connect.assert_awaited_once()
