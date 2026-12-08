# Kips Bay tide and wind alerts

Alerts for unusually high tides, and for low tides that uncover the beach, at Waterside Plaza on the East River in Manhattan. The alerts account for wind, because wind can push the water well above or below the prediction.

Work in progress. The full write-up comes in Stage 6.

## How to run it (so far)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in values
```

Pull raw data (makes 6 requests in total):

```bash
python extract.py weekly   # tide predictions, next 14 days
python extract.py daily    # wind forecast + last 48 hours observed
```

Build the database and run the tests (no network or credentials needed):

```bash
python transform.py
```

Email new alerts (prints the email instead if SMTP settings aren't set):

```bash
python alerts.py --dry-run
```
