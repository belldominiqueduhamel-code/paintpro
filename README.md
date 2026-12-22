# PaintPro

An e-commerce website for a paint shop, built with Python and Django.

## Features

**Customer**
- Interior paint and Exterior paint categories, with search
- Product pages with several photos (different angles), description, stock and comments
- Discounts: the old price is crossed out with the new price beside it
- Black Friday section (vente flash) with its own page and a countdown
- Order on WhatsApp: the message contains the product name, price, quantity and total
- Optional customer account, with a "My orders" page

**Admin** (full control, through the Django admin)
- Add, edit and delete products, prices, discounts, stock and photos
- Moderate comments
- Create Black Friday sales and choose their products and prices
- Manage orders: confirming an order reduces stock, cancelling returns it
- Email alert for orders pending for more than 48 hours

## Requirements

- Python 3.12 (Django 4.2 does not support Python 3.15)
- MySQL or MariaDB (for example XAMPP)

## Setup (Windows, PowerShell)

1. Start MySQL (XAMPP) and create the database in MySQL Workbench or phpMyAdmin:

   ```sql
   CREATE DATABASE paintpro_django CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

2. Create the environment and install the packages:

   ```powershell
   py -3.12 -m venv venv
   .\venv\Scripts\python -m pip install -r requirements.txt
   ```

3. Create the tables and the admin account:

   ```powershell
   .\venv\Scripts\python manage.py migrate
   .\venv\Scripts\python manage.py createsuperuser
   ```

4. Start the website:

   ```powershell
   .\venv\Scripts\python manage.py runserver
   ```

   - Shop: http://127.0.0.1:8000
   - Admin: http://127.0.0.1:8000/admin

5. In the admin, open **Shop settings** and enter the shop's WhatsApp number with the country code (digits only, for example `237XXXXXXXXX`). Orders are sent to this number.

## 48-hour alert

```powershell
.\venv\Scripts\python manage.py notify_pending_orders
```

Emails the admin about orders pending for more than 48 hours, once per order. Without email settings the message is printed in the terminal. For real emails, set these environment variables (never put them in the code):
`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `ADMIN_NOTIFY_EMAIL`.

## Database design

`docs/database_design.sql` is the original MySQL design (tables, view and triggers). The running website uses the tables Django creates from `shop/models.py`.

## Tests

```powershell
.\venv\Scripts\python manage.py test shop
```
