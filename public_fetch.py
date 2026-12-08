"""Bounded public-web downloads with DNS pinning and per-redirect address checks."""
import http.client
import ipaddress
import socket
import ssl
import time
import zlib
from urllib.parse import urljoin, urlsplit

import requests

MAX_BYTES = 12 * 1024 * 1024


def search_target(url):
    """Validate a destination without fetching or guessing a provider's origin.

    Encrypted provider routes are not source identifiers. DNS is checked again
    by public_get immediately before any download, including every redirect.
    """
    if not isinstance(url, str) or any(ord(c) < 33 for c in url):
        return None
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or '').lower()
        if parsed.scheme not in {'http', 'https'} or not host or parsed.username or parsed.password:
            return None
        if parsed.port not in {None, 80, 443} or host in {'localhost', 'localhost.localdomain'} or host.endswith(('.localhost', '.local')):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            if '.' not in host:
                return None
        if host == 'search.brave.com' and parsed.path.startswith('/go/'):
            return None
        return url
    except ValueError:
        return None


def public_target(url):
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only public HTTP(S) source URLs are allowed.")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port not in {80, 443}:
        raise ValueError("Source URLs must use a standard web port.")
    host = parsed.hostname.encode("idna").decode("ascii")
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("Private, local, and reserved network sources are not allowed.")
    return parsed, host, port, addresses[0][4][0]


class PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, address, timeout):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self):
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class PinnedHTTPS(PinnedHTTP):
    def connect(self):
        super().connect()
        try:
            self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=self.host)
        except Exception:
            self.sock.close()
            raise


def public_get(url, timeout=15, headers=None, max_bytes=MAX_BYTES):
    deadline = time.monotonic() + max(1, timeout) * 2
    for _ in range(6):
        parsed, host, port, address = public_target(url)
        cls = PinnedHTTPS if parsed.scheme == "https" else PinnedHTTP
        connection = cls(host, port, address, timeout)
        try:
            target = (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
            safe_headers = {key: value for key, value in (headers or {}).items()
                            if key.lower() in {"user-agent", "accept", "accept-language"}}
            safe_headers["Accept-Encoding"] = "identity"
            connection.request("GET", target, headers=safe_headers)
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise ValueError("Source redirect has no destination.")
                url = urljoin(url, location)
                continue
            if response.status >= 400:
                raise ValueError(f"Source returned HTTP {response.status}.")
            length = response.getheader("Content-Length")
            if length and int(length) > max_bytes:
                raise ValueError("Source exceeds the 12 MB download limit.")
            content = bytearray()
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Source download time limit reached.")
                # The response may own the socket after a Connection: close header.
                chunk = response.read1(min(65536, max_bytes + 1 - len(content)))
                if not chunk:
                    break
                content.extend(chunk)
                if len(content) > max_bytes:
                    raise ValueError("Source exceeds the 12 MB download limit.")
            raw = bytes(content)
            encoding = response.getheader("Content-Encoding", "identity").lower()
            if encoding == "gzip":
                decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
                raw = decoder.decompress(raw, max_bytes + 1)
                if len(raw) > max_bytes or not decoder.eof or decoder.unused_data:
                    raise ValueError("Compressed source exceeds limits or is incomplete.")
            elif encoding not in {"identity", ""}:
                raise ValueError("Unsupported source transfer encoding.")
            result = requests.Response()
            result.status_code = response.status
            result.url = url
            result.headers.update(dict(response.getheaders()))
            result._content = raw
            result.encoding = requests.utils.get_encoding_from_headers(result.headers)
            return result
        finally:
            connection.close()
    raise ValueError("Source has too many redirects.")
