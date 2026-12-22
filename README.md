# Feast N Fun — Bengaluru Food Delivery Platform

> *"Good food. Beautifully delivered."*

🌐 **Live Application:** https://feast-n-fun.onrender.com/  
📘 **Live API Docs (Swagger):** https://feast-n-fun.onrender.com/api/docs/

Feast N Fun is a full-stack food discovery, ordering, and live delivery platform built with **Python / Django** and **Django REST Framework**, featuring Bengaluru culinary institutions, INR (`₹`) pricing, strict dietary section isolation, Swiggy/Zomato-inspired UX, and multi-role portals.

---

## ✦ Design System & Identity

- **Palette**: Alabaster Porcelain (`#FAF9FC`), Cardamom Silk (`#F3EFF8`), Pure White Cards (`#FFFFFF`), Velvet Indigo text (`#181126`), Saffron Coral CTAs (`#FF461E`)
- **Typography**: Headings in *Plus Jakarta Sans*, editorial display in *DM Serif Display*, UI/body in *Inter*
- **Responsive Design**: Full mobile (`390px`) and desktop layouts with sticky navigation, circular dish carousels, and rolling dish strips

---

## ✦ Core User Portals & Features

1. **Customers (`/`, `/restaurants/`, `/cart/`, `/checkout/`, `/orders/`)**:
   - GPS-assisted neighborhood selector across Bengaluru with **Haversine distance & "Nearest to Me"** sorting.
   - Swipeable *"What's on your mind?"* food category carousel, rolling dish strips on every kitchen card, **Recently Viewed Kitchens**, and **Recent Searches**.
   - Strict dietary filtering (**Pure Veg Only** excludes non-veg/egg kitchens; **Non-Veg Only** isolates non-veg items).
   - AJAX in-place **`ADD` / `− qty +`** steppers, interactive variant & add-on customization modal, delivery captain tipping (`₹20/30/50`), `₹499` free delivery threshold, and enforced single-restaurant cart & coupon rules.
   - Cart-safe unified Payment Sheet (UPI QR/Collect auto-verification, Card 3DS OTP, Wallets, NetBanking, Pay Later, and Cash on Delivery up to `₹5,000`).
   - Live captain bike navigation map (`Arrived at Restaurant`, `Riding to Restaurant`, `Riding to You`), 4-digit **Delivery Handover PIN**, printable **GST Tax Invoice**, **Notifications Center** (`/notifications/`), **Help & Support Tickets** (`/support/`), and **Password Reset**.

2. **Restaurant Kitchen Partners (`/restaurant-portal/`)**:
   - Live order tickets with configurable prep time (`15/25/35/45 mins`), kitchen progression, and auto-refreshing queue.
   - Full Menu Manager: Create categories, add/edit/delete dishes, upload dish photos, and toggle in-stock / sold-out status.

3. **Delivery Partner Fleet (`/delivery-portal/`)**:
   - Admin-verified onboarding, On Duty / Offline toggle, concurrency-safe run claiming (`select_for_update`), **Arrived at Restaurant** status, Google Maps navigation links, live GPS ping sharing, 4-digit handover PIN verification, and doorstep photo proof upload.

4. **Platform Administrators (`/admin-portal/`, `/admin/`)**:
   - GMV & order metrics, courier approval/suspension queue, restaurant suspension & commission (`%`) controls, review moderation, support ticket triage, and **Administrative Audit Log**.

5. **REST API & OpenAPI Docs (`/api/v1/`, `/api/docs/`)**:
   - Token & Session authentication, rate throttling, object-level permission checks, `/api/v1/search/`, and Swagger/ReDoc docs.

---

## ✦ Local Setup & Commands

```powershell
# 1. Activate virtual environment & install dependencies
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Apply migrations & seed Bengaluru kitchens + test users
python manage.py migrate
python manage.py seed_savorly
python manage.py seed_bengaluru_extras

# 3. Start local server
python manage.py runserver 127.0.0.1:8008
```

### Demo Accounts (Local Development Only)

| Role | Username | Password |
| :--- | :--- | :--- |
| **Platform Admin** | `admin` | `admin123` |
| **Customer** | `customer_alice` | `customer123` |
| **Restaurant Partner** | `chef_marco` | `restaurant123` |
| **Delivery Partner** | `courier_sam` | `courier123` |

---

## ✦ Running Automated Tests

```powershell
python manage.py test
```

## ✦ Production Notes

- Set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and `DATABASE_URL=postgres://...` (install `psycopg2-binary` when running PostgreSQL).
- Configure SMTP via `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and HTTPS cookie flags (`SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`).
