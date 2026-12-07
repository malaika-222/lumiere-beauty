import os
import json
import sqlite3
import random
import secrets
import hmac
import hashlib
import urllib.parse
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, send_file, Response
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, init_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)

# Load environment variables
env_file = os.path.join(BASE_DIR, ".env")
if os.path.exists(env_file):
    with open(env_file, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()

app = Flask(__name__, static_folder=None)
CORS(app)

SECRET_KEY = os.environ.get("SECRET_KEY", "lumiere_secret_key_default_2026")
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "rzp_test_placeholder_key")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "placeholder_secret_key")

# Initialize Razorpay Client
razorpay_client = None
try:
    import razorpay
    if RAZORPAY_KEY_ID and "placeholder" not in RAZORPAY_KEY_ID:
        razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
except Exception as e:
    print(f"Razorpay notice: {e}")

# Ensure database is initialized on startup
with app.app_context():
    init_db()

# ----------------- AUTHENTICATION HELPERS -----------------
def create_session(user_id):
    token = secrets.token_hex(32)
    conn = get_db()
    conn.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user_id))
    conn.commit()
    conn.close()
    return token

def get_current_user():
    auth_header = request.headers.get("Authorization", "")
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1].strip()
    elif request.cookies.get("lumiere_token"):
        token = request.cookies.get("lumiere_token")

    if not token:
        return None

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT u.id, u.name, u.email, u.role, u.phone, u.skin_type, u.hair_goals, s.token
    FROM sessions s
    JOIN users u ON s.user_id = u.id
    WHERE s.token = ?
    """, (token,))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authentication required. Please sign in."}), 401
        request.user = user
        return f(*args, **kwargs)
    return decorated

def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Unauthorized. Authentication required."}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Forbidden. Administrator privileges required."}), 403
        request.user = user
        return f(*args, **kwargs)
    return decorated

# ----------------- ROBUST IMAGE SERVING (ZERO BROKEN IMAGES) -----------------
IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.svg', '.webp', '.ico', '.gif')

@app.route('/images/<path:filename>')
@app.route('/assets/<path:filename>')
def serve_custom_image(filename):
    decoded = urllib.parse.unquote(filename).strip()
    
    # 1. Look in images folder
    p1 = os.path.join(IMAGES_DIR, decoded)
    if os.path.isfile(p1):
        return send_file(p1)

    # 2. Look in root directory
    p2 = os.path.join(BASE_DIR, decoded)
    if os.path.isfile(p2):
        return send_file(p2)

    # 3. Case-insensitive / normalized lookup in images
    for fname in os.listdir(IMAGES_DIR):
        if fname.lower() == decoded.lower():
            return send_file(os.path.join(IMAGES_DIR, fname))

    # 4. Fallback to placeholder SVG (never broken!)
    fallback = os.path.join(IMAGES_DIR, "lumiere-placeholder.svg")
    if os.path.isfile(fallback):
        return send_file(fallback, mimetype="image/svg+xml")

    return send_from_directory(BASE_DIR, "index.html")

# Root image and static route catcher
@app.route('/<path:filename>')
def serve_root_files(filename):
    decoded = urllib.parse.unquote(filename).strip()
    
    # 1. Regular static files in root directory (e.g. style.css, script.js)
    file_path = os.path.join(BASE_DIR, decoded)
    if os.path.isfile(file_path):
        return send_file(file_path)

    # 2. Check if this is an image file in IMAGES_DIR
    p_img = os.path.join(IMAGES_DIR, decoded)
    if os.path.isfile(p_img):
        return send_file(p_img)

    # 3. Case-insensitive / normalized lookup in images
    for fname in os.listdir(IMAGES_DIR):
        if fname.lower() == decoded.lower():
            return send_file(os.path.join(IMAGES_DIR, fname))

    # 4. Fallback to placeholder if an image was requested
    if decoded.lower().endswith(IMAGE_EXTENSIONS):
        fallback = os.path.join(IMAGES_DIR, "lumiere-placeholder.svg")
        if os.path.isfile(fallback):
            return send_file(fallback, mimetype="image/svg+xml")

    return send_from_directory(BASE_DIR, "index.html")

@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")

@app.route("/admin")
def admin_page():
    return send_from_directory(BASE_DIR, "admin.html")

# ----------------- AUTHENTICATION ENDPOINTS -----------------
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    phone = data.get("phone", "").strip()
    skin_type = data.get("skin_type", "")
    hair_goals = data.get("hair_goals", "")

    if not name or not email or not password:
        return jsonify({"error": "Full Name, email and password are required."}), 400

    if "@" not in email or "." not in email:
        return jsonify({"error": "Please provide a valid email address."}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
    if cursor.fetchone():
        conn.close()
        return jsonify({"error": "An account with this email address already exists."}), 400

    pass_hash = generate_password_hash(password)
    cursor.execute("""
    INSERT INTO users (name, email, password_hash, role, phone, skin_type, hair_goals)
    VALUES (?, ?, ?, 'customer', ?, ?, ?)
    """, (name, email, pass_hash, phone, skin_type, hair_goals))
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()

    token = create_session(user_id)
    return jsonify({
        "message": "Welcome to LUMIÈRE. Your personal atelier account is created.",
        "token": token,
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
            "role": "customer",
            "phone": phone,
            "skin_type": skin_type,
            "hair_goals": hair_goals
        }
    }), 201

@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"error": "Please enter both email and password."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email, password_hash, role, phone, skin_type, hair_goals FROM users WHERE email = ?", (email,))
    user = cursor.fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password credentials."}), 401

    token = create_session(user["id"])
    return jsonify({
        "message": f"Welcome back, {user['name']}.",
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
            "phone": user["phone"],
            "skin_type": user["skin_type"],
            "hair_goals": user["hair_goals"]
        }
    })

@app.route("/api/auth/me", methods=["GET"])
@require_auth
def get_me():
    return jsonify({"user": request.user})

@app.route("/api/auth/profile", methods=["PUT"])
@require_auth
def update_profile():
    data = request.get_json() or {}
    name = data.get("name", request.user["name"]).strip()
    phone = data.get("phone", request.user["phone"]).strip()
    skin_type = data.get("skin_type", request.user["skin_type"])
    hair_goals = data.get("hair_goals", request.user["hair_goals"])

    conn = get_db()
    conn.execute("""
    UPDATE users SET name = ?, phone = ?, skin_type = ?, hair_goals = ?
    WHERE id = ?
    """, (name, phone, skin_type, hair_goals, request.user["id"]))
    conn.commit()
    conn.close()

    return jsonify({"message": "Beauty profile updated successfully.", "user": {
        "id": request.user["id"],
        "name": name,
        "email": request.user["email"],
        "role": request.user["role"],
        "phone": phone,
        "skin_type": skin_type,
        "hair_goals": hair_goals
    }})

@app.route("/api/auth/password", methods=["PUT"])
@require_auth
def change_password():
    data = request.get_json() or {}
    old_password = data.get("old_password", "")
    new_password = data.get("new_password", "")

    if not old_password or not new_password:
        return jsonify({"error": "Current password and new password are required."}), 400

    if len(new_password) < 6:
        return jsonify({"error": "New password must contain at least 6 characters."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT password_hash FROM users WHERE id = ?", (request.user["id"],))
    curr_hash = cursor.fetchone()["password_hash"]

    if not check_password_hash(curr_hash, old_password):
        conn.close()
        return jsonify({"error": "Current password does not match our records."}), 400

    new_hash = generate_password_hash(new_password)
    cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, request.user["id"]))
    conn.commit()
    conn.close()

    return jsonify({"message": "Password updated successfully."})

# Forgot Password & Reset
@app.route("/api/auth/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()

    if not email:
        return jsonify({"error": "Please provide your registered email address."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
    user = cursor.fetchone()

    if not user:
        conn.close()
        return jsonify({"error": "No account found with this email."}), 404

    reset_token = secrets.token_hex(16)
    expires = (datetime.now() + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("UPDATE users SET reset_token = ?, reset_expires = ? WHERE id = ?", (reset_token, expires, user["id"]))
    conn.commit()
    conn.close()

    return jsonify({
        "message": "Password reset authorization code generated.",
        "reset_token": reset_token,
        "instructions": "Use this verification code in the reset password modal to establish a new password."
    })

@app.route("/api/auth/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json() or {}
    token = data.get("reset_token", "").strip()
    new_password = data.get("new_password", "").strip()

    if not token or not new_password:
        return jsonify({"error": "Reset token and new password are required."}), 400

    if len(new_password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, reset_expires FROM users WHERE reset_token = ?", (token,))
    user = cursor.fetchone()

    if not user:
        conn.close()
        return jsonify({"error": "Invalid or expired password reset token."}), 400

    new_hash = generate_password_hash(new_password)
    cursor.execute("UPDATE users SET password_hash = ?, reset_token = NULL, reset_expires = NULL WHERE id = ?", (new_hash, user["id"]))
    conn.commit()
    conn.close()

    return jsonify({"message": "Password updated successfully. You may now sign in."})

@app.route("/api/auth/logout", methods=["POST"])
def logout():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1].strip()
        conn = get_db()
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
        conn.close()
    return jsonify({"message": "Logged out successfully."})

# ----------------- ADDRESSES ENDPOINTS -----------------
@app.route("/api/addresses", methods=["GET"])
@require_auth
def get_addresses():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, full_name, phone, street, city, state, zip_code, delivery_instructions, is_default
    FROM addresses WHERE user_id = ? ORDER BY is_default DESC, id DESC
    """, (request.user["id"],))
    addresses = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify({"addresses": addresses})

@app.route("/api/addresses", methods=["POST"])
@require_auth
def add_address():
    data = request.get_json() or {}
    full_name = data.get("full_name", "").strip()
    phone = data.get("phone", "").strip()
    street = data.get("street", "").strip()
    city = data.get("city", "").strip()
    state = data.get("state", "").strip()
    zip_code = data.get("zip_code", "").strip()
    delivery_instructions = data.get("delivery_instructions", "").strip()
    is_default = 1 if data.get("is_default") else 0

    if not full_name or not phone or not street or not city or not zip_code:
        return jsonify({"error": "Full name, phone, street, city, and postal code are required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    if is_default:
        cursor.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (request.user["id"],))

    cursor.execute("""
    INSERT INTO addresses (user_id, full_name, phone, street, city, state, zip_code, delivery_instructions, is_default)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (request.user["id"], full_name, phone, street, city, state, zip_code, delivery_instructions, is_default))
    conn.commit()
    conn.close()

    return jsonify({"message": "Delivery destination saved successfully."}), 201

# ----------------- COMPREHENSIVE PRODUCT CATALOGUE -----------------
@app.route("/api/products", methods=["GET"])
def get_products():
    category = request.args.get("category", "all").strip().lower()
    subcategory = request.args.get("subcategory", "").strip().lower()
    search = request.args.get("search", "").strip().lower()
    brand = request.args.get("brand", "").strip()
    suitability = request.args.get("suitability", "").strip().lower()
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    min_rating = request.args.get("min_rating", type=float)
    sort = request.args.get("sort", "featured").strip().lower()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if category and category != "all":
        query += " AND category = ?"
        params.append(category)

    if subcategory:
        query += " AND subcategory = ?"
        params.append(subcategory)

    if brand:
        query += " AND LOWER(brand) = ?"
        params.append(brand.lower())

    if suitability:
        query += " AND LOWER(suitability) LIKE ?"
        params.append(f"%{suitability}%")

    if search:
        query += " AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(ingredients) LIKE ? OR LOWER(benefits) LIKE ? OR LOWER(brand) LIKE ?)"
        wc = f"%{search}%"
        params.extend([wc, wc, wc, wc, wc])

    if min_price is not None:
        query += " AND price >= ?"
        params.append(min_price)

    if max_price is not None:
        query += " AND price <= ?"
        params.append(max_price)

    if min_rating is not None:
        query += " AND rating >= ?"
        params.append(min_rating)

    # Sorting
    if sort == "price-asc":
        query += " ORDER BY price ASC"
    elif sort == "price-desc":
        query += " ORDER BY price DESC"
    elif sort == "rating-desc":
        query += " ORDER BY rating DESC, review_count DESC"
    elif sort == "popularity":
        query += " ORDER BY review_count DESC, rating DESC"
    elif sort == "newest":
        query += " ORDER BY id DESC"
    else:
        query += " ORDER BY is_featured DESC, is_bestseller DESC, id ASC"

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()

    cursor.execute("SELECT DISTINCT subcategory FROM products WHERE subcategory IS NOT NULL AND subcategory != '' ORDER BY subcategory")
    subcategories = [r[0] for r in cursor.fetchall()]

    cursor.execute("SELECT DISTINCT brand FROM products WHERE brand IS NOT NULL AND brand != '' ORDER BY brand")
    brands = [r[0] for r in cursor.fetchall()]

    conn.close()

    products = [dict(row) for row in rows]
    return jsonify({
        "products": products,
        "total": len(products),
        "available_subcategories": subcategories,
        "available_brands": brands
    })

@app.route("/api/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Formulation not found in atelier catalog."}), 404

    product = dict(row)

    # Fetch reviews
    cursor.execute("""
    SELECT id, user_name, rating, comment, is_verified, created_at
    FROM reviews WHERE product_id = ? ORDER BY id DESC
    """, (product_id,))
    product["reviews"] = [dict(r) for r in cursor.fetchall()]

    # Fetch related formulations in same category
    cursor.execute("""
    SELECT id, name, category, subcategory, brand, price, original_price, discount_percent, image, rating
    FROM products WHERE category = ? AND id != ? LIMIT 4
    """, (product["category"], product_id))
    product["related_products"] = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return jsonify({"product": product})

@app.route("/api/products/batch", methods=["POST"])
def get_products_batch():
    data = request.get_json() or {}
    ids = data.get("ids", [])
    if not ids:
        return jsonify({"products": []})

    placeholders = ",".join(["?"] * len(ids))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM products WHERE id IN ({placeholders})", ids)
    products = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"products": products})

# Customer Verified Reviews (Requires authenticated purchase of formulation)
@app.route("/api/products/<int:product_id>/reviews", methods=["POST"])
def add_product_review(product_id):
    data = request.get_json() or {}
    rating = data.get("rating")
    comment = data.get("comment", "").strip()

    user = get_current_user()
    if not user:
        return jsonify({"error": "Authentication required. Please sign in to submit a review."}), 401

    if not rating or not (1 <= int(rating) <= 5):
        return jsonify({"error": "Please provide a valid rating between 1 and 5 stars."}), 400

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id, name, rating, review_count FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        return jsonify({"error": "Product not found."}), 404

    # Check verified purchase
    is_verified = 0
    if user.get("role") == "admin":
        is_verified = 1
    else:
        cursor.execute("""
        SELECT oi.id FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        WHERE oi.product_id = ? AND o.user_id = ?
        """, (product_id, user["id"]))
        if cursor.fetchone():
            is_verified = 1

    cursor.execute("""
    INSERT INTO reviews (product_id, user_id, user_name, rating, comment, is_verified, is_demo)
    VALUES (?, ?, ?, ?, ?, ?, 0)
    """, (product_id, user["id"], user["name"], int(rating), comment, is_verified))

    # Recalculate rating
    cursor.execute("SELECT AVG(rating), COUNT(*) FROM reviews WHERE product_id = ?", (product_id,))
    avg_rating, count = cursor.fetchone()
    new_avg = round(avg_rating or 5.0, 1)

    cursor.execute("UPDATE products SET rating = ?, review_count = ? WHERE id = ?", (new_avg, count, product_id))
    conn.commit()
    conn.close()

    return jsonify({
        "message": "Thank you. Your review has been published.",
        "new_rating": new_avg,
        "review_count": count,
        "is_verified": bool(is_verified)
    }), 201

# ----------------- CART & WISHLIST -----------------
@app.route("/api/cart", methods=["GET"])
@require_auth
def get_cart():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT c.id, c.product_id, c.size, c.quantity, c.price,
           p.name, p.image, p.stock, p.category, p.brand
    FROM cart c
    JOIN products p ON c.product_id = p.id
    WHERE c.user_id = ?
    """, (request.user["id"],))
    items = [dict(r) for r in cursor.fetchall()]
    conn.close()

    subtotal = sum(item["price"] * item["quantity"] for item in items)
    return jsonify({"items": items, "subtotal": round(subtotal, 2), "total_items": sum(i["quantity"] for i in items)})

@app.route("/api/cart", methods=["POST"])
@require_auth
def add_to_cart():
    data = request.get_json() or {}
    product_id = data.get("product_id")
    size = data.get("size", "50 mL")
    quantity = int(data.get("quantity", 1))

    if not product_id or quantity <= 0:
        return jsonify({"error": "Valid product ID and quantity required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price, stock FROM products WHERE id = ?", (product_id,))
    product = cursor.fetchone()
    if not product:
        conn.close()
        return jsonify({"error": "Formulation not found."}), 404

    if product["stock"] < quantity:
        conn.close()
        return jsonify({"error": f"Only {product['stock']} units available in atelier stock."}), 400

    base_price = product["price"]
    final_price = base_price * 0.4 if size in ["10 mL", "15 mL"] else base_price

    cursor.execute("SELECT id, quantity FROM cart WHERE user_id = ? AND product_id = ? AND size = ?",
                   (request.user["id"], product_id, size))
    existing = cursor.fetchone()

    if existing:
        new_qty = existing["quantity"] + quantity
        if new_qty > product["stock"]:
            conn.close()
            return jsonify({"error": f"Cannot exceed available stock of {product['stock']} units."}), 400
        cursor.execute("UPDATE cart SET quantity = ? WHERE id = ?", (new_qty, existing["id"]))
    else:
        cursor.execute("""
        INSERT INTO cart (user_id, product_id, size, quantity, price)
        VALUES (?, ?, ?, ?, ?)
        """, (request.user["id"], product_id, size, quantity, final_price))

    conn.commit()
    conn.close()
    return jsonify({"message": f"Added {product['name']} ({size}) to your bag."})

@app.route("/api/cart/<int:item_id>", methods=["PUT"])
@require_auth
def update_cart_item(item_id):
    data = request.get_json() or {}
    quantity = int(data.get("quantity", 1))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT c.id, c.product_id, p.stock, p.name 
    FROM cart c 
    JOIN products p ON c.product_id = p.id 
    WHERE c.id = ? AND c.user_id = ?
    """, (item_id, request.user["id"]))
    item = cursor.fetchone()

    if not item:
        conn.close()
        return jsonify({"error": "Cart item not found."}), 404

    if quantity <= 0:
        cursor.execute("DELETE FROM cart WHERE id = ?", (item_id,))
    else:
        if quantity > item["stock"]:
            conn.close()
            return jsonify({"error": f"Only {item['stock']} units available in stock."}), 400
        cursor.execute("UPDATE cart SET quantity = ? WHERE id = ?", (quantity, item_id))

    conn.commit()
    conn.close()
    return jsonify({"message": "Cart updated."})

@app.route("/api/cart/<int:item_id>", methods=["DELETE"])
@require_auth
def delete_cart_item(item_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM cart WHERE id = ? AND user_id = ?", (item_id, request.user["id"]))
    conn.commit()
    conn.close()
    return jsonify({"message": "Formulation removed from bag."})

@app.route("/api/wishlist", methods=["GET"])
@require_auth
def get_wishlist():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT w.id, w.product_id, p.name, p.brand, p.price, p.original_price, p.image, p.category, p.stock
    FROM wishlist w
    JOIN products p ON w.product_id = p.id
    WHERE w.user_id = ?
    """, (request.user["id"],))
    items = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"wishlist": items, "product_ids": [i["product_id"] for i in items]})

@app.route("/api/wishlist/toggle", methods=["POST"])
@require_auth
def toggle_wishlist():
    data = request.get_json() or {}
    product_id = data.get("product_id")

    if not product_id:
        return jsonify({"error": "Product ID required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?", (request.user["id"], product_id))
    existing = cursor.fetchone()

    if existing:
        cursor.execute("DELETE FROM wishlist WHERE id = ?", (existing["id"],))
        action = "removed"
    else:
        cursor.execute("INSERT INTO wishlist (user_id, product_id) VALUES (?, ?)", (request.user["id"], product_id))
        action = "added"

    conn.commit()
    conn.close()
    return jsonify({"message": f"Formulation {action} from your wishlist.", "action": action})

# ----------------- COUPONS & DISCOUNT ENGINE -----------------
@app.route("/api/coupons/validate", methods=["POST"])
def validate_coupon():
    data = request.get_json() or {}
    code = data.get("code", "").strip().upper()
    subtotal = float(data.get("subtotal", 0.0))
    is_member = bool(data.get("is_member", False))

    if not code:
        return jsonify({"error": "Promo code is required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT code, discount_type, discount_value, min_order_value, max_discount, usage_limit, times_used, is_active, expires_at
    FROM coupons WHERE code = ?
    """, (code,))
    coupon = cursor.fetchone()
    conn.close()

    if not coupon or not coupon["is_active"]:
        return jsonify({"error": "Invalid or inactive promo code."}), 400

    if coupon["times_used"] >= coupon["usage_limit"]:
        return jsonify({"error": "This promo code has reached its maximum redemption limit."}), 400

    if subtotal < coupon["min_order_value"]:
        return jsonify({"error": f"Minimum order subtotal of ${coupon['min_order_value']:.2f} required for {coupon['code']}."}), 400

    discount_calc = 0.0
    if coupon["discount_type"] == "percentage":
        discount_calc = subtotal * (coupon["discount_value"] / 100.0)
        if coupon["max_discount"]:
            discount_calc = min(discount_calc, coupon["max_discount"])
    else:
        discount_calc = min(coupon["discount_value"], subtotal)

    member_discount = (subtotal * 0.10) if is_member else 0.0

    return jsonify({
        "valid": True,
        "code": coupon["code"],
        "discount_type": coupon["discount_type"],
        "discount_value": coupon["discount_value"],
        "coupon_discount": round(discount_calc, 2),
        "member_discount": round(member_discount, 2),
        "total_discount": round(discount_calc + member_discount, 2),
        "message": f"Promo code {coupon['code']} applied successfully!"
    })

# ----------------- CHECKOUT & PAYMENT INTEGRATION -----------------
@app.route("/api/checkout/calculate", methods=["POST"])
def calculate_checkout():
    data = request.get_json() or {}
    items = data.get("items", [])
    coupon_code = data.get("coupon_code", "").strip().upper()
    shipping_speed = data.get("shipping_speed", "standard")
    is_member = bool(data.get("is_member", False))

    subtotal = 0.0
    conn = get_db()
    cursor = conn.cursor()

    verified_items = []
    for it in items:
        pid = it.get("product_id")
        qty = int(it.get("quantity", 1))
        size = it.get("size", "50 mL")

        cursor.execute("SELECT id, name, price, stock, image FROM products WHERE id = ?", (pid,))
        prod = cursor.fetchone()
        if prod:
            base_price = prod["price"]
            unit_price = base_price * 0.4 if size in ["10 mL", "15 mL"] else base_price
            line_total = unit_price * qty
            subtotal += line_total
            verified_items.append({
                "product_id": prod["id"],
                "name": prod["name"],
                "size": size,
                "price": round(unit_price, 2),
                "quantity": qty,
                "line_total": round(line_total, 2),
                "image": prod["image"],
                "in_stock": prod["stock"] >= qty
            })

    member_discount = round(subtotal * 0.10, 2) if is_member else 0.0
    coupon_discount = 0.0

    if coupon_code:
        cursor.execute("SELECT discount_type, discount_value, min_order_value, max_discount, is_active FROM coupons WHERE code = ?", (coupon_code,))
        c = cursor.fetchone()
        if c and c["is_active"] and subtotal >= c["min_order_value"]:
            if c["discount_type"] == "percentage":
                cd = subtotal * (c["discount_value"] / 100.0)
                if c["max_discount"]:
                    cd = min(cd, c["max_discount"])
                coupon_discount = round(cd, 2)
            else:
                coupon_discount = round(min(c["discount_value"], subtotal), 2)

    conn.close()

    shipping_cost = 15.00 if shipping_speed in ["express", "VIP Express"] else 0.00
    total_discount = min(subtotal, round(member_discount + coupon_discount, 2))
    final_total = max(0.0, round(subtotal - total_discount + shipping_cost, 2))

    return jsonify({
        "items": verified_items,
        "subtotal": round(subtotal, 2),
        "member_discount": member_discount,
        "coupon_discount": coupon_discount,
        "total_discount": total_discount,
        "shipping_cost": shipping_cost,
        "final_total": final_total
    })

# Razorpay Test Mode Order Creation
@app.route("/api/payments/razorpay/create-order", methods=["POST"])
def razorpay_create_order():
    data = request.get_json() or {}
    amount = float(data.get("amount", 0.0))

    if amount <= 0:
        return jsonify({"error": "Invalid order amount."}), 400

    amount_in_paise = int(round(amount * 100))
    receipt_id = f"rcpt_{int(datetime.now().timestamp())}_{random.randint(100, 999)}"

    if razorpay_client:
        try:
            rzp_order = razorpay_client.order.create({
                "amount": amount_in_paise,
                "currency": "INR",
                "receipt": receipt_id,
                "payment_capture": 1
            })
            return jsonify({
                "razorpay_order_id": rzp_order["id"],
                "amount": rzp_order["amount"],
                "currency": "INR",
                "key_id": RAZORPAY_KEY_ID
            })
        except Exception as e:
            print(f"Razorpay live error, falling back to test simulator: {e}")

    # Test Mode Deterministic Order
    mock_order_id = f"order_rzp_test_{int(datetime.now().timestamp())}_{random.randint(1000, 9999)}"
    return jsonify({
        "razorpay_order_id": mock_order_id,
        "amount": amount_in_paise,
        "currency": "INR",
        "key_id": RAZORPAY_KEY_ID,
        "is_test_mode": True,
        "message": "Razorpay test mode order initiated."
    })

# Razorpay Payment Verification
@app.route("/api/payments/razorpay/verify", methods=["POST"])
def razorpay_verify_payment():
    data = request.get_json() or {}
    razorpay_order_id = data.get("razorpay_order_id")
    razorpay_payment_id = data.get("razorpay_payment_id")
    razorpay_signature = data.get("razorpay_signature")

    if not razorpay_order_id or not razorpay_payment_id:
        return jsonify({"error": "Missing Razorpay verification parameters."}), 400

    is_valid = False
    if razorpay_client and razorpay_signature:
        try:
            params_dict = {
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature
            }
            razorpay_client.utility.verify_payment_signature(params_dict)
            is_valid = True
        except Exception:
            is_valid = False
    else:
        # In test mode, verify presence of IDs
        is_valid = bool(razorpay_payment_id and razorpay_order_id)

    if not is_valid:
        return jsonify({"verified": False, "error": "Signature verification failed."}), 400

    return jsonify({
        "verified": True,
        "razorpay_order_id": razorpay_order_id,
        "razorpay_payment_id": razorpay_payment_id,
        "message": "Payment verified successfully."
    })

# Place Order Endpoint
@app.route("/api/orders/place", methods=["POST"])
def place_order():
    data = request.get_json() or {}
    user = get_current_user()
    user_id = user["id"] if user else None

    customer_name = data.get("customer_name", "").strip()
    customer_email = data.get("customer_email", "").strip().lower()
    customer_phone = data.get("customer_phone", "").strip()
    shipping_address = data.get("shipping_address", "").strip()
    city = data.get("city", "").strip()
    zip_code = data.get("zip_code", "").strip()
    shipping_method = data.get("shipping_method", "Standard Delivery")
    payment_method = data.get("payment_method", "COD")
    razorpay_order_id = data.get("razorpay_order_id")
    razorpay_payment_id = data.get("razorpay_payment_id")
    coupon_code = data.get("coupon_code", "").strip().upper()
    items = data.get("items", [])

    if not customer_name or not customer_phone or not shipping_address or not city or not zip_code:
        return jsonify({"error": "Please fill out complete delivery details."}), 400

    if not items:
        return jsonify({"error": "Your bag is empty."}), 400

    conn = get_db()
    cursor = conn.cursor()

    subtotal = 0.0
    verified_line_items = []
    for it in items:
        pid = it.get("product_id")
        qty = int(it.get("quantity", 1))
        size = it.get("size", "50 mL")

        cursor.execute("SELECT id, name, price, stock, image FROM products WHERE id = ?", (pid,))
        prod = cursor.fetchone()
        if not prod:
            conn.close()
            return jsonify({"error": f"Formulation ID {pid} does not exist."}), 400

        if prod["stock"] < qty:
            conn.close()
            return jsonify({"error": f"Only {prod['stock']} units of '{prod['name']}' are available."}), 400

        base_price = prod["price"]
        unit_price = base_price * 0.4 if size in ["10 mL", "15 mL"] else base_price
        line_total = unit_price * qty
        subtotal += line_total

        verified_line_items.append({
            "product_id": prod["id"],
            "name": prod["name"],
            "image": prod["image"],
            "size": size,
            "price": unit_price,
            "quantity": qty,
            "line_total": line_total
        })

    member_discount = (subtotal * 0.10) if user else 0.0
    coupon_discount = 0.0

    if coupon_code:
        cursor.execute("SELECT id, discount_type, discount_value, min_order_value, max_discount, usage_limit, times_used, is_active FROM coupons WHERE code = ?", (coupon_code,))
        c = cursor.fetchone()
        if c and c["is_active"] and subtotal >= c["min_order_value"] and c["times_used"] < c["usage_limit"]:
            if c["discount_type"] == "percentage":
                cd = subtotal * (c["discount_value"] / 100.0)
                if c["max_discount"]:
                    cd = min(cd, c["max_discount"])
                coupon_discount = cd
            else:
                coupon_discount = min(c["discount_value"], subtotal)
            cursor.execute("UPDATE coupons SET times_used = times_used + 1 WHERE id = ?", (c["id"],))

    shipping_cost = 15.00 if "VIP" in shipping_method or "Express" in shipping_method else 0.00
    total_discount = min(subtotal, round(member_discount + coupon_discount, 2))
    final_total = max(0.0, round(subtotal - total_discount + shipping_cost, 2))

    payment_status = "Paid" if (payment_method in ["Razorpay", "Credit Card", "Card", "UPI"]) else "Pending"
    order_status = "Confirmed" if payment_status == "Paid" else "Order Placed"
    order_number = f"LUM-{random.randint(100000, 999999)}"

    cursor.execute("""
    INSERT INTO orders (
        order_number, user_id, customer_name, customer_email, customer_phone,
        shipping_address, city, zip_code, shipping_method, shipping_cost,
        subtotal, discount_amount, coupon_code, total_amount, payment_method,
        payment_status, razorpay_order_id, razorpay_payment_id, order_status
    ) VALUES (
        ?, ?, ?, ?, ?,
        ?, ?, ?, ?, ?,
        ?, ?, ?, ?, ?,
        ?, ?, ?, ?
    )
    """, (
        order_number, user_id, customer_name, customer_email, customer_phone,
        shipping_address, city, zip_code, shipping_method, shipping_cost,
        subtotal, total_discount, coupon_code, final_total, payment_method,
        payment_status, razorpay_order_id, razorpay_payment_id, order_status
    ))
    order_id = cursor.lastrowid

    # Insert items and decrement inventory stock
    for item in verified_line_items:
        cursor.execute("""
        INSERT INTO order_items (order_id, product_id, product_name, product_image, size, price, quantity, total)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (order_id, item["product_id"], item["name"], item["image"], item["size"], item["price"], item["quantity"], item["line_total"]))

        cursor.execute("UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?", (item["quantity"], item["product_id"]))

    # Insert chronological tracking records
    cursor.execute("""
    INSERT INTO order_tracking (order_id, stage, status_text, location)
    VALUES (?, 'Order Placed', 'Your order was successfully recorded in our atelier ledger.', 'Lumiere Online Atelier')
    """, (order_id,))

    if payment_status == "Paid":
        cursor.execute("""
        INSERT INTO order_tracking (order_id, stage, status_text, location)
        VALUES (?, 'Confirmed', 'Payment verified and concierge confirmed order for fulfillment.', 'Lumiere Central Atelier')
        """, (order_id,))

    # Clear user bag if authenticated
    if user_id:
        cursor.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Order placed successfully.",
        "order_number": order_number,
        "order_id": order_id,
        "total": f"${final_total:.2f}",
        "customer_name": customer_name,
        "order_status": order_status,
        "payment_status": payment_status
    }), 201

# ----------------- ORDERS & TRACKING -----------------
@app.route("/api/orders", methods=["GET"])
@require_auth
def get_user_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, order_number, total_amount, subtotal, discount_amount, shipping_cost,
           payment_method, payment_status, order_status, created_at
    FROM orders WHERE user_id = ? OR customer_email = ?
    ORDER BY id DESC
    """, (request.user["id"], request.user["email"]))
    orders = []
    for o in cursor.fetchall():
        od = dict(o)
        cursor.execute("SELECT product_name, product_image, size, price, quantity, total FROM order_items WHERE order_id = ?", (od["id"],))
        od["items"] = [dict(i) for i in cursor.fetchall()]
        od["item_count"] = sum(i["quantity"] for i in od["items"])
        orders.append(od)
    conn.close()
    return jsonify({"orders": orders})

@app.route("/api/orders/<order_number>", methods=["GET"])
def get_order_detail(order_number):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders WHERE order_number = ?", (order_number,))
    order_row = cursor.fetchone()
    if not order_row:
        conn.close()
        return jsonify({"error": "Order not found."}), 404

    order = dict(order_row)
    cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order["id"],))
    order["items"] = [dict(i) for i in cursor.fetchall()]

    cursor.execute("SELECT stage, status_text, location, timestamp FROM order_tracking WHERE order_id = ? ORDER BY id ASC", (order["id"],))
    order["tracking_timeline"] = [dict(t) for t in cursor.fetchall()]

    conn.close()
    return jsonify({"order": order})

@app.route("/api/orders/<order_number>/cancel", methods=["POST"])
@require_auth
def cancel_order(order_number):
    data = request.get_json() or {}
    reason = data.get("reason", "Customer requested cancellation prior to dispatch.").strip()

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, order_status FROM orders WHERE order_number = ? AND (user_id = ? OR customer_email = ?)",
                   (order_number, request.user["id"], request.user["email"]))
    order = cursor.fetchone()

    if not order:
        conn.close()
        return jsonify({"error": "Order not found."}), 404

    if order["order_status"] in ["Shipped", "Out for Delivery", "Delivered", "Cancelled"]:
        conn.close()
        return jsonify({"error": f"Cannot cancel order in '{order['order_status']}' status."}), 400

    cursor.execute("UPDATE orders SET order_status = 'Cancelled', cancellation_reason = ? WHERE id = ?", (reason, order["id"]))
    cursor.execute("""
    INSERT INTO order_tracking (order_id, stage, status_text, location)
    VALUES (?, 'Cancelled', ?, 'Lumiere Operations')
    """, (order["id"], f"Order cancelled: {reason}"))

    # Restock inventory
    cursor.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order["id"],))
    for it in cursor.fetchall():
        if it["product_id"]:
            cursor.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (it["quantity"], it["product_id"]))

    conn.commit()
    conn.close()
    return jsonify({"message": f"Order {order_number} has been cancelled and stock replenished."})

@app.route("/api/orders/<order_number>/return", methods=["POST"])
@require_auth
def request_return(order_number):
    data = request.get_json() or {}
    reason = data.get("reason", "").strip()

    if not reason:
        return jsonify({"error": "Please provide the reason for your return request."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, order_status FROM orders WHERE order_number = ? AND (user_id = ? OR customer_email = ?)",
                   (order_number, request.user["id"], request.user["email"]))
    order = cursor.fetchone()

    if not order:
        conn.close()
        return jsonify({"error": "Order not found."}), 404

    if order["order_status"] != "Delivered":
        conn.close()
        return jsonify({"error": "Return requests can only be initiated for delivered orders."}), 400

    cursor.execute("""
    UPDATE orders SET order_status = 'Return Requested', return_reason = ?, refund_status = 'Under Review' WHERE id = ?
    """, (reason, order["id"]))

    cursor.execute("""
    INSERT INTO order_tracking (order_id, stage, status_text, location)
    VALUES (?, 'Return Requested', ?, 'Concierge Resolution Desk')
    """, (order["id"], f"Return request initiated: {reason}"))

    conn.commit()
    conn.close()
    return jsonify({"message": "Return request submitted. Our concierge team will review it within 24 hours."})

# ----------------- ADMIN DASHBOARD ENDPOINTS -----------------
@app.route("/api/admin/metrics", methods=["GET"])
@require_admin
def admin_metrics():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE payment_status = 'Paid' OR order_status = 'Delivered'")
    total_sales = round(cursor.fetchone()[0], 2)

    cursor.execute("SELECT COUNT(*) FROM orders")
    total_orders = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'customer'")
    total_customers = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM products")
    total_products = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM orders WHERE order_status IN ('Order Placed', 'Confirmed', 'Processing')")
    pending_orders = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM products WHERE stock < 10")
    low_stock_count = cursor.fetchone()[0]

    cursor.execute("""
    SELECT id, order_number, customer_name, total_amount, payment_status, order_status, created_at
    FROM orders ORDER BY id DESC LIMIT 6
    """)
    recent_orders = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return jsonify({
        "metrics": {
            "total_sales": total_sales,
            "total_orders": total_orders,
            "total_customers": total_customers,
            "total_products": total_products,
            "pending_orders": pending_orders,
            "low_stock_count": low_stock_count
        },
        "recent_orders": recent_orders
    })

@app.route("/api/admin/products", methods=["POST"])
@require_admin
def admin_add_product():
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    brand = data.get("brand", "LUMIÈRE").strip()
    category = data.get("category", "skincare").strip().lower()
    subcategory = data.get("subcategory", "serum").strip().lower()
    product_type = data.get("product_type", f"Luxury {name}").strip()
    price = float(data.get("price", 0.0))
    original_price = float(data.get("original_price")) if data.get("original_price") else (price * 1.2)
    stock = int(data.get("stock", 50))
    image = data.get("image", "images/glowveil-vitamin-c-essence.jpeg").strip()
    short_desc = data.get("short_desc", "").strip()
    description = data.get("description", "").strip()
    benefits = data.get("benefits", "").strip()
    ingredients = data.get("ingredients", "").strip()
    usage = data.get("usage_instructions", "").strip()
    suitability = data.get("suitability", "All Skin Types").strip()
    size = data.get("size", "50 mL").strip()

    if not name or price <= 0:
        return jsonify({"error": "Product name and positive price are required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO products (
        name, brand, category, subcategory, product_type,
        price, original_price, discount_percent,
        short_desc, description, benefits, ingredients,
        usage_instructions, suitability, size, stock, image
    ) VALUES (
        ?, ?, ?, ?, ?,
        ?, ?, ?,
        ?, ?, ?, ?,
        ?, ?, ?, ?, ?
    )
    """, (
        name, brand, category, subcategory, product_type,
        price, original_price, int(round((1 - price/original_price) * 100)) if original_price > price else 0,
        short_desc, description, benefits, ingredients,
        usage, suitability, size, stock, image
    ))
    pid = cursor.lastrowid
    conn.commit()
    conn.close()

    return jsonify({"message": f"Formulation '{name}' added to catalog.", "product_id": pid}), 201

@app.route("/api/admin/products/<int:product_id>", methods=["PUT"])
@require_admin
def admin_update_product(product_id):
    data = request.get_json() or {}
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM products WHERE id = ?", (product_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"error": "Product not found."}), 404

    price = float(data.get("price", 0.0))
    orig_price = float(data.get("original_price")) if data.get("original_price") else price

    cursor.execute("""
    UPDATE products SET
        name = ?, brand = ?, category = ?, subcategory = ?, product_type = ?,
        price = ?, original_price = ?, stock = ?, image = ?,
        short_desc = ?, description = ?, benefits = ?, ingredients = ?,
        usage_instructions = ?, suitability = ?, size = ?
    WHERE id = ?
    """, (
        data.get("name"), data.get("brand", "LUMIÈRE"), data.get("category"), data.get("subcategory"), data.get("product_type"),
        price, orig_price, int(data.get("stock", 0)), data.get("image"),
        data.get("short_desc"), data.get("description"), data.get("benefits"), data.get("ingredients"),
        data.get("usage_instructions"), data.get("suitability"), data.get("size", "50 mL"),
        product_id
    ))
    conn.commit()
    conn.close()
    return jsonify({"message": "Formulation details updated."})

@app.route("/api/admin/products/<int:product_id>", methods=["DELETE"])
@require_admin
def admin_delete_product(product_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Formulation deleted successfully."})

@app.route("/api/admin/products/<int:product_id>/stock", methods=["PATCH"])
@require_admin
def admin_update_stock(product_id):
    data = request.get_json() or {}
    stock = int(data.get("stock", 0))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE products SET stock = ? WHERE id = ?", (stock, product_id))
    conn.commit()
    conn.close()
    return jsonify({"message": "Stock count updated successfully.", "stock": stock})

@app.route("/api/admin/orders", methods=["GET"])
@require_admin
def admin_get_orders():
    status = request.args.get("status", "").strip()
    search = request.args.get("search", "").strip()

    query = "SELECT * FROM orders WHERE 1=1"
    params = []

    if status:
        query += " AND order_status = ?"
        params.append(status)

    if search:
        query += " AND (order_number LIKE ? OR customer_name LIKE ? OR customer_email LIKE ?)"
        wc = f"%{search}%"
        params.extend([wc, wc, wc])

    query += " ORDER BY id DESC"

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(query, params)
    orders = []
    for o in cursor.fetchall():
        od = dict(o)
        cursor.execute("SELECT product_name, size, price, quantity FROM order_items WHERE order_id = ?", (od["id"],))
        od["items"] = [dict(i) for i in cursor.fetchall()]
        orders.append(od)

    conn.close()
    return jsonify({"orders": orders})

@app.route("/api/admin/orders/<order_number>/status", methods=["PATCH"])
@require_admin
def admin_update_order_status(order_number):
    data = request.get_json() or {}
    new_status = data.get("order_status")
    tracking_note = data.get("tracking_note", f"Order status transitioned to {new_status}")
    location = data.get("location", "Lumiere Logistics Hub")

    if not new_status:
        return jsonify({"error": "New order status is required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM orders WHERE order_number = ?", (order_number,))
    order = cursor.fetchone()
    if not order:
        conn.close()
        return jsonify({"error": "Order not found."}), 404

    cursor.execute("UPDATE orders SET order_status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (new_status, order["id"]))
    cursor.execute("""
    INSERT INTO order_tracking (order_id, stage, status_text, location)
    VALUES (?, ?, ?, ?)
    """, (order["id"], new_status, tracking_note, location))

    conn.commit()
    conn.close()
    return jsonify({"message": f"Order {order_number} status updated to '{new_status}'."})

@app.route("/api/admin/orders/<order_number>/refund-action", methods=["PATCH"])
@require_admin
def admin_refund_action(order_number):
    data = request.get_json() or {}
    action = data.get("action")
    note = data.get("note", "").strip()

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, total_amount FROM orders WHERE order_number = ?", (order_number,))
    order = cursor.fetchone()
    if not order:
        conn.close()
        return jsonify({"error": "Order not found."}), 404

    if action == "approve":
        cursor.execute("""
        UPDATE orders SET order_status = 'Returned', refund_status = 'Refund Processed', payment_status = 'Refunded'
        WHERE id = ?
        """, (order["id"],))
        msg = f"Return approved. Refund of ${order['total_amount']:.2f} credited."
        stage = "Refund Completed"
        # Restock
        cursor.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order["id"],))
        for it in cursor.fetchall():
            if it["product_id"]:
                cursor.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (it["quantity"], it["product_id"]))
    else:
        cursor.execute("""
        UPDATE orders SET refund_status = 'Rejected'
        WHERE id = ?
        """, (order["id"],))
        msg = "Return request rejected."
        stage = "Return Rejected"

    cursor.execute("""
    INSERT INTO order_tracking (order_id, stage, status_text, location)
    VALUES (?, ?, ?, 'Concierge Resolution Desk')
    """, (order["id"], stage, note or msg))

    conn.commit()
    conn.close()
    return jsonify({"message": msg})

@app.route("/api/admin/customers", methods=["GET"])
@require_admin
def admin_get_customers():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT u.id, u.name, u.email, u.phone, u.role, u.skin_type, u.hair_goals, u.created_at,
           COUNT(o.id) as order_count,
           COALESCE(SUM(o.total_amount), 0) as lifetime_spent
    FROM users u
    LEFT JOIN orders o ON u.id = o.user_id
    GROUP BY u.id
    ORDER BY u.id DESC
    """)
    customers = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"customers": customers})

@app.route("/api/admin/coupons", methods=["GET"])
@require_admin
def admin_get_coupons():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM coupons ORDER BY id DESC")
    coupons = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"coupons": coupons})

@app.route("/api/admin/coupons", methods=["POST"])
@require_admin
def admin_add_coupon():
    data = request.get_json() or {}
    code = data.get("code", "").strip().upper()
    discount_type = data.get("discount_type", "percentage")
    discount_value = float(data.get("discount_value", 10.0))
    min_order_value = float(data.get("min_order_value", 0.0))
    max_discount = float(data.get("max_discount")) if data.get("max_discount") else None
    usage_limit = int(data.get("usage_limit", 100))
    expires_at = (datetime.now() + timedelta(days=int(data.get("days_valid", 90)))).strftime("%Y-%m-%d %H:%M:%S")

    if not code or discount_value <= 0:
        return jsonify({"error": "Coupon code and positive discount value are required."}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
        INSERT INTO coupons (code, discount_type, discount_value, min_order_value, max_discount, usage_limit, expires_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (code, discount_type, discount_value, min_order_value, max_discount, usage_limit, expires_at))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "A promo code with this name already exists."}), 400

    conn.close()
    return jsonify({"message": f"Coupon '{code}' created."}), 201

@app.route("/api/admin/coupons/<int:coupon_id>/toggle", methods=["PATCH"])
@require_admin
def admin_toggle_coupon(coupon_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE coupons SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE id = ?", (coupon_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Coupon status toggled."})

@app.route("/api/admin/coupons/<int:coupon_id>", methods=["DELETE"])
@require_admin
def admin_delete_coupon(coupon_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM coupons WHERE id = ?", (coupon_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Coupon deleted."})

@app.route("/api/admin/inventory", methods=["GET"])
@require_admin
def admin_inventory():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, category, subcategory, price, stock FROM products ORDER BY stock ASC")
    products = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"inventory": products})

# ----------------- INQUIRIES & NEWSLETTER -----------------
@app.route("/api/contact", methods=["POST"])
def submit_contact():
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip()
    subject = data.get("subject", "").strip()
    message = data.get("message", "").strip()

    if not name or not email or not message:
        return jsonify({"error": "Please provide your name, email, and message."}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO contacts (name, email, subject, message) VALUES (?, ?, ?, ?)",
                   (name, email, subject, message))
    conn.commit()
    conn.close()
    return jsonify({"message": "Thank you for contacting LUMIÈRE Concierge. Our specialists will respond shortly."}), 201

@app.route("/api/newsletter", methods=["POST"])
def subscribe_newsletter():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()

    if not email or "@" not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO newsletters (email) VALUES (?)", (email,))
        conn.commit()
        msg = "Welcome to the LUMIÈRE Society. Check your inbox for formulation previews."
    except sqlite3.IntegrityError:
        msg = "You are already a member of the LUMIÈRE Society."

    conn.close()
    return jsonify({"message": msg}), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Starting LUMIÈRE Beauty Full-Stack Server on http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
