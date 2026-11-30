#!/usr/bin/env python3
"""Mostra i prezzi MGP di domani ogni 15 minuti, per zona di mercato."""

import argparse
import base64
import binascii
import datetime
import io
import json
import os
import sys
import time
import zipfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from get_token import get_credentials, get_token


DATA_URL = "https://api.mercatoelettrico.org/request/api/v1/RequestData"


def tomorrow_in_rome() -> datetime.date:
    previous_tz = os.environ.get("TZ")
    try:
        os.environ["TZ"] = "Europe/Rome"
        time.tzset()
        today = time.localtime(time.time())
        return datetime.date(today.tm_year, today.tm_mon, today.tm_mday) + datetime.timedelta(days=1)
    finally:
        if previous_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous_tz
        time.tzset()


def get_prices(token: str, day: datetime.date) -> list:
    date_number = int(day.strftime("%Y%m%d"))
    payload = {
        "Platform": "PublicMarketResults",
        "Segment": "MGP",
        "DataName": "ME_ZonalPrices",
        "IntervalStart": date_number,
        "IntervalEnd": date_number,
        "Attributes": {"GranularityType": "PT15"},
    }
    request = Request(
        DATA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Errore HTTP dall'API dei prezzi: {exc.code}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Impossibile contattare l'API: {exc.reason if isinstance(exc, URLError) else exc}.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RuntimeError("La risposta dell'API dei prezzi non è un JSON valido.") from exc

    if not isinstance(result, dict):
        raise RuntimeError("Risposta dell'API dei prezzi non valida: atteso un oggetto JSON.")
    content = result.get("contentResponse", result.get("ContentResponse"))
    if not isinstance(content, str) or not content:
        reason = result.get("resultRequest", result.get("ResultRequest"))
        detail = reason if isinstance(reason, str) and reason else "contenuto mancante"
        raise RuntimeError(f"Richiesta dei prezzi non riuscita: {detail}.")
    format_type = result.get("formatType", result.get("FormatType"))
    if not isinstance(format_type, str) or format_type.lower() != ".json.zip":
        raise RuntimeError("Formato della risposta dei prezzi non supportato: atteso .json.zip.")

    try:
        archive_bytes = base64.b64decode(content, validate=True)
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            json_files = [name for name in archive.namelist() if name.lower().endswith(".json")]
            if len(json_files) != 1:
                raise RuntimeError("Archivio dei prezzi non valido: atteso un unico file JSON.")
            prices = json.loads(archive.read(json_files[0]))
    except (binascii.Error, ValueError, UnicodeDecodeError, zipfile.BadZipFile, OSError) as exc:
        raise RuntimeError("Impossibile decodificare l'archivio dei prezzi.") from exc
    if not isinstance(prices, list) or not all(isinstance(item, dict) for item in prices):
        raise RuntimeError("Dati dei prezzi non validi: atteso un elenco di oggetti.")
    if not prices:
        raise RuntimeError(f"Nessun prezzo disponibile per il {day.isoformat()}; i dati potrebbero non essere ancora pubblicati.")
    return prices


def filter_by_zone(prices: list, zone: str) -> list:
    if any(not isinstance(item.get("Zone"), str) or not item["Zone"] for item in prices):
        raise RuntimeError("Dati dei prezzi non validi: zona mancante.")
    filtered = [item for item in prices if item["Zone"].upper() == zone.upper()]
    if not filtered:
        available = ", ".join(sorted({item["Zone"] for item in prices}))
        raise RuntimeError(f"Nessun prezzo disponibile per la zona {zone}. Zone disponibili: {available}.")
    return filtered


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Credenziali richieste nelle variabili d'ambiente GME_LOGIN e GME_PASSWORD.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--zona", "--regione", default="NORD", metavar="ZONA",
        help="Zona di mercato GME, ad esempio NORD, SUD o PUN (predefinita: NORD)",
    )
    group.add_argument("--tutte", action="store_true", help="Mostra tutte le zone disponibili")
    args = parser.parse_args()
    zone = args.zona.strip().upper()
    if not args.tutte and not zone:
        parser.error("specificare una zona di mercato non vuota")
    try:
        day = tomorrow_in_rome()
        login, password = get_credentials()
        prices = get_prices(get_token(login, password), day)
        if not args.tutte:
            prices = filter_by_zone(prices, zone)
        print(json.dumps(prices, indent=2, ensure_ascii=False))
    except (ValueError, RuntimeError, KeyboardInterrupt) as exc:
        print(f"Errore: {exc or 'operazione interrotta'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
