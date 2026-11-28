# Little Ledger — Small Shop Stock & Expiry Tracker

A small Python and Flask website for tracking a shop's product quantities, low-stock thresholds, expiry dates, and supplier notes.

## Features
- Add and search products by name or category
- See total products and units, low-stock count, and expired or soon-to-expire count
- Expiry labels for products that have expired or expire in the next 30 days
- Change quantities and remove products
- Save data to a local SQLite file (`shop_stock.db`)
- Responsive layout for phones and computers

## Run on Windows
1. Install Python 3.10 or newer.
2. Open PowerShell in this folder.
3. Run `py -m venv .venv`
4. Run `.venv\Scripts\Activate.ps1`
5. Run `pip install -r requirements.txt`
6. Run `py app.py`
7. Open `http://127.0.0.1:5000` in your browser.

## Deploy on Render
Create a **Web Service** connected to this folder or its GitHub repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`

Both Flask and Gunicorn are included in `requirements.txt`. On free hosting, local SQLite files may reset when the service restarts or redeploys. For real shop use, configure persistent storage or a hosted database and backups first.

## Important note
This is a student prototype. Expiry reminders depend on dates entered by the user; check packaging labels. Stock data and cost figures are a simple record, not professional accounting advice. There is no sign-in, so do not enter private customer information.

