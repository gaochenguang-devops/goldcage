"""Offline rejection tests for the published-port check."""
from http.client import RemoteDisconnected
import unittest
from unittest.mock import patch

import preview


class PreviewTest(unittest.TestCase):
    @patch("preview.HTTPConnection")
    def test_empty_reply(self, connection):
        connection.return_value.getresponse.side_effect = RemoteDisconnected()
        with self.assertRaises(RemoteDisconnected):
            preview.check("127.0.0.1", 3100)

    @patch("preview.HTTPConnection")
    def test_wrong_page(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b"<html>Other server</html>"
        with self.assertRaisesRegex(ValueError, "Selkies"):
            preview.check("127.0.0.1", 3100)

    @patch("preview.HTTPConnection")
    def test_missing_upgrade(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b"selkies-core.js"
        with self.assertRaisesRegex(ValueError, "WebSocket"):
            preview.check("127.0.0.1", 3100)


if __name__ == "__main__":
    unittest.main()
