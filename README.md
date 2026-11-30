# GME

Python scripts for retrieving data from the Italian Energy Markets Operator (GME) API.

## Setup

Python 3 is required. Install the dependencies with:

```bash
python3 -m pip install -r requirements.txt
```

Set your GME credentials in the shell environment before making API requests. The following prompts keep your password hidden and do not save credentials in the repository:

```bash
read -r -p "Login GME: " GME_LOGIN
read -r -s -p "Password GME: " GME_PASSWORD
printf '\n'
export GME_LOGIN GME_PASSWORD
```

## Scripts

- `get_token.py` authenticates the user and prints an API token. Treat the token as sensitive and do not share it.
- `get_prices.py` fetches MGP prices for tomorrow at 15-minute intervals and prints them as JSON. It shows the NORD zone by default; use `--zona SUD` to select another zone or `--tutte` to show all zones.
- `get_quotas.py` prints the user's API quota usage and limits as JSON.
- `plot_prices.py` fetches prices and creates a PNG chart. It uses tomorrow and the NORD zone by default. Use `--data YYYY-MM-DD` (alias: `--giorno`) to select a date, `--zona` to select a zone, and `--output` to set the output file path. The chart highlights the cheapest 25% of intervals and marks the minimum price.

Examples:

```bash
python3 get_token.py
python3 get_prices.py --zona SUD
python3 get_prices.py --tutte
python3 get_quotas.py
python3 plot_prices.py --data 2026-12-05 --zona NORD --output prices-north.png
```

## Tests

Run all automated tests with:

```bash
python3 -m unittest
```
