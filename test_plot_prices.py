import datetime
import io
import math
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from matplotlib.axes import Axes

import plot_prices


def records_for_day(day, prices):
    return [
        {"FlowDate": int(day.strftime("%Y%m%d")), "Period": str(index + 1), "Price": price, "Zone": "NORD"}
        for index, price in enumerate(prices)
    ]


class PlotPricesTests(unittest.TestCase):
    def test_main_uses_requested_day_or_defaults_to_tomorrow(self):
        tomorrow = datetime.date(2026, 11, 30)
        requested = datetime.date(2026, 12, 5)
        for arguments, expected_day in (([], tomorrow), (["--data", "2026-12-05"], requested),
                                        (["--giorno", "2026-12-05"], requested)):
            output = io.StringIO()
            with self.subTest(arguments=arguments), patch("sys.argv", ["plot_prices.py"] + arguments), \
                    patch("plot_prices.tomorrow_in_rome", return_value=tomorrow) as get_tomorrow, \
                    patch("plot_prices.get_credentials", return_value=("utente", "segreto")), \
                    patch("plot_prices.get_token", return_value="jwt"), \
                    patch("plot_prices.get_prices", return_value=[]) as fetch, \
                    patch("plot_prices.filter_by_zone", return_value=[]), \
                    patch("plot_prices.plot_prices") as render, redirect_stdout(output):
                self.assertEqual(plot_prices.main(), 0)
            fetch.assert_called_once_with("jwt", expected_day)
            render.assert_called_once_with([], expected_day, "NORD", f"prezzi_{expected_day.isoformat()}.png")
            self.assertEqual(get_tomorrow.called, not arguments)

    def test_intervals_cover_daylight_saving_changes(self):
        self.assertEqual(len(plot_prices.local_intervals(datetime.date(2026, 3, 29))) - 1, 92)
        autumn = plot_prices.local_intervals(datetime.date(2026, 10, 25))
        self.assertEqual(len(autumn) - 1, 100)
        self.assertIn("02:00 +0200", autumn)
        self.assertIn("02:00 +0100", autumn)

    def test_order_and_validate_prices(self):
        day = datetime.date(2026, 11, 30)
        records = records_for_day(day, range(96))
        records[0]["Price"] = "0.000000"
        self.assertEqual(plot_prices.ordered_prices(list(reversed(records)), day, 96), list(range(96)))
        invalid_cases = [
            records[:-1],
            records + [records[0]],
            records[:1] + [dict(records[1], Price=None)] + records[2:],
            records[:1] + [dict(records[1], Price=math.nan)] + records[2:],
            records[:1] + [dict(records[1], Price="non disponibile")] + records[2:],
            records[:1] + [dict(records[1], Price="Infinity")] + records[2:],
            records[:1] + [dict(records[1], FlowDate=20261129)] + records[2:],
        ]
        for invalid in invalid_cases:
            with self.subTest(length=len(invalid)), self.assertRaises(RuntimeError):
                plot_prices.ordered_prices(invalid, day, 96)

    def test_plot_highlights_cheapest_quarters_and_writes_png(self):
        day = datetime.date(2026, 11, 30)
        records = records_for_day(day, range(96))
        original_bar = Axes.bar
        colors = []

        def capture_bar(axis, *args, **kwargs):
            colors.extend(kwargs["color"])
            return original_bar(axis, *args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "prices.png")
            with patch.object(Axes, "bar", new=capture_bar):
                plot_prices.plot_prices(records, day, "NORD", output)
            with open(output, "rb") as image:
                self.assertEqual(image.read(8), b"\x89PNG\r\n\x1a\n")
        self.assertEqual(colors.count("#18864b"), 24)
        self.assertEqual(colors[:24], ["#18864b"] * 24)
        self.assertEqual(colors[24:], ["#668ba4"] * 72)

    def test_plot_includes_ties_at_threshold(self):
        day = datetime.date(2026, 11, 30)
        records = records_for_day(day, [10] * 30 + [20] * 66)
        original_bar = Axes.bar
        colors = []

        def capture_bar(axis, *args, **kwargs):
            colors.extend(kwargs["color"])
            return original_bar(axis, *args, **kwargs)

        with tempfile.TemporaryDirectory() as directory, patch.object(Axes, "bar", new=capture_bar):
            plot_prices.plot_prices(records, day, "NORD", os.path.join(directory, "prices.png"))
        self.assertEqual(colors.count("#18864b"), 30)


if __name__ == "__main__":
    unittest.main()
