# Little Ledger — Small Shop Stock & Expiry Tracker

A small Python and Flask website for tracking stock, expiry dates, and sales for a shop.

## Features
- Create an account and sign in; each account has a separate stock list
- Add and search products by name, category, or barcode
- Scan product barcodes with a supported browser camera, or type the code manually
- See stock, low-stock thresholds, expiry dates, and browser alerts
- Record sales; each sale reduces the item quantity and appears in Recent sales
- See the total value of sales recorded today
- Download an Excel workbook with Inventory and Sales sheets
- Change quantities and remove products
- Public landing page for new visitors and search engines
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

## Browser features
Click **Enable browser notifications** and allow permission for low-stock and expiry alerts while the site is open. Barcode camera scanning requires a secure site (HTTPS), camera permission, and browser support for `BarcodeDetector`; manual barcode entry is available otherwise.

## Important note
This is a student prototype. Expiry reminders depend on dates entered by the user; check packaging labels. Sales totals use the saved unit cost as a simple estimate, not a selling price or professional accounting record. Do not enter customer details or reuse an important password. Free hosting may reset stock and sales data.


