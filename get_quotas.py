#!/usr/bin/env python3
"""Mostra il consumo delle quote e i limiti associati all'utente GME."""

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from get_token import get_credentials, get_token


QUOTAS_URL = "https://api.mercatoelettrico.org/request/api/v1/GetMyQuotas"


def get_quotas(token: str) -> dict:
    request = Request(
        QUOTAS_URL,
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Errore HTTP dall'API delle quote: {exc.code}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Impossibile contattare l'API: {exc.reason if isinstance(exc, URLError) else exc}.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RuntimeError("La risposta dell'API delle quote non è un JSON valido.") from exc

    if not isinstance(result, dict) or not isinstance(result.get("limits", result.get("Limits")), dict):
        raise RuntimeError("Risposta dell'API delle quote non valida: limiti mancanti.")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Credenziali richieste nelle variabili d'ambiente GME_LOGIN e GME_PASSWORD.",
    )
    parser.parse_args()
    try:
        login, password = get_credentials()
        quotas = get_quotas(get_token(login, password))
        print(json.dumps(quotas, indent=2, ensure_ascii=False))
    except (ValueError, RuntimeError, KeyboardInterrupt) as exc:
        print(f"Errore: {exc or 'operazione interrotta'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
