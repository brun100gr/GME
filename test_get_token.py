import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import get_token


class GetTokenTests(unittest.TestCase):
    def test_main_reads_exported_credentials(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"GME_LOGIN": "utente", "GME_PASSWORD": "segreto"}, clear=True), \
                patch("sys.argv", ["get_token.py"]), \
                patch("get_token.get_token", return_value="jwt") as authenticate, \
                redirect_stdout(output):
            self.assertEqual(get_token.main(), 0)
        authenticate.assert_called_once_with("utente", "segreto")
        self.assertEqual(output.getvalue(), "jwt\n")

    def test_main_requires_both_credentials(self):
        for env in ({}, {"GME_LOGIN": "utente"}, {"GME_LOGIN": "utente", "GME_PASSWORD": ""}):
            with self.subTest(env=env), patch.dict(os.environ, env, clear=True), \
                    patch("sys.argv", ["get_token.py"]), \
                    patch("get_token.get_token") as authenticate, \
                    redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(get_token.main(), 1)
                self.assertIn("GME_LOGIN e GME_PASSWORD", errors.getvalue())
                authenticate.assert_not_called()

    def test_request_and_success(self):
        response = io.BytesIO(b'{"Success": true, "token": "jwt"}')
        with patch("get_token.urlopen", return_value=response) as urlopen:
            self.assertEqual(get_token.get_token("utente", "segreto"), "jwt")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, get_token.AUTH_URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(request.data), {"Login": "utente", "Password": "segreto"})
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 30)

    def test_authentication_failure(self):
        for body in (
            b'{"Success": false, "token": "", "Reason": "Credenziali errate"}',
            b'{"success": false, "token": "", "reason": "Credenziali errate"}',
        ):
            with self.subTest(body=body), patch("get_token.urlopen", return_value=io.BytesIO(body)):
                with self.assertRaisesRegex(RuntimeError, "Credenziali errate"):
                    get_token.get_token("utente", "errata")

    def test_lowercase_success(self):
        response = io.BytesIO(b'{"success": true, "token": "jwt", "reason": null}')
        with patch("get_token.urlopen", return_value=response):
            self.assertEqual(get_token.get_token("utente", "segreto"), "jwt")

    def test_invalid_responses(self):
        for body in (b"not json", b'{"Success": true, "token": ""}', b'{"Success": "true"}'):
            with self.subTest(body=body), patch("get_token.urlopen", return_value=io.BytesIO(body)):
                with self.assertRaises(RuntimeError):
                    get_token.get_token("utente", "segreto")

    def test_connection_errors(self):
        errors = (HTTPError(get_token.AUTH_URL, 503, "Unavailable", {}, None), URLError("offline"))
        for error in errors:
            with self.subTest(error=error), patch("get_token.urlopen", side_effect=error):
                with self.assertRaises(RuntimeError):
                    get_token.get_token("utente", "segreto")


if __name__ == "__main__":
    unittest.main()
