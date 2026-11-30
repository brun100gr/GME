#!/usr/bin/env python3
"""Crea un grafico dei prezzi MGP ogni 15 minuti."""

import argparse
import datetime
import math
import os
import sys
import time

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
except ImportError as exc:
    raise SystemExit("Matplotlib non disponibile. Installare con: python3 -m pip install -r requirements.txt") from exc

from get_prices import filter_by_zone, get_prices, tomorrow_in_rome
from get_token import get_credentials, get_token


def local_intervals(day: datetime.date) -> list:
    previous_tz = os.environ.get("TZ")
    try:
        os.environ["TZ"] = "Europe/Rome"
        time.tzset()
        start = time.mktime(day.timetuple())
        end = time.mktime((day + datetime.timedelta(days=1)).timetuple())
        count = int((end - start) / 900)
        if count not in (92, 96, 100):
            raise RuntimeError("Impossibile determinare gli intervalli del giorno nel fuso Europe/Rome.")
        return [
            time.strftime("%H:%M %z", time.localtime(start + i * 900))
            for i in range(count + 1)
        ]
    finally:
        if previous_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous_tz
        time.tzset()


def ordered_prices(records: list, day: datetime.date, count: int) -> list:
    prices = {}
    for record in records:
        period = record.get("Period")
        price = record.get("Price")
        if not isinstance(period, str) or not period.isdigit():
            raise RuntimeError("Dati dei prezzi non validi: periodo mancante o non numerico.")
        period_number = int(period)
        if str(record.get("FlowDate")) != day.strftime("%Y%m%d") or period_number in prices:
            raise RuntimeError("Dati dei prezzi non validi: data errata o periodo duplicato.")
        if isinstance(price, bool) or not isinstance(price, (int, float, str)):
            raise RuntimeError("Dati dei prezzi non validi: prezzo non numerico.")
        try:
            price_number = float(price)
        except ValueError as exc:
            raise RuntimeError("Dati dei prezzi non validi: prezzo non numerico.") from exc
        if not math.isfinite(price_number):
            raise RuntimeError("Dati dei prezzi non validi: prezzo non finito.")
        prices[period_number] = price_number
    if set(prices) != set(range(1, count + 1)):
        raise RuntimeError("Dati incompleti: non sono disponibili tutti gli intervalli di 15 minuti.")
    return [prices[period] for period in range(1, count + 1)]


def plot_prices(records: list, day: datetime.date, zone: str, output: str) -> None:
    labels = local_intervals(day)
    prices = ordered_prices(records, day, len(labels) - 1)
    threshold = sorted(prices)[math.ceil(len(prices) / 4) - 1]
    minimum_index = prices.index(min(prices))
    colors = ["#18864b" if price <= threshold else "#668ba4" for price in prices]
    ticks = [index for index, label in enumerate(labels[:-1])
             if label[3:5] == "00" and int(label[:2]) % 2 == 0]
    ticks.append(len(prices))
    has_offset_change = len({label[-5:] for label in labels[:-1]}) > 1
    tick_labels = []
    for index in ticks:
        if index == len(prices):
            tick_labels.append("24:00")
        elif has_offset_change:
            tick_labels.append(labels[index].replace(" ", "\n"))
        else:
            tick_labels.append(labels[index][:5])

    fig, ax = plt.subplots(figsize=(15, 7), layout="constrained")
    try:
        ax.bar(range(len(prices)), prices, width=0.92, color=colors)
        ax.axhline(0, color="#444444", linewidth=0.7)
        ax.set_xlim(-0.5, len(prices) - 0.5)
        ax.set_xticks([tick - 0.5 for tick in ticks], tick_labels)
        ax.set_xlabel("Ora locale italiana (Europe/Rome)")
        ax.set_ylabel("Prezzo MGP (EUR/MWh)")
        ax.set_title(f"Prezzi elettricità - {day.strftime('%d/%m/%Y')} - zona {zone}", fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)
        ax.legend(handles=[
            Patch(color="#18864b", label=f"25% più economico: fino a {threshold:.2f} EUR/MWh"),
            Patch(color="#668ba4", label="Altri intervalli"),
        ], loc="upper right")
        best_start = labels[minimum_index]
        best_end = labels[minimum_index + 1]
        fig.text(
            0.5, -0.02,
            f"Minimo: {best_start} - {best_end}, {prices[minimum_index]:.2f} EUR/MWh. "
            "Prezzi all'ingrosso: la tariffa effettiva dipende dal contratto.",
            ha="center", fontsize=10,
        )
        fig.savefig(output, dpi=150, bbox_inches="tight")
    finally:
        plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Credenziali richieste nelle variabili d'ambiente GME_LOGIN e GME_PASSWORD.",
    )
    parser.add_argument("--zona", "--regione", default="NORD", help="Zona di mercato GME (predefinita: NORD)")
    parser.add_argument(
        "--data", "--giorno", type=datetime.date.fromisoformat, metavar="AAAA-MM-GG",
        help="Data da visualizzare (formato AAAA-MM-GG; predefinita: domani)",
    )
    parser.add_argument("--output", help="Percorso del file PNG (predefinito: prezzi_DATA.png)")
    args = parser.parse_args()
    zone = args.zona.strip().upper()
    if not zone:
        parser.error("specificare una zona di mercato non vuota")
    try:
        day = args.data or tomorrow_in_rome()
        login, password = get_credentials()
        records = filter_by_zone(get_prices(get_token(login, password), day), zone)
        output = args.output or f"prezzi_{day.isoformat()}.png"
        plot_prices(records, day, zone, output)
        print(f"Grafico salvato in: {output}")
    except (ValueError, RuntimeError, OSError, KeyboardInterrupt) as exc:
        print(f"Errore: {exc or 'operazione interrotta'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
