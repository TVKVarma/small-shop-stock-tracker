# Little Ledger — Small Shop Stock & Expiry Tracker

A small Python and Flask website for tracking shop product quantities, low-stock thresholds, expiry dates, and supplier notes.

## Features
- Create an account and sign in with a username and password
- Separate stock lists for each account
- Passwords stored as secure hashes; password reset and email alerts are not included in this classroom prototype
- Add and search products by name or category
- See total products and units, low-stock count, and expired or soon-to-expire count
- Change quantities and remove products
- Optional browser notifications for low stock and expiry warnings while the site is open
- Responsive layout for phones and computers

## Run on Windows
1. Install Python 3.10 or newer.
2. Open PowerShell in this folder.
3. Run `py -m venv .venv`
4. Run `.venv\\Scripts\\Activate.ps1`
5. Run `pip install -r requirements.txt`
6. Run `py app.py`
7. Open `http://127.0.0.1:5000` and create an account.

## Deploy on Render
Create a **Web Service** connected to this folder or its GitHub repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Set a long, random `SECRET_KEY` environment variable in Render for sessions that stay valid across restarts.

The default local database is SQLite (`shop_stock.db`). On free hosting, local SQLite files may reset after a service restart or redeploy. For real shop use, configure persistent storage or a hosted database and backups first.

## Browser notifications
Click **Enable browser notifications** in the website and allow the browser permission when it asks. While the site is open, it checks for new stock or expiry alerts about once a minute. Notifications are browser pop-ups only; this prototype does not send email or SMS.

## Important note
This is a student prototype. Expiry reminders depend on dates entered by the user; check packaging labels. Stock data and cost figures are a simple record, not professional accounting advice. Do not enter customer details or reuse an important password. Free hosting may reset stock data.
