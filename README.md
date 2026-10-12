# Savorly — Premium Food Delivery Platform

> *"Good food. Beautifully delivered."*

Savorly is a full-stack, editorial-grade food discovery and delivery web application built with **Python 3.14 / Django 6** and **Django REST Framework**.

---

## ✦ System Architecture & Design Philosophy

Savorly features a warm, editorial visual identity inspired by high-end dining journals and hospitality platforms:
- **Primary Background**: Rich ivory (`#FFFDF8`)
- **Secondary Background**: Warm beige (`#F3EBDD`)
- **Card Background**: Soft cream (`#FAF6EF`)
- **Primary Text**: Deep espresso (`#382D25`)
- **Primary Action (CTA)**: Sage green (`#66745A`), Dark olive on hover (`#515F47`)
- **Borders**: Soft sand (`#E5DACA`)
- **Typography**: Headings in *Plus Jakarta Sans*, accents in *DM Serif Display*, body and form controls in *Inter*.

```mermaid
flowchart LR
    A[Customer Experience<br/>Browse, Cart & Track] --> M[Core Services & FSM]
    B[Restaurant Portal<br/>Kitchen Orders & Menu] --> M
    C[Courier Fleet<br/>Claim & Deliver] --> M
    D[Platform Admin<br/>Ops Hub & Django Admin] --> M
    M --> DB[(Relational DB<br/>Snapshots & Decimals)]
```

---

## ✦ Core User Groups & Portals

1. **Customers (`/`, `/restaurants/`, `/cart/`, `/orders/`)**:
   - Curated food collections (*Comfort Food Favorites*, *Fresh and Feel-Good*, *Under 30 Minutes*, *Local Gems*, *Weekend Indulgence*).
   - In-menu search, dietary badges (`VEG`, `NON_VEG`, `VEGAN`), preparation estimates, and calorie indicators.
   - Interactive dish customization modal (portion variants and add-on groups with dynamic price calculation).
   - Persistent shopping cart enforcing a **single-restaurant cart policy** and full server-side pricing recalculation.
   - Step-by-step checkout with saved address management, voucher validation, and payment method selection.
   - Live order progression tracking (`Placed` → `Confirmed` → `In Kitchen` → `Ready for Courier` → `Out for Delivery` → `Delivered`) with polling and cancellation/review capabilities.

2. **Restaurant Kitchen Partners (`/restaurant-portal/`)**:
   - Live incoming tickets with **Accept / Reject** controls and preparation estimates.
   - Kitchen status progression (`In Kitchen` → `Mark Ready for Courier`).
   - Catalog management: Toggle dishes in-stock or sold out, add new items.
   - Live kitchen open/close switch, minimum order thresholds, and packaging charges.

3. **Delivery Partner Fleet (`/delivery-portal/`)**:
   - Availability toggle (*On Duty* / *Offline*).
   - Concurrency-safe delivery claiming (`select_for_update`) to prevent duplicate partner pickups.
   - Route and destination directions with drop-off confirmation notes and payout accounting.

4. **Platform Administrators (`/admin-portal/`, `/admin/`)**:
   - Executive metrics: Gross Merchandise Value (GMV), ticket volume, active kitchens, courier fleet size.
   - Review moderation workflow (Approve / Reject customer reviews).
   - Platform promotional voucher monitoring.
   - Full underlying table access via Django Superuser Admin.

5. **REST API & Developer Explorer (`/api/v1/`, `/api/docs/`)**:
   - Interactive Swagger/OpenAPI documentation powered by `drf-spectacular`.

---

## ✦ Seed Accounts & Credentials

The database comes pre-seeded with realistic restaurants, categories, dishes, variants, coupons, addresses, and test accounts:

| Role | Username | Password | Notes |
| :--- | :--- | :--- | :--- |
| **Platform Admin** | `admin` | `admin123` | Full administrative superuser & ops portal |
| **Customer** | `customer_alice` | `customer123` | Customer with saved addresses and past orders |
| **Customer** | `customer_bob` | `customer123` | Additional verified customer |
| **Restaurant Chef** | `chef_marco` | `restaurant123` | Head chef at *The Truffle Table* |
| **Restaurant Manager**| `chef_elena` | `restaurant123` | General manager at *Verdant Hearth Bistro* |
| **Delivery Courier** | `courier_sam` | `courier123` | Approved courier with electric scooter |
| **Delivery Courier** | `courier_maya` | `courier123` | Approved courier with bicycle |

*Available Promotional Coupons:*
- `SAVOR20`: 20% off orders over \$25 (Max cap \$10)
- `FIRSTBITE`: \$5 off welcome voucher
- `WEEKEND15`: 15% off orders over \$30

---

## ✦ Quickstart Setup Guide

### 1. Prerequisites
- Python 3.12+ (or Python 3.14)
- Git

### 2. Environment Setup
```powershell
# Navigate into the project
cd savorly

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Database & Seed Data
```powershell
# Run migrations
python manage.py migrate

# Populate high-fidelity demo restaurants and accounts
python manage.py seed_savorly
```

### 4. Run Development Server
```powershell
python manage.py runserver
```
Visit **`http://127.0.0.1:8000/`** in your browser.

---

## ✦ Running Automated Tests

Run the platform test suite:
```powershell
python manage.py test core
```
Tests verify:
- Cart calculations with variants and add-on pricing
- Single-restaurant cart policy enforcement
- Coupon validation, minimum order limits, and percentage caps
- Finite-State Machine order lifecycle transitions
- Thread-safe courier assignment claiming
- Mock payment gateway settlement and idempotency
- API v1 discovery endpoints

---

## ✦ REST API Endpoints Overview

- `POST /api/v1/auth/register/` — Customer/partner registration
- `POST /api/v1/auth/login/` — Token-based sign-in
- `GET /api/v1/restaurants/` — List kitchens with filtering
- `GET /api/v1/restaurants/{id}/menu/` — Full menu catalog
- `GET /api/v1/collections/` — Curated food collections
- `GET /api/v1/cart/` & `POST /api/v1/cart/` — Cart management
- `POST /api/v1/checkout/validate/` — Price validation
- `POST /api/v1/orders/` — Order creation
- `GET /api/v1/delivery/assignments/` — Available delivery runs
- `POST /api/v1/delivery/assignments/{id}/accept/` — Claim delivery run
- `GET /api/docs/` — Interactive Swagger documentation UI
