# GreenLeaf Grocers — Inventory & Sales Management System

A Flask + SQLite inventory, billing and analytics web application built for the Unified Mentor Python Developer project.

## Features
- Admin and cashier login with hashed passwords
- Product CRUD and search/filter
- Multi-item billing, discount calculation and automatic stock deduction
- Low-stock and 15-day expiry alerts
- CSV product import/export
- Dashboard KPIs, daily revenue chart, top 10 products and category share
- Date-range sales reports
- Printable bills
- SQLite database and demo dataset (50 products, 500 sample sales)

## Requirements
Python 3.10+ recommended.

## Setup (Windows / VS Code)
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python seed_data.py
python app.py
```
Open the local URL printed by Flask (usually http://127.0.0.1:5000).

## Demo accounts
- Admin: `admin` / `Admin@123`
- Cashier: `cashier` / `Cashier@123`

Change the Flask `secret_key` before deploying publicly. Demo credentials are for local testing only.

## CSV import format
Required headers: `name,category,unit_price,stock_qty`
Optional headers: `reorder_level,expiry_date`

## Tests
```bash
pytest
```

## Notes
- Demo sales are historical sample records and do not deduct current stock.
- Real bills validate available stock and deduct it within a database transaction.
- SQLite is suitable for this educational/local project. For a high-traffic production store, use a managed database and configure HTTPS, CSRF protection, secure secrets, backups and stronger deployment controls.
