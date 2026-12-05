# MedClinic

This first step sets up Flask and the initial SQLite tables for users, tests and test images. The app creates the database automatically in `instance/`.

## Run locally

From the MedClinic folder on macOS, with Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. Use fictional data only.

The next development step is login and roles. Scheduling, result entry and email simulation are planned in the PoC specification.
