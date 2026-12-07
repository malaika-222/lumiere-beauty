# LUMIÈRE BEAUTY: Full-Stack E-Commerce Platform

Dermatological-inspired luxury skincare and haircare e-commerce platform with a customer storefront and an admin dashboard.

<!-- Add screenshots here after uploading them to the images folder:
![Storefront](images/storefront.png)
![Admin Dashboard](images/admin-dashboard.png)
-->

<!-- Add this after deployment:
**Live Demo:** https://your-app-link-here
-->

## 1. Project Overview

LUMIÈRE Beauty is a full-stack e-commerce web application for luxury skincare and haircare products. It has a responsive single-page frontend that keeps the brand's visual identity (#F6F1EB, #FAF7F2, #732a48, serif typography), a Python 3 Flask RESTful API, and an SQLite3 relational database. It covers the complete shopping flow:

- **Customer Journey:** Browsing by subcategory, sorting and price filtering, verified product reviews, an interactive 50 mL / 10 mL volume selector with dynamic price recalculation, a server-persisted shopping bag, a promo coupon engine, a 10% member discount, multi-step checkout, Razorpay test mode integration, UPI and COD, order placement with animated confirmation, and a live 7-stage visual order tracking.
- **Customer Account Suite:** PBKDF2 password authentication, a beauty personalization survey (skin type and hair goals), a saved delivery address book, order history, printable invoices, order cancellation, and return/refund requests.
- **Admin Dashboard:** A separate management portal with live revenue and order analytics, product CRUD, inventory monitoring with one-click restocking, order management with live tracking stage updates, return/refund approvals, a customer directory, and coupon management.

## 2. Technology Stack and Architecture

| Layer | Technologies | Details |
|---|---|---|
| Frontend | HTML5, CSS3, JavaScript (ES6+), Google Fonts | Vanilla architecture with no build step. Custom CSS animations, modal drawers, and responsive layouts. |
| Backend | Python 3, Flask, Flask-CORS, Werkzeug | RESTful API, JSON serialization, PBKDF2/SHA-256 password hashing, token-based sessions. |
| Database | SQLite3 (`lumiere.db`) | Relational schema with 12 tables, foreign keys, cascade triggers, and atomic transactions. |
| Payments | Razorpay SDK (Test Mode), UPI, COD | Server-side order creation, HMAC-SHA256 signature verification, and an offline test simulator. |
| Security | Role-Based Access Control (RBAC) | Customer and administrator privileges are separated on all `/api/admin/*` endpoints. |

## 3. Database Schema (12 Tables)

- `users`: User records, hashed passwords, contact info, and beauty profile.
- `addresses`: Saved delivery addresses with default flags.
- `products`: Skincare and haircare catalog with stock, ratings, and active ingredients.
- `cart`: Authenticated customer bag state with size variations (50 mL vs 10 mL).
- `wishlist`: Customer wishlists.
- `coupons`: Discount codes (VIVA20, WELCOME10, etc.) with percentage/fixed rules, minimum subtotal, and usage limits.
- `orders`: Order headers with financials, payment methods, and fulfillment stages.
- `order_items`: Order line items with snapshot pricing, sizes, and quantities.
- `order_tracking`: 7-stage chronological order milestone log.
- `reviews`: Verified customer reviews with 1-5 star ratings and comments.
- `contacts`: Inquiries sent to the concierge desk.
- `newsletters`: Newsletter subscribers.

## 4. Key Features

### A. 7-Stage Visual Order Tracking

Orders move through these stages:

1. Order Placed
2. Confirmed
3. Processing
4. Packed
5. Shipped
6. Out for Delivery
7. Delivered

Administrators push stage updates with a facility location and notes from the admin dashboard. Customers follow progress from their order cards through the Live Tracking modal.

### B. Payment Gateway and Razorpay Test Mode

- Integration with the Razorpay API.
- The server endpoint `/api/payments/razorpay/create-order` creates orders with amounts in paise.
- `/api/payments/razorpay/verify` validates HMAC-SHA256 signatures before confirming payment.
- A test mode fallback allows a full demonstration without live bank credentials.
- Supports credit cards, debit cards, UPI (QR and VPA), and Cash on Delivery.

### C. Return and Refund Lifecycle

- Delivered orders show a **Request Return** button.
- Customers enter a return reason (for example, damaged in transit or skin sensitivity).
- Administrators review requests in the Returns & Refunds tab and approve refunds, which sets the order status to Returned and restocks inventory automatically.

### D. Printable Invoices

A one-click invoice view generates a formatted receipt with invoice number, billing and shipping details, itemized lines, subtotal, member discount, and shipping speed, along with a print stylesheet (`@media print`).

## 5. Getting Started

### Prerequisites

- Python 3.10 or higher
- A modern web browser (Chrome, Edge, Firefox, Safari)

### Installation

Open a terminal in the project directory and run:

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Initialize and seed the database
python database.py

# 3. (Optional) Run the automated tests
python tests/test_backend.py
python tests/test_e2e.py
python tests/verify_live.py
# On Windows you can also run tests\run_tests.bat
```

### Running the Application

On Windows, double-click `run.bat`, or run from any terminal:

```bash
python app.py
```

- Customer Storefront: http://127.0.0.1:5000/
- Admin Dashboard: http://127.0.0.1:5000/admin

## 6. Project Structure

```
lumiere-beauty/
│
├── index.html        # Customer storefront (SPA)
├── admin.html        # Admin dashboard
├── style.css         # Main stylesheet and responsive rules
├── script.js         # Client logic, API calls, and state
│
├── app.py            # Flask REST API server
├── database.py       # SQLite schema definition and catalog seeding
├── lumiere.db        # SQLite database (12 tables)
├── requirements.txt  # Python dependencies
├── run.bat           # Windows launcher: starts the server and opens the browser
│
├── images/           # Product images and SVG fallbacks
│
├── tests/
│   ├── test_backend.py   # API tests
│   ├── test_e2e.py       # Full-stack integration test (12 lifecycle steps)
│   ├── verify_live.py    # Live HTTP endpoint and image verification
│   └── run_tests.bat     # Test runner script
│
├── LUMIERE_BEAUTY_TECHNICAL_DOCUMENTATION.pdf  # Detailed technical documentation
├── .gitignore
└── README.md
```

## 7. Demo Accounts

| Role | Email | Password | Access |
|---|---|---|---|
| Administrator | admin@lumiere.com | Admin@123 | Admin dashboard (`/admin`): product CRUD, order tracking updates, refunds, coupons, and inventory. |
| Customer | customer@lumiere.com | Customer@123 | Shopping, order tracking, address book, wishlist, reviews, and returns. |

You can also register a new customer account from the storefront.

## 8. Demo Promo Codes

| Code | Type | Value | Condition |
|---|---|---|---|
| VIVA20 | Fixed amount | $20.00 off | Minimum subtotal of $50.00 |
| WELCOME10 | Percentage | 10% off | Any order |
| LUMIERE15 | Percentage | 15% off | Minimum subtotal of $60.00 |
| LUXURY25 | Fixed amount | $25.00 off | Minimum subtotal of $100.00 |

Note: Logged-in members automatically get an additional 10% member discount on all orders.

## 9. Author

**Malika Singh**: B.Tech Computer Engineering, NMIMS STME Indore
[GitHub](https://github.com/malaika-222) | [LinkedIn](https://linkedin.com/in/malika-singh-b63184411)
