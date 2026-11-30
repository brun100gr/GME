#!/usr/bin/env python3
"""Ottiene un token di autenticazione dalle API GME."""

import argparse
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


AUTH_URL = "https://api.mercatoelettrico.org/request/api/v1/Auth"


def get_credentials() -> tuple:
    login = os.environ.get("GME_LOGIN")
    password = os.environ.get("GME_PASSWORD")
    if not login or not password:
        raise ValueError("Impostare ed esportare GME_LOGIN e GME_PASSWORD.")
    return login, password


def get_token(login: str, password: str) -> str:
    if not login or not password:
        raise ValueError("Login e password sono obbligatori.")

    payload = json.dumps({"Login": login, "Password": password}).encode("utf-8")
    request = Request(
        AUTH_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Errore HTTP dall'API: {exc.code}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Impossibile contattare l'API: {exc.reason if isinstance(exc, URLError) else exc}.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RuntimeError("La risposta dell'API non è un JSON valido.") from exc

    if not isinstance(result, dict):
        raise RuntimeError("Risposta dell'API non valida: atteso un oggetto JSON.")
    success = result.get("Success", result.get("success"))
    if not isinstance(success, bool):
        raise RuntimeError("Risposta dell'API non valida: manca il campo booleano Success.")
    if not success:
        reason = result.get("Reason", result.get("reason"))
        raise RuntimeError(f"Autenticazione fallita: {reason if isinstance(reason, str) and reason else 'motivo non specificato'}.")
    token = result.get("token")
    if not isinstance(token, str) or not token:
        raise RuntimeError("Risposta dell'API non valida: token mancante o vuoto.")
    return token


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Credenziali richieste nelle variabili d'ambiente GME_LOGIN e GME_PASSWORD.",
    )
    parser.parse_args()
    try:
        login, password = get_credentials()
        print(get_token(login, password))
    except (ValueError, RuntimeError, KeyboardInterrupt) as exc:
        print(f"Errore: {exc or 'operazione interrotta'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
