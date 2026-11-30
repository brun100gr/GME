import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import get_quotas


class GetQuotasTests(unittest.TestCase):
    def test_request_and_response(self):
        for limits_key in ("limits", "Limits"):
            result = {"activeConnections": 1, limits_key: {"maxConcurrentConnections": 5}}
            response = io.BytesIO(json.dumps(result).encode())
            with self.subTest(limits_key=limits_key), patch("get_quotas.urlopen", return_value=response) as urlopen:
                self.assertEqual(get_quotas.get_quotas("jwt"), result)
            request = urlopen.call_args.args[0]
            self.assertEqual(request.full_url, get_quotas.QUOTAS_URL)
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(request.get_header("Authorization"), "Bearer jwt")
            self.assertEqual(urlopen.call_args.kwargs["timeout"], 30)

    def test_invalid_responses_and_errors(self):
        for body in (b"not json", b"[]", b'{"error": "failed"}', b'{"limits": null}'):
            with self.subTest(body=body), patch("get_quotas.urlopen", return_value=io.BytesIO(body)):
                with self.assertRaises(RuntimeError):
                    get_quotas.get_quotas("jwt")
        for error in (HTTPError(get_quotas.QUOTAS_URL, 401, "Unauthorized", {}, None), URLError("offline")):
            with self.subTest(error=error), patch("get_quotas.urlopen", side_effect=error):
                with self.assertRaises(RuntimeError):
                    get_quotas.get_quotas("jwt")

    def test_main_authenticates_and_outputs_quotas(self):
        output = io.StringIO()
        quotas = {"limits": {"maxConnectionsPerHour": 10}}
        with patch("sys.argv", ["get_quotas.py"]), \
                patch("get_quotas.get_credentials", return_value=("utente", "segreto")), \
                patch("get_quotas.get_token", return_value="jwt") as authenticate, \
                patch("get_quotas.get_quotas", return_value=quotas) as fetch, \
                redirect_stdout(output):
            self.assertEqual(get_quotas.main(), 0)
        authenticate.assert_called_once_with("utente", "segreto")
        fetch.assert_called_once_with("jwt")
        self.assertEqual(json.loads(output.getvalue()), quotas)

    def test_main_reports_authentication_error(self):
        with patch("sys.argv", ["get_quotas.py"]), \
                patch("get_quotas.get_credentials", side_effect=ValueError("Credenziali mancanti")), \
                patch("get_quotas.get_quotas") as fetch, \
                redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(get_quotas.main(), 1)
            self.assertIn("Credenziali mancanti", errors.getvalue())
            fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
