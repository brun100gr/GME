import base64
import datetime
import io
import json
import os
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import get_prices


def response_with_prices(prices):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("data.json", json.dumps(prices))
    return io.BytesIO(json.dumps({
        "formatType": ".json.zip",
        "contentResponse": base64.b64encode(buffer.getvalue()).decode("ascii"),
        "resultRequest": None,
    }).encode())


class GetPricesTests(unittest.TestCase):
    def test_request_and_decoded_prices(self):
        day = datetime.date(2026, 11, 30)
        prices = [{"FlowDate": 20261130, "Period": "1", "Zone": "PUN", "Price": 100}]
        with patch("get_prices.urlopen", return_value=response_with_prices(prices)) as urlopen:
            self.assertEqual(get_prices.get_prices("jwt", day), prices)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, get_prices.DATA_URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer jwt")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(request.data), {
            "Platform": "PublicMarketResults",
            "Segment": "MGP",
            "DataName": "ME_ZonalPrices",
            "IntervalStart": 20261130,
            "IntervalEnd": 20261130,
            "Attributes": {"GranularityType": "PT15"},
        })
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 30)

    def test_tomorrow_uses_rome_and_restores_timezone(self):
        instant = datetime.datetime(2026, 7, 1, 22, 30, tzinfo=datetime.timezone.utc).timestamp()
        with patch.dict(os.environ, {"TZ": "UTC"}), patch("get_prices.time.time", return_value=instant):
            self.assertEqual(get_prices.tomorrow_in_rome(), datetime.date(2026, 7, 3))
            self.assertEqual(os.environ["TZ"], "UTC")

    def test_missing_and_invalid_data(self):
        responses = (
            io.BytesIO(b'{"resultRequest": "Errore API"}'),
            io.BytesIO(b'{"formatType": ".xml.zip", "contentResponse": "data"}'),
            io.BytesIO(b'{"formatType": ".json.zip", "contentResponse": "not-base64"}'),
            response_with_prices([]),
            response_with_prices({"Price": 1}),
            io.BytesIO(b"not json"),
        )
        for response in responses:
            with self.subTest(response=response.getvalue()[:60]), patch("get_prices.urlopen", return_value=response):
                with self.assertRaises(RuntimeError):
                    get_prices.get_prices("jwt", datetime.date(2026, 11, 30))

    def test_http_and_connection_errors(self):
        for error in (HTTPError(get_prices.DATA_URL, 401, "Unauthorized", {}, None), URLError("offline")):
            with self.subTest(error=error), patch("get_prices.urlopen", side_effect=error):
                with self.assertRaises(RuntimeError):
                    get_prices.get_prices("jwt", datetime.date(2026, 11, 30))

    def test_main_filters_prices_by_zone(self):
        day = datetime.date(2026, 11, 30)
        prices = [
            {"Zone": "NORD", "Period": "1", "Price": 100},
            {"Zone": "PUN", "Period": "1", "Price": 101},
        ]
        for arguments, expected in (
            ([], [prices[0]]),
            (["--zona", "pun"], [prices[1]]),
            (["--regione", "nord"], [prices[0]]),
            (["--tutte"], prices),
        ):
            output = io.StringIO()
            with self.subTest(arguments=arguments), patch("sys.argv", ["get_prices.py"] + arguments), \
                    patch("get_prices.tomorrow_in_rome", return_value=day), \
                    patch("get_prices.get_credentials", return_value=("utente", "segreto")), \
                    patch("get_prices.get_token", return_value="jwt"), \
                    patch("get_prices.get_prices", return_value=prices) as fetch, \
                    redirect_stdout(output):
                self.assertEqual(get_prices.main(), 0)
            fetch.assert_called_once_with("jwt", day)
            self.assertEqual(json.loads(output.getvalue()), expected)

    def test_main_reports_unknown_or_missing_zone(self):
        for prices, expected in (
            ([{"Zone": "NORD"}], "Zone disponibili: NORD"),
            ([{"Price": 100}], "zona mancante"),
        ):
            with self.subTest(prices=prices), patch("sys.argv", ["get_prices.py", "--zona", "sud"]), \
                    patch("get_prices.get_credentials", return_value=("utente", "segreto")), \
                    patch("get_prices.get_token", return_value="jwt"), \
                    patch("get_prices.get_prices", return_value=prices), \
                    redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(get_prices.main(), 1)
                self.assertIn(expected, errors.getvalue())

    def test_main_reports_unavailable_prices(self):
        with patch("sys.argv", ["get_prices.py"]), \
                patch("get_prices.get_credentials", side_effect=ValueError("Credenziali mancanti")), \
                redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(get_prices.main(), 1)
            self.assertIn("Credenziali mancanti", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
