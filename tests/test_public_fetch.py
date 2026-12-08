import gzip
import socket
import unittest
from unittest.mock import Mock, patch
from public_fetch import public_get, public_target, PinnedHTTP, PinnedHTTPS


def dns(address):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]


class PublicFetchTests(unittest.TestCase):
    def test_private_and_metadata_networks_are_blocked(self):
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1", "100.64.0.1", "::1", "::ffff:127.0.0.1"):
            with self.subTest(address=address), patch("public_fetch.socket.getaddrinfo", return_value=dns(address)):
                with self.assertRaises(ValueError):
                    public_target("https://example.org/source")
        with patch("public_fetch.socket.getaddrinfo", return_value=dns("8.8.8.8")+dns("127.0.0.1")):
            with self.assertRaises(ValueError):
                public_target("https://mixed.example/")

    def test_non_web_urls_ports_and_credentials_are_blocked(self):
        for url in ("file:///etc/passwd", "https://user:secret@example.org", "http://example.org:9000", "ftp://example.org"):
            with self.assertRaises(ValueError):
                public_target(url)

    def test_connection_uses_vetted_ip_and_original_tls_name(self):
        with patch("public_fetch.socket.create_connection") as create, patch("public_fetch.ssl.create_default_context") as context:
            connection = PinnedHTTPS("archive.example", 443, "8.8.8.8", 15)
            connection.connect()
            create.assert_called_once_with(("8.8.8.8", 443), 15)
            context.return_value.wrap_socket.assert_called_once_with(create.return_value, server_hostname="archive.example")

    def test_redirect_destination_is_revalidated(self):
        response = Mock(status=302)
        response.getheader.return_value = "http://169.254.169.254/latest/meta-data"
        with patch("public_fetch.socket.getaddrinfo", side_effect=[dns("8.8.8.8"), dns("169.254.169.254")]), patch("public_fetch.PinnedHTTPS") as connection:
            connection.return_value.getresponse.return_value = response
            with self.assertRaises(ValueError):
                public_get("https://example.org/")
            connection.return_value.close.assert_called_once()

    def test_stream_and_compressed_size_limits(self):
        for body, encoding in ((b"x"*101, "identity"), (gzip.compress(b"x"*1000), "gzip")):
            response = Mock(status=200)
            response.getheader.side_effect = lambda name, default=None: encoding if name == "Content-Encoding" else default
            response.read1.side_effect = [body, b""]
            with patch("public_fetch.socket.getaddrinfo", return_value=dns("8.8.8.8")), patch("public_fetch.PinnedHTTPS") as connection:
                connection.return_value.getresponse.return_value = response
                with self.assertRaises(ValueError):
                    public_get("https://example.org/", max_bytes=100)

    def test_success_and_authorization_headers_not_forwarded(self):
        response = Mock(status=200)
        response.getheader.side_effect = lambda name, default=None: default
        response.getheaders.return_value = [("Content-Type", "text/plain; charset=utf-8")]
        response.read1.side_effect = [b"Public history", b""]
        with patch("public_fetch.socket.getaddrinfo", return_value=dns("8.8.8.8")), patch("public_fetch.PinnedHTTPS") as connection:
            connection.return_value.getresponse.return_value = response
            result = public_get("https://example.org/source", headers={"User-Agent":"Allusion", "Authorization":"secret", "Cookie":"secret"})
            self.assertEqual(result.text, "Public history")
            sent = connection.return_value.request.call_args.kwargs["headers"]
            self.assertNotIn("Authorization", sent)
            self.assertNotIn("Cookie", sent)
