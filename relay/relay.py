#!/usr/bin/env python3
"""Private, TLS-only CONNECT relay. Single owner; no HTTP forwarding or TLS interception."""
import argparse
import asyncio
import base64
import hashlib
import hmac
import ipaddress
import json
import re
import socket
import ssl
import sys
from pathlib import Path

LIMIT = 16 * 1024
HEADER_TIMEOUT = 10
CONNECT_TIMEOUT = 12
DRAIN_TIMEOUT = 20
IDLE_TIMEOUT = 120
TUNNEL_TIMEOUT = 3600
MAX_TUNNELS = 64
CHUNK = 32 * 1024
MAX_BYTES = 1024 * 1024 * 1024
LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z")
HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+\Z")
STATUS = {
    200: "Connection Established", 400: "Bad Request", 403: "Forbidden",
    405: "Method Not Allowed", 407: "Proxy Authentication Required",
    431: "Request Header Fields Too Large", 502: "Bad Gateway",
    503: "Service Unavailable",
}

class RelayError(Exception):
    def __init__(self, status):
        self.status = status

def public_ipv4(value):
    try:
        a = ipaddress.IPv4Address(value)
        return a.is_global and not (a.is_reserved or a.is_multicast or a.is_loopback or a.is_link_local or a.is_unspecified)
    except ipaddress.AddressValueError:
        return False

def parse_authority(value):
    # NULL allows HTTPS websites only. Restrict CONNECT to the conventional HTTPS port.
    if len(value) > 260 or value.count(":") != 1:
        raise RelayError(400)
    host, port = value.rsplit(":", 1)
    if port != "443":
        raise RelayError(403)
    host = host.lower().rstrip(".")
    if not host or len(host) > 253:
        raise RelayError(400)
    try:
        address = ipaddress.IPv4Address(host)
        if not public_ipv4(address):
            raise RelayError(403)
        return str(address)
    except ipaddress.AddressValueError:
        # No single-label internal names, no alternate IPv4 syntax or URL/userinfo.
        if "." not in host or all(c.isdigit() or c == "." for c in host):
            raise RelayError(403)
        if not all(LABEL.fullmatch(label) for label in host.split(".")):
            raise RelayError(400)
        if host.endswith((".localhost", ".local", ".internal", ".home.arpa", ".onion")):
            raise RelayError(403)
        return host

def parse_request(data, auth_digest):
    if len(data) > LIMIT or not data.endswith(b"\r\n\r\n"):
        raise RelayError(431 if len(data) > LIMIT else 400)
    try:
        lines = data[:-4].decode("ascii").split("\r\n")
    except UnicodeDecodeError:
        raise RelayError(400)
    parts = lines[0].split(" ")
    if len(parts) != 3 or parts[2] not in ("HTTP/1.0", "HTTP/1.1"):
        raise RelayError(400)
    method, authority, version = parts
    if method != "CONNECT":
        raise RelayError(405)
    headers = {}
    for line in lines[1:]:
        if ":" not in line or line[:1] in (" ", "\t"):
            raise RelayError(400)
        key, value = line.split(":", 1)
        key = key.lower()
        if not HEADER_NAME.fullmatch(key) or any(ord(c) < 32 and c != "\t" or ord(c) == 127 for c in value):
            raise RelayError(400)
        if key in headers:
            raise RelayError(400)
        headers[key] = value.strip()
    if "transfer-encoding" in headers or headers.get("content-length", "0") != "0":
        raise RelayError(400)
    # Check credentials before DNS or outbound socket creation.
    auth = headers.get("proxy-authorization", "").split(" ", 1)
    if len(auth) != 2 or auth[0].lower() != "basic":
        raise RelayError(407)
    try:
        decoded = base64.b64decode(auth[1], validate=True)
        if len(decoded) > 512:
            raise ValueError()
    except (ValueError, base64.binascii.Error):
        raise RelayError(407)
    if not hmac.compare_digest(hashlib.sha256(decoded).hexdigest(), auth_digest):
        raise RelayError(407)
    host = parse_authority(authority)
    if version == "HTTP/1.1" and "host" not in headers:
        raise RelayError(400)
    if "host" in headers and parse_authority(headers["host"]) != host:
        raise RelayError(400)
    return host

async def resolve_public(host, blocked):
    if public_ipv4(host):
        addresses = [host]
    else:
        # Limit to A records. Numeric addresses are pinned below; no DNS re-resolution.
        info = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
            host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
        ), CONNECT_TIMEOUT)
        addresses = list(dict.fromkeys(row[4][0] for row in info))
    if not addresses or len(addresses) > 32 or any(not public_ipv4(a) or a in blocked for a in addresses):
        raise RelayError(403)
    return addresses

async def open_destination(host, blocked):
    addresses = await resolve_public(host, blocked)
    end = asyncio.get_running_loop().time() + CONNECT_TIMEOUT
    for address in addresses:
        try:
            remaining = end - asyncio.get_running_loop().time()
            if remaining <= 0:
                break
            return await asyncio.wait_for(asyncio.open_connection(
                address, 443, family=socket.AF_INET, flags=socket.AI_NUMERICHOST
            ), remaining)
        except (OSError, asyncio.TimeoutError):
            pass
    raise RelayError(502)

async def close_writer(writer):
    if writer is None:
        return
    writer.close()
    try:
        await asyncio.wait_for(writer.wait_closed(), 2)
    except (OSError, asyncio.TimeoutError, ssl.SSLError):
        pass

async def respond(writer, status):
    extra = 'Proxy-Authenticate: Basic realm="V0ID Relay"\r\n' if status == 407 else ""
    suffix = "" if status == 200 else "Connection: close\r\nContent-Length: 0\r\n"
    writer.write(f"HTTP/1.1 {status} {STATUS[status]}\r\n{extra}{suffix}\r\n".encode("ascii"))
    await asyncio.wait_for(writer.drain(), DRAIN_TIMEOUT)

class Relay:
    def __init__(self, auth_digest, blocked, max_tunnels=MAX_TUNNELS):
        if not re.fullmatch(r"[0-9a-f]{64}", auth_digest):
            raise ValueError("A generated SHA-256 credential digest is required.")
        if not blocked or not all(public_ipv4(a) for a in blocked):
            raise ValueError("The relay's public IPv4 address must be blocked as a destination.")
        self.auth_digest = auth_digest
        self.blocked = frozenset(blocked)
        self.max_tunnels = max_tunnels
        self.active = 0

    async def handle(self, reader, writer):
        if self.active >= self.max_tunnels:
            try:
                await respond(writer, 503)
            except (OSError, asyncio.TimeoutError):
                pass
            finally:
                await close_writer(writer)
            return
        self.active += 1
        upstream_writer = None
        committed = False
        try:
            try:
                header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), HEADER_TIMEOUT)
            except asyncio.LimitOverrunError:
                raise RelayError(431)
            except (asyncio.IncompleteReadError, asyncio.TimeoutError):
                raise RelayError(400)
            host = parse_request(header, self.auth_digest)
            upstream_reader, upstream_writer = await open_destination(host, self.blocked)
            await respond(writer, 200)
            committed = True
            await self.tunnel(reader, writer, upstream_reader, upstream_writer)
        except RelayError as error:
            if not committed:
                try:
                    await respond(writer, error.status)
                except (OSError, asyncio.TimeoutError):
                    pass
        except (OSError, asyncio.TimeoutError, ssl.SSLError):
            if not committed:
                try:
                    await respond(writer, 502)
                except (OSError, asyncio.TimeoutError):
                    pass
        finally:
            await close_writer(upstream_writer)
            await close_writer(writer)
            self.active -= 1

    async def tunnel(self, a_reader, a_writer, b_reader, b_writer):
        remaining = MAX_BYTES
        async def pump(reader, writer):
            nonlocal remaining
            while True:
                data = await asyncio.wait_for(reader.read(CHUNK), IDLE_TIMEOUT)
                if not data:
                    return
                remaining -= len(data)
                if remaining < 0:
                    return
                writer.write(data)
                await asyncio.wait_for(writer.drain(), DRAIN_TIMEOUT)
        tasks = [asyncio.create_task(pump(a_reader, b_writer)), asyncio.create_task(pump(b_reader, a_writer))]
        try:
            done, _ = await asyncio.wait(tasks, timeout=TUNNEL_TIMEOUT, return_when=asyncio.FIRST_COMPLETED)
            # Retrieve exceptions without ever printing content, IPs or target names.
            for task in done:
                await task
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

def tls_context(cert, key):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.set_alpn_protocols(["http/1.1"])
    context.load_cert_chain(cert, key)
    return context

async def serve(config):
    relay = Relay(config["auth_sha256"], config["blocked_public_ipv4"])
    context = tls_context(config["certificate"], config["private_key"])
    server = await asyncio.start_server(relay.handle, host="0.0.0.0", port=443,
        family=socket.AF_INET, ssl=context, ssl_handshake_timeout=HEADER_TIMEOUT,
        ssl_shutdown_timeout=2, limit=LIMIT, backlog=64)
    print("V0ID relay ready: authenticated TLS CONNECT only; destination logs disabled.", flush=True)
    async with server:
        await server.serve_forever()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="/etc/void-relay/config.json")
    args = parser.parse_args()
    try:
        config = json.loads(Path(args.config).read_text())
        asyncio.run(serve(config))
    except KeyboardInterrupt:
        return 0
    except Exception:
        # No connection details or credentials in application logs.
        print("V0ID relay could not start. Check its TLS certificate, config and port.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
