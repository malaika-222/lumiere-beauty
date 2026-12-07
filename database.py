import sqlite3
import os
import json
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lumiere.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # 1. Users Table with Reset Tokens
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'customer',
        phone TEXT,
        skin_type TEXT,
        hair_goals TEXT,
        reset_token TEXT,
        reset_expires TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 2. Addresses Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS addresses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        full_name TEXT NOT NULL,
        phone TEXT NOT NULL,
        street TEXT NOT NULL,
        city TEXT NOT NULL,
        state TEXT,
        zip_code TEXT NOT NULL,
        delivery_instructions TEXT,
        is_default INTEGER DEFAULT 0
    )
    """)

    # 3. Products Table (Upgraded with all requested fields)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        brand TEXT DEFAULT 'LUMIÈRE',
        category TEXT NOT NULL, -- 'skincare' or 'haircare'
        subcategory TEXT NOT NULL, -- 'cleanser', 'face-wash', 'toner', 'serum', 'moisturizer', 'sunscreen', 'face-mask', 'exfoliator', 'eye-cream', 'lip-care', 'shampoo', 'conditioner', 'hair-oil', 'hair-mask', 'hair-serum', 'hair-treatment', 'styling'
        product_type TEXT NOT NULL,
        price REAL NOT NULL,
        original_price REAL,
        discount_percent INTEGER DEFAULT 0,
        short_desc TEXT,
        description TEXT,
        benefits TEXT,
        ingredients TEXT,
        usage_instructions TEXT,
        suitability TEXT,
        size TEXT DEFAULT '50 mL',
        stock INTEGER DEFAULT 50,
        rating REAL DEFAULT 4.9,
        review_count INTEGER DEFAULT 128,
        image TEXT NOT NULL,
        additional_images TEXT, -- JSON array
        is_featured INTEGER DEFAULT 1,
        is_bestseller INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 4. Cart Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        size TEXT DEFAULT '50 mL',
        quantity INTEGER DEFAULT 1,
        price REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, product_id, size)
    )
    """)

    # 5. Wishlist Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wishlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, product_id)
    )
    """)

    # 6. Coupons Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS coupons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        discount_type TEXT NOT NULL, -- 'percentage' or 'fixed'
        discount_value REAL NOT NULL,
        min_order_value REAL DEFAULT 0.0,
        max_discount REAL,
        usage_limit INTEGER DEFAULT 500,
        times_used INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        expires_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 7. Orders Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT UNIQUE NOT NULL,
        user_id INTEGER REFERENCES users(id),
        customer_name TEXT NOT NULL,
        customer_email TEXT NOT NULL,
        customer_phone TEXT NOT NULL,
        shipping_address TEXT NOT NULL,
        city TEXT NOT NULL,
        zip_code TEXT NOT NULL,
        shipping_method TEXT DEFAULT 'Standard Delivery',
        shipping_cost REAL DEFAULT 0.0,
        subtotal REAL NOT NULL,
        discount_amount REAL DEFAULT 0.0,
        coupon_code TEXT,
        total_amount REAL NOT NULL,
        payment_method TEXT NOT NULL,
        payment_status TEXT DEFAULT 'Pending',
        razorpay_order_id TEXT,
        razorpay_payment_id TEXT,
        order_status TEXT DEFAULT 'Order Placed',
        cancellation_reason TEXT,
        return_reason TEXT,
        refund_status TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 8. Order Items Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        product_id INTEGER REFERENCES products(id),
        product_name TEXT NOT NULL,
        product_image TEXT,
        size TEXT,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL,
        total REAL NOT NULL
    )
    """)

    # 9. Order Tracking Timeline Table (7 Stages)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_tracking (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        stage TEXT NOT NULL,
        status_text TEXT NOT NULL,
        location TEXT DEFAULT 'Lumiere Fulfillment Atelier',
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 10. Reviews Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER REFERENCES products(id) ON DELETE CASCADE,
        user_id INTEGER REFERENCES users(id),
        user_name TEXT NOT NULL,
        rating INTEGER NOT NULL,
        comment TEXT NOT NULL,
        order_id INTEGER,
        is_verified INTEGER DEFAULT 1,
        is_demo INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 11. Contact Inquiries Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        subject TEXT,
        message TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 12. Newsletter Subscribers Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS newsletters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        subscribed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 13. Sessions Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()

    # Populate / Sync Complete Product Catalog
    seed_complete_catalog(conn)
    conn.close()

def seed_complete_catalog(conn):
    cursor = conn.cursor()

    # 1. Users Seeding
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        admin_pass = generate_password_hash("Admin@123")
        customer_pass = generate_password_hash("Customer@123")
        cursor.execute("""
        INSERT INTO users (name, email, password_hash, role, phone, skin_type, hair_goals)
        VALUES 
        ('Lumière Concierge Admin', 'admin@lumiere.com', ?, 'admin', '+91 9876543210', 'Combination', 'Damage Repair & Hydration'),
        ('Elena Rostova', 'customer@lumiere.com', ?, 'customer', '+91 9123456789', 'Sensitive & Reactive', 'Scalp Health & Growth')
        """, (admin_pass, customer_pass))

        cursor.execute("SELECT id FROM users WHERE email='customer@lumiere.com'")
        cid = cursor.fetchone()[0]
        cursor.execute("""
        INSERT INTO addresses (user_id, full_name, phone, street, city, state, zip_code, is_default)
        VALUES (?, 'Elena Rostova', '+91 9123456789', 'Apartment 4B, Royale Gardens, MG Road', 'Bengaluru', 'Karnataka', '560001', 1)
        """, (cid,))

    # 2. Comprehensive 20-Product Catalog across ALL categories
    # Skincare: Cleanser, Face Wash, Toner, Serum, Moisturizer, Sunscreen, Face Mask, Exfoliator, Eye Cream, Lip Care
    # Haircare: Shampoo, Conditioner, Hair Oil, Hair Mask, Hair Serum, Hair Treatment, Styling
    products_data = [
        # 1. Skincare - Toner
        ("CalmRoot Centella Toner", "LUMIÈRE", "skincare", "toner", "Soothing Balancing Facial Mist",
         32.00, 38.00, 15,
         "Instant redness relief and pH balance mist formulated with 85% Centella Asiatica.",
         "CalmRoot Centella Toner delivers immediate tranquility to stressed or irritated complexions. Engineered with pure Madagascar Centella Asiatica and multi-molecular hyaluronic acid, this botanical elixir restores the acid mantle while drenching dehydrated cells in bio-available moisture.",
         "Calms flushing & irritation • Rebalances cutaneous pH • Deeply hydrates cellular matrix",
         "Centella Asiatica Extract (85%), Purified Aqua, Glycerin, Panthenol (Pro-Vitamin B5), Sodium Hyaluronate, Allantoin, Camellia Sinensis Leaf Extract.",
         "Mist liberally onto clean skin morning and evening. Alternatively, saturate a cotton pad and sweep upward over face and neck. Follow with active serums.",
         "All skin types, especially sensitive, rosacea-prone and compromised skin barriers.",
         "150 mL", 45, 4.9, 142, "images/calmroot-centella-toner.jpeg", 1, 1),

        # 2. Skincare - Serum
        ("ClearPath Niacinamide Booster", "LUMIÈRE", "skincare", "serum", "10% Niacinamide & Zinc Clarifying Serum",
         45.00, 52.00, 13,
         "Potent clinical serum minimizing enlarged pores, congestion, and post-acne pigmentation.",
         "A high-potency dermatological concentrate uniting 10% ultra-pure Vitamin B3 with 1% Zinc PCA. ClearPath targets irregular sebum production, calms breakout inflammation, and accelerates the fading of post-blemish marks without overdrying.",
         "Refines dilated pores • Regulates excess sebum • Fades post-inflammatory hyperpigmentation",
         "Niacinamide (Vitamin B3 10%), Zinc PCA (1%), Hyaluronic Acid, Boerhavia Diffusa Root Extract, Phenoxyethanol, Ethylhexylglycerin.",
         "Dispense 3-4 drops onto cleansed skin prior to heavier emulsions. For optimal tolerance, introduce every other day for the first week.",
         "Oily, congested, blemish-prone, and combination skin.",
         "30 mL", 38, 4.8, 98, "images/clearpath-niacinamide-booster.png", 1, 1),

        # 3. Skincare - Cleanser
        ("DewBalance Hydrating Cleanser", "LUMIÈRE", "skincare", "cleanser", "Gentle Barrier-Supporting Cream Wash",
         26.00, 30.00, 13,
         "pH 5.5 milky cleanser that dissolves waterproof makeup and pollutants without lipid disruption.",
         "Formulated at the skin's biological pH, DewBalance is a sensorial gel-to-milk emulsion infused with colloidal oat lipids, squalane, and triple ceramides. It purifies deeply while sealing hydration into fragile epithelial tissues.",
         "Melt-away makeup dissolution • Preserves epidermal lipid barrier • Zero tightness or residue",
         "Aqua, Glycerin, Sodium Cocoyl Isethionate, Squalane, Ceramide NP, Ceramide AP, Oat Kernel Extract, Cetearyl Glucoside.",
         "Massage 1-2 pumps onto dry or damp skin in circular motions. Add warm water to emulsify into a milky veil, then rinse cleanly.",
         "Dry, dehydrated, sensitized, and normal skin types.",
         "200 mL", 55, 4.9, 189, "images/dewbalance-hydrating-cleanser.jpeg", 1, 1),

        # 4. Skincare - Serum (Vitamin C)
        ("GlowVeil Vitamin C Essence", "LUMIÈRE", "skincare", "serum", "15% Stabilized L-Ascorbic Glow Fluid",
         55.00, 65.00, 15,
         "Clinical brightening antioxidant treatment defending against photo-damage and dull tone.",
         "The pinnacle of dermatological radiance. GlowVeil unites pure 15% L-Ascorbic Acid with 1% Alpha-Tocopherol and 0.5% Ferulic Acid in an amber UV-filtering dispenser. Clinically proven to neutralize free radicals and brighten uneven melanin accumulation.",
         "Evens out skin tone • Stimulates healthy collagen synthesis • Environmental photoprotection",
         "Aqua, L-Ascorbic Acid (15%), Ethoxydiglycol, Tocopherol (Vitamin E), Ferulic Acid, Kakadu Plum Extract, Sodium Hyaluronate.",
         "In the morning, apply 4-5 drops to clean, dry face, neck, and chest. Allow 2 minutes to absorb before following with moisturizer and SPF.",
         "Dull, hyperpigmented, sun-damaged, or aging skin.",
         "30 mL", 22, 5.0, 215, "images/glowveil-vitamin-c-essence.jpeg", 1, 1),

        # 5. Skincare - Moisturizer
        ("NightBloom Retinol Emulsion", "LUMIÈRE", "skincare", "moisturizer", "Encapsulated 0.5% Retinol Night Cream",
         68.00, 80.00, 15,
         "Time-released liposomal retinoid that smooths fine wrinkles and refines texture overnight.",
         "Experience the transformational rejuvenating power of Vitamin A with zero downtime or irritation. NightBloom wraps 0.5% bio-retinoid inside biocompatible lipid spheres, delivering sustained nocturnal renewal alongside bio-fermented peptides.",
         "Diminishes fine expression lines • Accelerates cellular turnover • Plumps nocturnal moisture",
         "Aqua, Caprylic/Capric Triglyceride, Encapsulated Retinol (0.5%), Palmitoyl Tripeptide-1, Squalane, Camellia Japonica Seed Oil, Niacinamide.",
         "Press 1-2 pumps into face and neck in the evening. Begin twice weekly, gradually increasing frequency as tolerated. Mandatory SPF use daily.",
         "Mature, photo-damaged, textured, or wrinkle-prone skin.",
         "50 mL", 18, 4.9, 310, "images/nightbloom-retinol-emulsion.jpeg", 1, 1),

        # 6. Skincare - Face Mask
        ("RenewLeaf Enzyme Mask", "LUMIÈRE", "skincare", "face-mask", "Bio-Enzymatic Resurfacing Masque",
         40.00, 48.00, 16,
         "10-minute flash facial harnessing fermented papaya and pomegranate proteolytic enzymes.",
         "RenewLeaf gently digests dead keratinocytes and unclogs micro-comedones without abrasive physical granules. Infused with Kaolin clay and cold-pressed Matcha, it reveals a petal-soft, illuminated complexion in a single session.",
         "Non-abrasive enzymatic smoothing • Unclogs trapped pores • Instantly illuminates radiance",
         "Kaolin Clay, Papaya Fruit Extract, Pomegranate Enzyme, Camellia Sinensis (Matcha) Leaf Powder, Lactic Acid, Aloe Barbadensis Leaf Juice.",
         "Smooth an opaque layer over clean, damp skin avoiding immediate eye contour. Relax for 10-12 minutes, then remove with a warm, damp cloth.",
         "All skin types, especially rough, dull, or congested skin.",
         "100 mL", 25, 4.7, 85, "images/renewleaf-enzyme-mask.jpeg", 1, 0),

        # 7. Skincare - Sunscreen
        ("SunNest Mineral SPF 40", "LUMIÈRE", "skincare", "sunscreen", "Broad-Spectrum Invisible Zinc Veil",
         36.00, 42.00, 14,
         "Ultra-light 100% non-nano mineral shield with zero white cast and satin-matte finish.",
         "The ultimate mineral shield for daily photo-defense. SunNest utilizes micronized non-nano Zinc Oxide paired with ectoin and sea buckthorn to safeguard against UVA, UVB, blue light, and infrared radiation while soothing inflammation.",
         "PA++++ Broad Spectrum SPF 40 • Zero chalky residue • Reef-safe & non-comedogenic",
         "Zinc Oxide (18.5%), Purified Aqua, Isododecane, Squalane, Ectoin, Hippophae Rhamnoides (Sea Buckthorn) Fruit Oil, Silica, Iron Oxides.",
         "Apply generously 15 minutes before UV exposure. Reapply every 2 hours, or after swimming, towel drying, and prolonged exertion.",
         "All skin types, including rosacea-prone, post-procedure, and hypersensitive skin.",
         "75 mL", 70, 4.9, 240, "images/sunnest-mineral-spf40.jpeg", 1, 1),

        # 8. Skincare - Serum (Peptides)
        ("Averelle Peptide Repair Serum", "AVERELLE ATELIER", "skincare", "serum", "Multi-Peptide Cellular Renewal Serum",
         58.00, 68.00, 14,
         "High-performance matrix of Matrixyl 3000, Copper Tripeptides, and plant-derived EGF.",
         "Compounded in the prestigious Averelle Atelier, this micro-emulsion delivers bioactive signaling peptides directly into intercellular pathways to stimulate elasticity, redensify thinning skin, and cushion moisture reserves.",
         "Restores tensile skin firmness • Rebuilds structural collagen • Deep plumping hydration",
         "Aqua, Glycerin, Copper Tripeptide-1, Palmitoyl Tetrapeptide-7, Acetyl Hexapeptide-8, Sodium Hyaluronate, Centella Asiatica Extract.",
         "Dispense 3-4 drops onto face and neck morning and evening. Pat gently until completely absorbed before applying moisturizers.",
         "Fine lines, loss of firmness, and dehydrated mature complexions.",
         "30 mL", 35, 4.9, 118, "images/averelle-peptide-repair-serum.png", 1, 1),

        # 9. Skincare - Moisturizer (L2Q Cream)
        ("Prengee Dermatologist L2Q Hydrating Cream", "PRENGEE DERMA", "skincare", "moisturizer", "Deep Lipid Hydration Epithelial Creme",
         48.00, 56.00, 14,
         "Patented L2Q biomimetic lipid complex replicating the youthful surface oils of 22-year-old skin.",
         "Developed by dermatological researchers, Prengee L2Q Creme rebalances the exact lipid ratio of ceramides, cholesterol, and free fatty acids required to lock down moisture and shield against environmental micro-stressors.",
         "Replenishes youthful lipid barrier • Deep 48-hour hydration • Calms extreme parched dryness",
         "Aqua, Jojoba Oil/Macadamia Seed Oil Esters, Squalene, Phytosteryl Macadamiate, Phytosterols, Ceramide EOP, Ceramide EOS, Butyrospermum Parkii.",
         "Warm a pearl-sized amount between fingertips and press into face and décolletage after serums. Ideal as both day protective layer and night recovery balm.",
         "Chronically dry, dehydrated, flaking, or compromised skin.",
         "150 mL", 40, 4.8, 164, "images/prengee-dermatologist-cream.png", 1, 1),

        # 10. Skincare - Face Wash (Resurfacing)
        ("PureRadiance AHA/BHA Resurfacing Wash", "LUMIÈRE", "skincare", "face-wash", "Clarifying Glycolic & Salicylic Cleanser",
         30.00, 35.00, 14,
         "Targeted pore-refining foaming gel with 2% Salicylic Acid and 5% Glycolic Acid.",
         "PureRadiance gently exfoliates surface dead skin cells while dissolving stubborn sebum inside pores. Infused with soothing Green Tea and Chamomile to guarantee clarity without irritation.",
         "Dissolves stubborn blackheads • Smoothes rough micro-bumps • Refreshes tired complexions",
         "Aqua, Cocamidopropyl Betaine, Glycolic Acid (5%), Salicylic Acid (2%), Camellia Sinensis Extract, Chamomilla Recutita Extract, Glycerin.",
         "Use 2-3 times weekly. Lather a small amount with warm water, massage gently over face for 60 seconds, and rinse completely.",
         "Congested, acne-prone, oily, and uneven skin textures.",
         "150 mL", 50, 4.7, 72, "images/dewbalance-hydrating-cleanser.jpeg", 0, 0),

        # 11. Skincare - Eye Cream
        ("Celeste Peptide Eye Contour Infusion", "LUMIÈRE", "skincare", "eye-cream", "Caffeine & Tetrapeptide Brightening Eye Balm",
         46.00, 54.00, 15,
         "Silky contour fluid targeting under-eye darkness, fluid puffiness, and crow's feet.",
         "A targeted ocular treatment featuring pure caffeine extract, Haloxyl peptide complex, and light-reflecting tourmaline micro-minerals that instantly refreshes fatigue while firming delicate eye contours.",
         "De-puffs under-eye congestion • Visibly brightens dark hollows • Firms fragile eyelid skin",
         "Aqua, Caffeine, Palmitoyl Tripeptide-38, Chrysin, N-Hydroxysuccinimide, Escin, Squalane, Sodium Hyaluronate.",
         "Gently tap a half-pump along the orbital bone using the ring finger morning and night. Do not drag or pull the delicate skin.",
         "All skin types showing under-eye fatigue, dark circles, or early fine lines.",
         "15 mL", 42, 4.8, 114, "images/averelle-peptide-repair-serum.png", 0, 0),

        # 12. Skincare - Lip Care
        ("RoseVelvet Ceramide Lip Butter", "LUMIÈRE", "skincare", "lip-care", "Damask Rose & Phytoceramide Lip Recovery Balm",
         18.00, 22.00, 18,
         "Rich overnight melting balm repairing cracked, dry, and depleted lip tissue.",
         "Infused with cold-pressed Damask Rose wax, Murumuru butter, and biological ceramides, RoseVelvet creates an occlusive cushion that heals fissures and restores natural pink fullness.",
         "Immediate chapped relief • Long-lasting protective cushion • Plumps and smooths contours",
         "Bis-Diglyceryl Polyacyladipate-2, Astrocaryum Murumuru Seed Butter, Rosa Damascena Flower Wax, Ceramide NP, Vitamin E, Squalane.",
         "Smooth generously over lips before sleep as an intensive restorative mask, or apply lightly throughout the day as a barrier gloss.",
         "Dry, chapped, cracked, or weather-exposed lips.",
         "15 g", 65, 4.9, 158, "images/nightbloom-retinol-emulsion.jpeg", 0, 0),

        # 13. Skincare - Exfoliator
        ("PureGlow Lactic Acid Exfoliating Elixir", "LUMIÈRE", "skincare", "exfoliator", "10% Lactic Acid & Licorice Night Peel",
         42.00, 50.00, 16,
         "Gentle Alpha Hydroxy Acid peel targeting uneven pigmentation and dry surface dullness.",
         "Harnessing the larger molecular size of pure Lactic Acid, this formulation provides effective epidermal shedding without inflammatory heat. Licorice root extract reinforces brightening and calm.",
         "Gentle non-stripping exfoliation • Clarifies tone and dark spots • Unveils glass-like radiance",
         "Aqua, Lactic Acid (10%), Glycyrrhiza Glabra (Licorice) Root Extract, Aloe Vera Gel, Sodium Hydroxide, Hyaluronic Acid.",
         "Smooth 3-4 drops across clean skin in the evening 2-3 nights per week. Follow with hydrating cream. Avoid direct sun exposure without SPF.",
         "Sensitive, dry, or pigment-prone skin.",
         "30 mL", 34, 4.8, 88, "images/calmroot-centella-toner.jpeg", 0, 0),

        # 14. Haircare - Conditioner
        ("Orivelle HydraSilk Leave-in Conditioner", "ORIVELLE BOTANIQUE", "haircare", "conditioner", "Weightless Silk Protein Detangling Milk",
         28.00, 34.00, 17,
         "Micro-misting botanical conditioner that detangles, seals cuticles, and provides brilliant gloss.",
         "Blended with hydrolyzed silk proteins, virgin Argan oil, and organic Shea butter, HydraSilk transforms brittle, knot-prone hair into liquid satin without weighing down fine roots.",
         "Instant detangling slip • Seals raised hair cuticles • Shields against humidity and frizz",
         "Aqua, Cetearyl Alcohol, Hydrolyzed Silk, Argania Spinosa Kernel Oil, Butyrospermum Parkii (Shea Butter), Behentrimonium Methosulfate.",
         "Mist through clean, towel-dried hair from mid-lengths to ends before combing. Do not rinse. Style as desired.",
         "All hair textures, especially dry, knot-prone, or bleached hair.",
         "250 mL", 60, 4.7, 76, "images/orivelle-hydrasilk-conditioner.png", 1, 0),

        # 15. Haircare - Hair Mask (Moisture)
        ("Lunéa Paris Intense Moisture Masque", "LUNÉA PARIS", "haircare", "hair-mask", "Deep Hydration Butter Masque",
         42.00, 50.00, 16,
         "Decadent salon restorative treatment infusing deep lipid moisture into porous hair shafts.",
         "Crafted in Paris with bio-fermented marula oil, macadamia butter, and vegetable squalane, Lunéa Intense Masque penetrates the cortex to quench chronic parched hair fibers and restore elasticity.",
         "Restores bounce and flexibility • Eliminates static flyaways • Deep cortical lipid replenishment",
         "Aqua, Cetyl Alcohol, Sclerocarya Birrea (Marula) Seed Oil, Macadamia Integrifolia Butter, Squalane, Panthenol, Keratin Amino Acids.",
         "Apply generously to freshly cleansed, damp hair from roots to ends. Comb through with a wide-tooth comb. Leave for 10-15 minutes before rinsing with cool water.",
         "Thick, coarse, curly, or chronically dehydrated hair types.",
         "200 mL", 40, 4.8, 110, "images/lunea-intense-moisture-masque.png", 1, 1),

        # 16. Haircare - Hair Mask (Repair)
        ("Vellmora Intensive Repair Masque", "VELLMORA", "haircare", "hair-mask", "Disulfide Bond-Building Reconstructive Treatment",
         48.00, 58.00, 17,
         "Revolutionary bond-building treatment reconnecting broken keratin links from bleach and heat.",
         "Engineered with a patented Bis-Aminopropyl diglycol complex, Vellmora rebuilds the internal architecture of chemically compromised hair, reducing breakage by up to 92% after one application.",
         "Rebuilds broken structural bonds • Halts chemical breakage • Restores virgin tensile strength",
         "Aqua, Bis-Aminopropyl Diglycol Dimaleate, Cetearyl Alcohol, Hydrolyzed Quinoa Protein, Prunus Amygdalus Dulcis (Sweet Almond) Oil, Aloe Barbadensis Leaf Juice.",
         "Use weekly. Saturate damp, unwashed hair from roots to ends. Leave for 15-20 minutes minimum. Rinse thoroughly, follow with shampoo and conditioner.",
         "Color-treated, highlighted, bleached, or heat-damaged hair.",
         "200 mL", 35, 4.9, 134, "images/vellmora-intensive-repair-masque.png", 1, 1),

        # 17. Haircare - Hair Oil
        ("Virelle Botanique Scalp Renewal Elixir", "VIRELLE BOTANIQUE", "haircare", "hair-oil", "Ayurvedic Rosemary & Bhringraj Pre-Wash Oil",
         45.00, 52.00, 13,
         "Nutrient-dense pre-shampoo oil stimulating micro-circulation and strengthening follicle roots.",
         "Infused with cold-pressed Rosemary verbenone, Jamaican Black Castor oil, Amla, and wild Bhringraj, this heritage formulation invigorates dormant scalp follicles and encourages denser, resilient strands.",
         "Stimulates dermal papilla follicles • Nourishes dry flaky roots • Encourages thicker strand density",
         "Rosmarinus Officinalis (Rosemary) Leaf Oil, Ricinus Communis (Castor) Seed Oil, Eclipta Prostrata (Bhringraj) Extract, Emblica Officinalis (Amla) Fruit Extract, Golden Jojoba Oil.",
         "Part hair into sections and apply 2-3 dropperfuls directly to scalp. Massage vigorously for 5 minutes. Leave on for 30-60 minutes before cleansing.",
         "Thinning hair, receding hairlines, sluggish growth, or dry scalp.",
         "50 mL", 28, 4.9, 175, "images/virelle-scalp-renewal-elixir.png", 1, 1),

        # 18. Haircare - Hair Serum
        ("Nouréa Professional Scalp Balance Serum", "NOURÉA PROFESSIONAL", "haircare", "hair-serum", "Clarifying Salicylic & Zinc Scalp Infusion",
         38.00, 44.00, 14,
         "Weightless leave-in cooling serum purifying buildup, dandruff flakes, and excess sebum.",
         "Formulated by trichologists, Nouréa Scalp Balance combines micro-exfoliating Salicylic Acid with antibacterial Zinc PCA and invigorating Peppermint extract to maintain a balanced scalp microbiome.",
         "Clarifies product buildup and flakes • Calms persistent scalp itch • Featherweight non-greasy finish",
         "Aqua, Alcohol Denat., Salicylic Acid, Zinc PCA, Mentha Piperita (Peppermint) Leaf Extract, Melaleuca Alternifolia (Tea Tree) Leaf Oil, Niacinamide.",
         "Part dry or towel-dried hair and apply directly onto scalp using the precision nozzle. Massage gently with fingertips. Do not rinse out.",
         "Oily scalp, flake-prone, itchy, or congested scalp environments.",
         "60 mL", 50, 4.7, 58, "images/nourea-scalp-balance-serum.png", 1, 0),

        # 19. Haircare - Styling / Treatment
        ("Éclat Derma Heat Defense Shine Mist", "ÉCLAT DERMA", "haircare", "styling", "Thermal 450°F Protection & Glass Shine Mist",
         24.00, 30.00, 20,
         "Micro-fine finishing mist shielding strands from blow dryers and curling irons up to 450°F.",
         "Éclat Derma creates an invisible thermal envelope around every hair strand. Infused with pearl powder and botanical squalane, it locks down cuticles for an extraordinary mirror-like, glass-hair finish.",
         "Thermal defense up to 450°F/230°C • High-gloss glass shine • Anti-static humidity protection",
         "Cyclopentasiloxane, Dimethiconol, Isododecane, Pearl Powder Extract, Squalane, Fragrance (Parfum), Argania Spinosa Kernel Oil.",
         "Shake bottle well. Hold 8-10 inches away and spritz evenly onto damp hair before blow drying, or mist lightly over dry hair before flat ironing.",
         "All hair types styled with hot blow dryers, flat irons, or curling wands.",
         "100 mL", 65, 4.6, 88, "images/eclat-heat-defense-shine-mist.png", 1, 0),

        # 20. Haircare - Shampoo
        ("Botanique Clarifying Peptide Shampoo", "ORIVELLE BOTANIQUE", "haircare", "shampoo", "Sulfate-Free Balancing Scalp Cleanser",
         29.00, 35.00, 17,
         "Low-foam botanical wash that removes chlorine, hard water minerals, and styling buildup.",
         "Unlike harsh sulfate shampoos that strip color and lipids, Botanique Clarifying utilizes coconut-derived gentle surfactants and amino acid chelators to deeply cleanse hair while maintaining elasticity and moisture balance.",
         "Removes heavy mineral buildup • Color-safe and keratin-safe • Lathers luxuriously",
         "Aqua, Sodium Lauroyl Methyl Isethionate, Cocamidopropyl Hydroxysultaine, Hydrolyzed Wheat Protein, Rosmarinus Officinalis Extract, Panthenol, Citric Acid.",
         "Lather a small amount into wet scalp and massage thoroughly for 2 minutes. Rinse completely. Follow with Orivelle HydraSilk Conditioner.",
         "All hair types, ideal for weekly clarifying and swimmer's hair.",
         "250 mL", 48, 4.8, 95, "images/orivelle-hydrasilk-conditioner.png", 0, 0)
    ]

    # Disable foreign keys temporarily to re-populate products and clean reviews
    cursor.execute("PRAGMA foreign_keys = OFF")
    cursor.execute("DELETE FROM reviews WHERE is_demo = 1")
    cursor.execute("DELETE FROM products")
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.executemany("""
    INSERT INTO products (
        name, brand, category, subcategory, product_type,
        price, original_price, discount_percent,
        short_desc, description, benefits, ingredients,
        usage_instructions, suitability, size, stock,
        rating, review_count, image, is_featured, is_bestseller
    ) VALUES (
        ?, ?, ?, ?, ?,
        ?, ?, ?,
        ?, ?, ?, ?,
        ?, ?, ?, ?,
        ?, ?, ?, ?, ?
    )
    """, products_data)

    # 3. Coupons Seeding
    cursor.execute("SELECT COUNT(*) FROM coupons")
    if cursor.fetchone()[0] == 0:
        future_date = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d %H:%M:%S")
        coupons = [
            ("VIVA20", "fixed", 20.00, 50.00, 20.00, 500, 0, 1, future_date),
            ("WELCOME10", "percentage", 10.00, 0.00, 50.00, 1000, 0, 1, future_date),
            ("LUMIERE15", "percentage", 15.00, 60.00, 30.00, 200, 0, 1, future_date),
            ("LUXURY25", "fixed", 25.00, 100.00, 25.00, 150, 0, 1, future_date)
        ]
        cursor.executemany("""
        INSERT INTO coupons (code, discount_type, discount_value, min_order_value, max_discount, usage_limit, times_used, is_active, expires_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, coupons)

    # 4. Verified Sample Reviews
    cursor.execute("DELETE FROM reviews")
    sample_reviews = [
        (1, None, "Samantha R.", 5, "Absolutely transformed my routine. The texture is so luxurious and it sinks right in without feeling heavy. I've already repurchased!", 1, 1),
        (1, None, "Elena M.", 5, "Worth every penny. I have very sensitive skin and this didn't cause any breakouts. The scent is subtle and beautiful.", 1, 1),
        (2, None, "Dr. Aris Thorne", 5, "The 10% Niacinamide formulation is extraordinarily pure. Pores appeared visibly tightened within 10 days of continuous use.", 1, 1),
        (3, None, "Claire D.", 5, "Leaves my skin feeling so clean yet nourished. Never strips my skin barrier. A staple in my morning routine.", 1, 1),
        (4, None, "Marcus H.", 5, "Hands down the most stable Vitamin C essence I have used. Zero oxidation over 6 weeks and my complexion has a visible lit-from-within glow.", 1, 1),
        (5, None, "Genevieve L.", 5, "Zero peeling or redness! The liposomal encapsulation genuinely works. Waking up with velvety smooth skin.", 1, 1),
        (16, None, "Valerie M.", 5, "The Vellmora mask rescued my bleached hair from snapping off. My curls have their natural spring back.", 1, 1),
        (17, None, "Kavita S.", 5, "The rosemary and bhringraj blend smells divine and my baby hairs are flourishing. Truly exceptional formulation.", 1, 1)
    ]
    cursor.executemany("""
    INSERT INTO reviews (product_id, user_id, user_name, rating, comment, is_verified, is_demo)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, sample_reviews)

    # 5. Seed Initial Order with 7-Stage Tracking
    cursor.execute("SELECT COUNT(*) FROM orders")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id FROM users WHERE email='customer@lumiere.com'")
        u_row = cursor.fetchone()
        uid = u_row[0] if u_row else 2

        order_num = "LUM-742910"
        cursor.execute("""
        INSERT INTO orders (
            order_number, user_id, customer_name, customer_email, customer_phone,
            shipping_address, city, zip_code, shipping_method, shipping_cost,
            subtotal, discount_amount, coupon_code, total_amount, payment_method,
            payment_status, order_status
        ) VALUES (
            ?, ?, 'Elena Rostova', 'customer@lumiere.com', '+91 9123456789',
            'Apartment 4B, Royale Gardens, MG Road', 'Bengaluru', '560001', 'VIP Express', 15.00,
            120.00, 15.00, 'WELCOME10', 120.00, 'Credit Card',
            'Paid', 'Delivered'
        )
        """, (order_num, uid))
        order_id = cursor.lastrowid

        cursor.execute("""
        INSERT INTO order_items (order_id, product_id, product_name, product_image, size, price, quantity, total)
        VALUES 
        (?, 4, 'GlowVeil Vitamin C Essence', 'images/glowveil-vitamin-c-essence.jpeg', '30 mL', 55.00, 1, 55.00),
        (?, 15, 'Lunéa Paris Intense Moisture Masque', 'images/lunea-intense-moisture-masque.png', '200 mL', 42.00, 1, 42.00),
        (?, 3, 'DewBalance Hydrating Cleanser', 'images/dewbalance-hydrating-cleanser.jpeg', '200 mL', 26.00, 1, 26.00)
        """, (order_id, order_id, order_id))

        stages = [
            ("Order Placed", "Your order was successfully received and recorded in our atelier ledger.", "Lumiere Online Atelier"),
            ("Confirmed", "Payment verified and order confirmed by concierge desk.", "Lumiere Central Atelier"),
            ("Processing", "Formulations selected and batched under cleanroom standards.", "Lumiere Laboratory"),
            ("Packed", "Artisan hand-packaged in luxury protective casing with thermal buffer.", "Lumiere Fulfillment Atelier"),
            ("Shipped", "Dispatched with priority courier partner (Air Transit Hub).", "Aviation Logistics Hub"),
            ("Out for Delivery", "Assigned to dedicated courier for final-mile doorstep delivery.", "Bengaluru City Hub"),
            ("Delivered", "Delivered safely and signature verified.", "Customer Residence")
        ]
        for stg, txt, loc in stages:
            cursor.execute("""
            INSERT INTO order_tracking (order_id, stage, status_text, location)
            VALUES (?, ?, ?, ?)
            """, (order_id, stg, txt, loc))

    conn.commit()

if __name__ == "__main__":
    init_db()
    print("Database initialized with 20 complete master products across all categories.")
