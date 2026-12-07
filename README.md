# LUMIÈRE BEAUTY — FULL-STACK E-COMMERCE PLATFORM
*Dermatological-Inspired Luxury Skincare & Haircare E-Commerce Atelier*

---

## 1. Project Overview
**LUMIÈRE Beauty** is a production-grade, full-stack e-commerce web application engineered for luxury skincare and haircare formulations. Built with a responsive, SPA frontend preserving the brand's aesthetic visual identity (`#F6F1EB`, `#FAF7F2`, `#732a48`, serif typography) and a **Python 3 Flask RESTful API** coupled with an **SQLite3 relational database**, the platform delivers an end-to-end shopping experience:

- **Customer Journey**: Browsing by subcategories, multi-parameter sorting & price filtering, verified product reviews, interactive 50mL/10mL volume selector with dynamic price recalculation, server-persisted shopping bag, promo coupon engine, 10% member discount, multi-step checkout, Razorpay test mode integration, UPI & COD, order placement, animated checkmark confirmations, and a live **7-stage visual order tracking progression**.
- **Customer Account Suite**: Secure PBKDF2 authentication, beauty personalization survey (skin type & hair goals), saved delivery address book, order history, downloadable/printable PDF invoices, order cancellation, and return/refund request workflows.
- **Executive Concierge & Admin Dashboard**: Dedicated management portal preserving the luxury brand identity with live revenue & order analytics, formulation CRUD, inventory monitoring with one-click restocking, orders management with live tracking stage updates, return/refund approvals, customer directory, and coupon engine control.

---

## 2. Technology Stack & Architecture

| Layer | Technologies Used | Details |
| :--- | :--- | :--- |
| **Frontend** | HTML5, CSS3, JavaScript (ES6+), Google Fonts | Vanilla architecture with zero build overhead. Custom CSS animations, modal drawers, and responsive layouts. |
| **Backend** | Python 3.11, Flask, Flask-CORS, Werkzeug | RESTful API architecture, JSON serialization, PBKDF2/SHA-256 password hashing, token session manager. |
| **Database** | SQLite3 (`lumiere.db`) | Relational schema with 12 tables, foreign keys, cascade triggers, and atomic transaction guarantees. |
| **Payment Gateway** | Razorpay SDK (Test Mode) + UPI + COD | Secure server order generation, HMAC-SHA256 signature verification, and offline test simulator. |
| **Security** | Role-Based Access Control (RBAC) | Strict segregation of customer and administrator privileges on all `/api/admin/*` endpoints. |

---

## 3. Database Schema (12 Tables)

```mermaid
erDiagram
    USERS ||--o{ ADDRESSES : "has"
    USERS ||--o{ ORDERS : "places"
    USERS ||--o{ REVIEWS : "writes"
    USERS ||--o{ CART : "adds"
    USERS ||--o{ WISHLIST : "saves"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    ORDERS ||--|{ ORDER_TRACKING : "progresses"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered as"
    PRODUCTS ||--o{ REVIEWS : "receives"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        string phone
        string skin_type
        string hair_goals
        datetime created_at
    }

    PRODUCTS {
        int id PK
        string name
        string category
        string subcategory
        string brand
        float price
        float discount_price
        int stock
        float rating
        int review_count
        string image
        text description
        text ingredients
        text usage_instructions
    }

    ORDERS {
        int id PK
        string order_number UK
        int user_id FK
        string customer_name
        string customer_email
        string shipping_address
        string payment_method
        string payment_status
        string order_status
        float subtotal
        float discount_amount
        float shipping_cost
        float total_amount
    }

    ORDER_TRACKING {
        int id PK
        int order_id FK
        string stage
        string status_text
        string location
        datetime timestamp
    }
```

1. **`users`**: User records, hashed passwords, contact info, and beauty profile.
2. **`addresses`**: Saved delivery addresses with default flags.
3. **`products`**: Skincare and haircare catalog with inventory stock, ratings, and active ingredients.
4. **`cart`**: Authenticated customer bag state with size variations (`50 mL` vs `10 mL`).
5. **`wishlist`**: Customer formulation wishlists.
6. **`coupons`**: Discount codes (`VIVA20`, `WELCOME10`, etc.) with percentage/fixed rules, min subtotal, and usage limits.
7. **`orders`**: Master order headers with financials, payment methods, and fulfillment stages.
8. **`order_items`**: Order line items capturing snapshot product pricing, sizes, and quantities.
9. **`order_tracking`**: 7-stage chronological order milestone log.
10. **`reviews`**: Verified customer reviews with 1–5 star ratings and comments.
11. **`contacts`**: Inquiries sent to the concierge desk.
12. **`newsletters`**: Subscribed patrons for atelier launches.

---

## 4. Key Functional Highlights

### A. 7-Stage Visual Order Tracking
Orders transition chronologically through:
1. `Order Placed`
2. `Confirmed`
3. `Processing`
4. `Packed`
5. `Shipped`
6. `Out for Delivery`
7. `Delivered`

Administrators can push live stage updates with custom facility locations and notes from the Executive Atelier. Customers can monitor progress in real-time from their order cards via the **Live Tracking** modal.

### B. Payment Gateway & Razorpay Test Mode
- Native integration with the Razorpay API.
- Secure server endpoint `/api/payments/razorpay/create-order` creates orders with amounts specified in paise.
- `/api/payments/razorpay/verify` validates cryptographic HMAC-SHA256 signatures before confirming payment.
- Test Mode fallback allows full demonstration without live bank credentials.
- Full support for Credit Cards, Debit Cards, UPI (interactive QR & VPA), and Cash on Delivery (COD).

### C. Return & Refund Lifecycle
- Delivered orders provide an active **Request Return** button.
- Customers specify return rationale (e.g. damaged transit, skin sensitivity).
- Administrators evaluate return requests in the **Returns & Refunds** tab and approve full refunds, updating the order status to `Returned` and restocking inventory automatically.

### D. Printable Luxury Invoices
- One-click **View Invoice** generator creating formatted receipts with invoice numbers, billed/shipped details, itemized line tables, subtotal, privilege discounts, shipping speed, and print stylesheet (`@media print`).

---

## 5. Quick Start & Execution Guide

### Prerequisites
- Python 3.10+ (Python 3.11 pre-installed)
- Modern web browser (Chrome, Edge, Firefox, Safari)

### Installation & Setup
Open PowerShell in the project directory:
```powershell
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Initialize and seed database
python database.py

# 3. Run automated test suites
python tests/test_backend.py
python tests/test_e2e.py
python tests/verify_live.py
# (Or simply run tests\run_tests.bat)
```

### Running the Application
To start the server and open the browser automatically, double-click **`run.bat`** or run:
```powershell
python app.py
```
- **Customer Storefront**: [http://127.0.0.1:5000/](http://127.0.0.1:5000/) (or double-click **`Open Storefront.url`**)
- **Executive Admin Dashboard**: [http://127.0.0.1:5000/admin](http://127.0.0.1:5000/admin) (or double-click **`Open Admin Dashboard.url`**)
- **Interactive Quick-Access Hub**: Double-click **`LINKS.html`**

---

## 6. Systematic Project Structure

```
Lumiere Beauty/
│
├── 🚀 run.bat                     # 1-Click launcher: starts server & opens browser
├── 🌐 Open Storefront.url         # Windows shortcut to open Storefront
├── ⚙️ Open Admin Dashboard.url     # Windows shortcut to open Admin Dashboard
├── 📄 LINKS.html                  # Interactive visual launcher with links & credentials
├── 📝 SITE_LINKS.txt              # Plain text quick-reference guide
│
├── 🎨 index.html                  # Customer storefront SPA
├── 💼 admin.html                  # Executive Admin Dashboard
├── 💅 style.css                   # Master luxury stylesheet & responsive rules
├── ⚡ script.js                   # Client SPA logic, API bindings & state
│
├── 🐍 app.py                      # Python Flask RESTful API server
├── 🗄️ database.py                 # SQLite3 schema definition & catalog seeding
├── 💾 lumiere.db                  # Relational database (12 normalized tables)
│
├── 📁 images/                     # Centralized product images & SVG fallbacks
│   ├── calmroot-centella-toner.jpeg
│   ├── dewbalance-hydrating-cleanser.jpeg
│   ├── lumiere-placeholder.svg
│   └── ... (25 curated assets)
│
├── 📁 tests/                      # Automated test suite & test runner
│   ├── test_backend.py            # API unit tests (7 suites)
│   ├── test_e2e.py                # Full-stack integration test (12 lifecycle steps)
│   ├── verify_live.py             # Live HTTP endpoint & image verification
│   └── run_tests.bat              # 1-Click test runner script
│
├── 📦 requirements.txt            # Python dependencies
├── 🔒 .env / .env.example         # Environment configuration
└── 📖 README.md                   # Full documentation & project guide
```

---

## 6. Default Demonstration Accounts

| Role | Email | Password | Access Level |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@lumiere.com` | `Admin@123` | Full access to Executive Atelier (`/admin`), product CRUD, order tracking updater, refunds, coupons, and inventory. |
| **VIP Customer** | `customer@lumiere.com` | `Customer@123` | Customer shopping, order tracking, address book, wishlist, review authoring, and returns. |

*You can also register any new customer account directly from the storefront modal.*

---

## 7. Active Demonstration Promo Codes

| Code | Type | Value | Condition |
| :--- | :--- | :--- | :--- |
| **`VIVA20`** | Fixed Amount | **$20.00 OFF** | Minimum order subtotal of $50.00 |
| **`WELCOME10`** | Percentage | **10% OFF** | Any order subtotal |
| **`LUMIERE15`** | Percentage | **15% OFF** | Minimum order subtotal of $60.00 |
| **`LUXURY25`** | Fixed Amount | **$25.00 OFF** | Minimum order subtotal of $100.00 |

*Note: All logged-in VIP members automatically receive an additional 10% Member Privilege discount on all orders.*
