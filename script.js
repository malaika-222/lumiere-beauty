// ================= STATE & CONFIGURATION =================
let currentCategory = "all";
let currentSubcategory = "";
let currentSearchTerm = "";
let currentSort = "featured";
let currentViewingProduct = null;
let currentSelectedSize = 50;
let currentSelectedPrice = 0;
let activePromoCode = "";
let activePromoDiscount = 0;
let selectedPaymentMethod = "Razorpay";
let activeReviewProductId = null;
let activeOrderForCancel = null;
let activeOrderForReturn = null;

// ================= AUTHENTICATION HELPERS =================
function getAuthToken() {
    return localStorage.getItem("lumiere_token");
}

function getLoggedInUser() {
    const raw = localStorage.getItem("lumiere_user");
    return raw ? JSON.parse(raw) : null;
}

function getAuthHeaders() {
    const token = getAuthToken();
    const headers = { "Content-Type": "application/json" };
    if (token) headers["Authorization"] = `Bearer ${token}`;
    return headers;
}

function showToast(message) {
    const toast = document.getElementById("lumiereToast");
    if (!toast) return;
    toast.innerText = message;
    toast.classList.add("show");
    setTimeout(() => toast.classList.remove("show"), 3500);
}

// ================= ROUTING (SPA) =================
function navigate(viewId) {
    const views = ["homeView", "wishlistView", "ordersView", "profileView", "aboutView", "contactView", "policiesView"];
    views.forEach(v => {
        const el = document.getElementById(v);
        if (el) el.style.display = "none";
    });

    window.scrollTo({ top: 0, behavior: 'smooth' });

    const user = getLoggedInUser();
    if ((viewId === "wishlist" || viewId === "orders" || viewId === "profile") && !user) {
        showToast("Please log in to access your private atelier.");
        openLogin();
        document.getElementById("homeView").style.display = "block";
        return;
    }

    const targetEl = document.getElementById(viewId + "View");
    if (targetEl) targetEl.style.display = "block";
    document.getElementById("userMenu").style.display = "none";

    if (viewId === "home") loadProducts();
    if (viewId === "wishlist") loadWishlist();
    if (viewId === "orders") loadOrders();
    if (viewId === "profile") loadProfile();
}

// NAVBAR SCROLL EFFECT
const navbar = document.getElementById("navbar");
window.addEventListener("scroll", () => {
    if (window.scrollY > 80) navbar.classList.add("scrolled");
    else navbar.classList.remove("scrolled");
});

// ================= AUTHENTICATION FLOW =================
function toggleUserMenu() {
    const user = getLoggedInUser();
    if (!user) {
        openLogin();
        return;
    }
    const menu = document.getElementById("userMenu");
    menu.style.display = menu.style.display === "block" ? "none" : "block";
}

function openLogin() {
    document.getElementById("loginModal").style.display = "flex";
    switchAuthTab('login');
}

function closeLogin() {
    document.getElementById("loginModal").style.display = "none";
}

function switchAuthTab(tab) {
    const tabLogin = document.getElementById("tabLogin");
    const tabRegister = document.getElementById("tabRegister");
    const loginForm = document.getElementById("loginForm");
    const registerForm = document.getElementById("registerForm");

    if (tab === 'login') {
        tabLogin.style.cssText = "cursor: pointer; padding-bottom: 5px; border-bottom: 2px solid black; color: black; font-size: 18px; white-space: nowrap;";
        tabRegister.style.cssText = "cursor: pointer; padding-bottom: 5px; color: #888; font-size: 18px; white-space: nowrap;";
        loginForm.style.display = "block";
        registerForm.style.display = "none";
    } else {
        tabRegister.style.cssText = "cursor: pointer; padding-bottom: 5px; border-bottom: 2px solid black; color: black; font-size: 18px; white-space: nowrap;";
        tabLogin.style.cssText = "cursor: pointer; padding-bottom: 5px; color: #888; font-size: 18px; white-space: nowrap;";
        registerForm.style.display = "block";
        loginForm.style.display = "none";
    }
}

async function loginUser() {
    const email = document.getElementById("loginEmail").value.trim();
    const password = document.getElementById("loginPassword").value;

    if (!email || !password) {
        return alert("Please enter both email and password.");
    }

    try {
        const res = await fetch("/api/auth/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });
        const data = await res.json();

        if (!res.ok) {
            return alert(data.error || "Login failed.");
        }

        localStorage.setItem("lumiere_token", data.token);
        localStorage.setItem("lumiere_user", JSON.stringify(data.user));

        closeLogin();
        updateNavAuthUI();
        showToast(data.message);
        loadCart();
        loadWishlist();
        loadProducts();
    } catch (err) {
        console.error(err);
        alert("An error occurred during authentication.");
    }
}

async function registerUser() {
    const name = document.getElementById("regName").value.trim();
    const email = document.getElementById("regEmail").value.trim();
    const password = document.getElementById("regPassword").value;
    const phone = document.getElementById("regPhone").value.trim();

    if (!name || !email || !password) {
        return alert("Please complete name, email, and password.");
    }

    try {
        const res = await fetch("/api/auth/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, email, password, phone })
        });
        const data = await res.json();

        if (!res.ok) {
            return alert(data.error || "Registration failed.");
        }

        localStorage.setItem("lumiere_token", data.token);
        localStorage.setItem("lumiere_user", JSON.stringify(data.user));

        closeLogin();
        updateNavAuthUI();

        // Show welcome overlay
        document.getElementById("welcomeName").innerText = data.user.name.split(" ")[0];
        const welcome = document.getElementById("welcomeModal");
        welcome.style.display = "flex";
        setTimeout(() => welcome.classList.add("active"), 50);
        loadCart();
    } catch (err) {
        console.error(err);
        alert("Registration failed. Please check your inputs.");
    }
}

async function closeWelcomeModal() {
    const skin = document.getElementById("welcomeSkinType").value;
    const hair = document.getElementById("welcomeHairGoals").value;

    if (skin || hair) {
        await fetch("/api/auth/profile", {
            method: "PUT",
            headers: getAuthHeaders(),
            body: JSON.stringify({ skin_type: skin, hair_goals: hair })
        });
        const user = getLoggedInUser();
        if (user) {
            user.skin_type = skin;
            user.hair_goals = hair;
            localStorage.setItem("lumiere_user", JSON.stringify(user));
        }
    }

    const welcome = document.getElementById("welcomeModal");
    welcome.classList.remove("active");
    setTimeout(() => {
        welcome.style.display = "none";
        navigate('home');
        document.getElementById("productsSection").scrollIntoView({ behavior: "smooth" });
    }, 800);
}

async function logoutUser() {
    await fetch("/api/auth/logout", {
        method: "POST",
        headers: getAuthHeaders()
    });
    localStorage.removeItem("lumiere_token");
    localStorage.removeItem("lumiere_user");
    updateNavAuthUI();
    document.getElementById("userMenu").style.display = "none";
    navigate('home');
    loadCart();
    showToast("You have been signed out from the atelier.");
}

function updateNavAuthUI() {
    const user = getLoggedInUser();
    const userBtn = document.getElementById("userBtn");
    const adminLink = document.getElementById("adminMenuLink");

    if (user) {
        userBtn.innerText = "Hi, " + user.name.split(" ")[0];
        if (user.role === "admin") {
            adminLink.style.display = "block";
        } else {
            adminLink.style.display = "none";
        }
    } else {
        userBtn.innerText = "Login";
        adminLink.style.display = "none";
    }
}

function openAdmin() {
    window.location.href = "/admin";
}

// ================= FORGOT / RESET PASSWORD =================
function openForgotPasswordModal() {
    closeLogin();
    const modal = document.getElementById("forgotPasswordModal");
    if (modal) {
        modal.style.display = "flex";
        document.getElementById("forgotStep1").style.display = "block";
        document.getElementById("forgotStep2").style.display = "none";
        document.getElementById("forgotEmail").value = "";
    }
}

function closeForgotPasswordModal() {
    const modal = document.getElementById("forgotPasswordModal");
    if (modal) modal.style.display = "none";
}

async function requestPasswordReset() {
    const email = document.getElementById("forgotEmail").value.trim();
    if (!email) return alert("Please enter your registered email address.");

    try {
        const res = await fetch("/api/auth/forgot-password", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email })
        });
        const data = await res.json();
        if (!res.ok) {
            return alert(data.error || "Password reset request failed.");
        }

        alert(`Reset token generated:\n${data.reset_token}\n\n(This code has been auto-filled into step 2 for your convenience.)`);
        document.getElementById("resetTokenInput").value = data.reset_token;
        document.getElementById("forgotStep1").style.display = "none";
        document.getElementById("forgotStep2").style.display = "block";
    } catch (err) {
        console.error(err);
        alert("Unable to initiate password reset.");
    }
}

async function submitPasswordReset() {
    const token = document.getElementById("resetTokenInput").value.trim();
    const newPassword = document.getElementById("resetNewPassInput").value;

    if (!token || !newPassword) {
        return alert("Please enter both verification token and new password.");
    }
    if (newPassword.length < 6) {
        return alert("New password must be at least 6 characters.");
    }

    try {
        const res = await fetch("/api/auth/reset-password", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ reset_token: token, new_password: newPassword })
        });
        const data = await res.json();
        if (!res.ok) {
            return alert(data.error || "Password reset failed.");
        }

        closeForgotPasswordModal();
        showToast("Password updated securely! Please sign in.");
        openLogin();
    } catch (err) {
        console.error(err);
        alert("An error occurred while resetting password.");
    }
}

// ================= PRODUCTS & FILTERING =================
let cachedWishlistIds = [];

async function loadProducts() {
    let url = `/api/products?category=${encodeURIComponent(currentCategory)}&sort=${encodeURIComponent(currentSort)}`;
    if (currentSubcategory) url += `&subcategory=${encodeURIComponent(currentSubcategory)}`;
    if (currentSearchTerm) url += `&search=${encodeURIComponent(currentSearchTerm)}`;

    try {
        const res = await fetch(url);
        const data = await res.json();
        const products = data.products || [];

        renderProducts(products, "productGrid");

        // Render Home Bestsellers
        const bestsellers = products.filter(p => p.is_bestseller || p.rating >= 4.9).slice(0, 4);
        renderProducts(bestsellers, "homeBestsellersGrid");

    } catch (err) {
        console.error("Error loading products:", err);
    }
}

function renderProducts(data, gridId) {
    const grid = document.getElementById(gridId);
    if (!grid) return;
    grid.innerHTML = "";

    const emptyMsg = document.getElementById("emptyMessage");
    if (gridId === "productGrid") {
        if (data.length === 0) emptyMsg.style.display = "block";
        else emptyMsg.style.display = "none";
    }

    data.forEach(product => {
        const isWished = cachedWishlistIds.includes(product.id) ? "active" : "";
        const card = document.createElement("div");
        card.className = "product-card";

        const stockBadge = product.stock <= 5 
            ? (product.stock === 0 ? `<span class="stock-badge out">Sold Out</span>` : `<span class="stock-badge low">Only ${product.stock} Left</span>`)
            : "";

        const imgErrorFallback = `onerror="this.onerror=null; this.src='images/lumiere-placeholder.svg'"`;
        card.innerHTML = `
            ${stockBadge}
            <div class="wishlist ${isWished}" onclick="toggleWishlist(event, ${product.id})">❤</div>
            <img src="${product.image}" alt="${product.name}" onclick="openProductModal(${product.id})" ${imgErrorFallback}>
            <div class="product-info" onclick="openProductModal(${product.id})">
                <h3>${product.name}</h3>
                <p style="font-size: 11px; color: #732a48; margin-bottom: 5px;">★ ${product.rating.toFixed(1)} (${product.review_count})</p>
                <p class="price">$${product.price.toFixed(2)}</p>
            </div>
            <div style="padding: 0 20px 20px 20px;">
                <button class="add-btn" onclick="addToCartDirect(${product.id}, event)">Add to Bag</button>
            </div>
        `;
        grid.appendChild(card);
    });
}

function setCategoryTab(cat) {
    currentCategory = cat;
    currentSubcategory = "";
    
    // Toggle tab active states
    const tabs = {
        'all': document.getElementById('tabCatAll'),
        'skincare': document.getElementById('tabCatSkincare'),
        'haircare': document.getElementById('tabCatHaircare')
    };
    Object.keys(tabs).forEach(k => {
        if (tabs[k]) {
            if (k === cat) tabs[k].classList.add('active');
            else tabs[k].classList.remove('active');
        }
    });

    // Reset subcategory chips
    document.querySelectorAll(".sub-chip").forEach(c => c.classList.remove("active"));
    const firstChip = document.querySelector(".sub-chip");
    if (firstChip) firstChip.classList.add("active");

    loadProducts();
}

function filterCategory(cat) {
    setCategoryTab(cat);
    navigate('home');
    setTimeout(() => {
        const sec = document.getElementById("productsSection");
        if (sec) sec.scrollIntoView({ behavior: "smooth" });
    }, 100);
}

function filterSubcategory(sub) {
    currentSubcategory = sub;
    document.querySelectorAll(".sub-chip").forEach(c => c.classList.remove("active"));
    if (typeof event !== "undefined" && event && event.currentTarget) {
        event.currentTarget.classList.add("active");
    }
    loadProducts();
}

function applyFilters() {
    currentSort = document.getElementById("sortSelect").value;
    loadProducts();
}

function clearAllFilters() {
    setCategoryTab("all");
    currentSubcategory = "";
    currentSearchTerm = "";
    currentSort = "featured";
    document.getElementById("searchInput").value = "";
    document.getElementById("sortSelect").value = "featured";
    loadProducts();
}

let searchDebounceTimeout = null;
function handleSearch(term) {
    clearTimeout(searchDebounceTimeout);
    searchDebounceTimeout = setTimeout(() => {
        currentSearchTerm = term.trim();
        navigate('home');
        loadProducts();
    }, 300);
}

// ================= RECENTLY VIEWED PRODUCTS =================
function trackRecentlyViewed(id) {
    try {
        let viewed = JSON.parse(localStorage.getItem("lumiere_recent_viewed") || "[]");
        viewed = viewed.filter(vId => vId !== id);
        viewed.unshift(id);
        if (viewed.length > 4) viewed = viewed.slice(0, 4);
        localStorage.setItem("lumiere_recent_viewed", JSON.stringify(viewed));
        loadRecentlyViewed();
    } catch (e) {
        console.error("Error saving recent view:", e);
    }
}

async function loadRecentlyViewed() {
    try {
        const raw = localStorage.getItem("lumiere_recent_viewed");
        if (!raw) return;
        const ids = JSON.parse(raw);
        if (!Array.isArray(ids) || ids.length === 0) return;

        const res = await fetch("/api/products/batch", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ids: ids })
        });
        const data = await res.json();
        const products = data.products || [];
        const section = document.getElementById("recentViewedSection");
        if (!section) return;

        if (products.length > 0) {
            section.style.display = "block";
            renderProducts(products, "recentViewedGrid");
        } else {
            section.style.display = "none";
        }
    } catch (e) {
        console.error("Error loading recently viewed:", e);
    }
}

// ================= PRODUCT DETAIL MODAL =================
let detailCurrentQty = 1;

function adjustDetailQty(change) {
    const maxStock = currentViewingProduct ? (currentViewingProduct.stock || 10) : 10;
    detailCurrentQty = Math.max(1, Math.min(maxStock, detailCurrentQty + change));
    const qtyCount = document.getElementById("detailQtyCount");
    if (qtyCount) qtyCount.innerText = detailCurrentQty;
}

async function openProductModal(productId) {
    try {
        const res = await fetch(`/api/products/${productId}`);
        const data = await res.json();
        currentViewingProduct = data.product;
        if (!currentViewingProduct) return;

        currentSelectedSize = 50;
        currentSelectedPrice = currentViewingProduct.price;
        detailCurrentQty = 1;
        const qtyCount = document.getElementById("detailQtyCount");
        if (qtyCount) qtyCount.innerText = "1";

        // Basic info
        document.getElementById("detailTitle").innerText = currentViewingProduct.name;
        document.getElementById("detailDesc").innerText = currentViewingProduct.description || "A luxury dermatological formulation.";
        document.getElementById("detailPrice").innerText = `$${currentSelectedPrice.toFixed(2)}`;
        document.getElementById("detailImage").src = currentViewingProduct.image;
        document.getElementById("detailIngredients").innerText = currentViewingProduct.ingredients || "Purified Aqua, Botanical Extracts, Dermatological Actives.";
        document.getElementById("detailUsage").innerText = currentViewingProduct.usage_instructions || "Apply to clean skin morning and evening.";
        document.getElementById("detailRatingLine").innerText = `★★★★★ ${currentViewingProduct.rating.toFixed(1)} (${currentViewingProduct.review_count} REVIEWS)`;

        // Rich metadata
        const brandEl = document.getElementById("detailBrand");
        if (brandEl) brandEl.innerText = currentViewingProduct.brand || "LUMIÈRE";

        const typeEl = document.getElementById("detailProductType");
        if (typeEl) typeEl.innerText = currentViewingProduct.product_type || "Dermatological Formulation";

        const suitEl = document.getElementById("detailSuitability");
        if (suitEl) suitEl.innerText = currentViewingProduct.suitability || "All Skin Types";

        const benEl = document.getElementById("detailBenefits");
        if (benEl) benEl.innerText = currentViewingProduct.benefits || "Restores skin barrier • Calms irritation";

        const origEl = document.getElementById("detailOriginalPrice");
        const discEl = document.getElementById("detailDiscountBadge");
        if (currentViewingProduct.original_price && currentViewingProduct.original_price > currentViewingProduct.price) {
            if (origEl) {
                origEl.innerText = `$${currentViewingProduct.original_price.toFixed(2)}`;
                origEl.style.display = "inline";
            }
            if (discEl) {
                discEl.innerText = `-${currentViewingProduct.discount_percent || 15}%`;
                discEl.style.display = "inline-block";
            }
        } else {
            if (origEl) origEl.style.display = "none";
            if (discEl) discEl.style.display = "none";
        }

        // Stock status
        const stockEl = document.getElementById("detailStockStatus");
        if (currentViewingProduct.stock === 0) {
            stockEl.innerText = "✕ Currently Sold Out";
            stockEl.style.color = "#e74c3c";
        } else if (currentViewingProduct.stock < 10) {
            stockEl.innerText = `● Only ${currentViewingProduct.stock} units remain in atelier`;
            stockEl.style.color = "#e67e22";
        } else {
            stockEl.innerText = "● In Stock & Ready to Dispatch";
            stockEl.style.color = "#27ae60";
        }

        // Reset size buttons
        document.getElementById("sizeBtn50").classList.add("active");
        document.getElementById("sizeBtn10").classList.remove("active");
        document.getElementById("detailSize").innerText = "50 mL";

        // Render reviews
        const reviewsContainer = document.getElementById("productReviewsContainer");
        reviewsContainer.innerHTML = "";
        const reviews = currentViewingProduct.reviews || [];
        if (reviews.length === 0) {
            reviewsContainer.innerHTML = `<p style="font-size: 13px; color: #888;">No reviews yet. Be the first to share your experience with this formulation.</p>`;
        } else {
            reviews.forEach(r => {
                reviewsContainer.innerHTML += `
                    <div class="review-card">
                        <div class="review-header">
                            <strong>${r.user_name}</strong>
                            <span style="color: #732a48; letter-spacing: 2px;">${'★'.repeat(r.rating)}</span>
                        </div>
                        <p style="font-size: 12px; color: #999; margin-bottom: 10px;">${r.is_verified ? 'Verified Buyer | ' : ''}${new Date(r.created_at).toLocaleDateString()}</p>
                        <p style="font-size: 14px; line-height: 1.6; color: #444;">"${r.comment}"</p>
                    </div>`;
            });
        }

        // Render related products
        renderProducts(currentViewingProduct.related_products || [], "relatedProductsGrid");

        // Track recently viewed
        trackRecentlyViewed(currentViewingProduct.id);

        document.getElementById("productDetailModal").style.display = "block";
        document.body.style.overflow = "hidden";
    } catch (err) {
        console.error(err);
    }
}

function closeProductModal() {
    document.getElementById("productDetailModal").style.display = "none";
    document.body.style.overflow = "auto";
}

function selectSize(btnElement, size) {
    document.querySelectorAll(".size-btn").forEach(b => b.classList.remove("active"));
    btnElement.classList.add("active");
    currentSelectedSize = size;
    document.getElementById("detailSize").innerText = size + " mL";

    let base = currentViewingProduct.price;
    if (size === 10) currentSelectedPrice = base * 0.4;
    else currentSelectedPrice = base;

    document.getElementById("detailPrice").innerText = `$${currentSelectedPrice.toFixed(2)}`;
}

function toggleCurrentWishlist() {
    if (currentViewingProduct) {
        toggleWishlist(null, currentViewingProduct.id);
    }
}

// ================= WISHLIST =================
async function loadWishlist() {
    if (!getLoggedInUser()) return;
    try {
        const res = await fetch("/api/wishlist", { headers: getAuthHeaders() });
        const data = await res.json();
        cachedWishlistIds = data.product_ids || [];

        const grid = document.getElementById("wishlistGrid");
        const emptyMsg = document.getElementById("emptyWishlistMsg");
        if (!grid) return;
        grid.innerHTML = "";

        const items = data.wishlist || [];
        if (items.length === 0) {
            emptyMsg.style.display = "block";
        } else {
            emptyMsg.style.display = "none";
            items.forEach(product => {
                const card = document.createElement("div");
                card.className = "product-card";
                card.innerHTML = `
                    <div class="wishlist active" onclick="toggleWishlist(event, ${product.product_id})">❤</div>
                    <img src="${product.image}" alt="${product.name}" onclick="openProductModal(${product.product_id})">
                    <div class="product-info" onclick="openProductModal(${product.product_id})">
                        <h3>${product.name}</h3>
                        <p class="price">$${product.price.toFixed(2)}</p>
                    </div>
                    <div style="padding: 0 20px 20px 20px;">
                        <button class="add-btn" onclick="addToCartDirect(${product.product_id}, event)">Move to Bag</button>
                    </div>
                `;
                grid.appendChild(card);
            });
        }
    } catch (err) {
        console.error(err);
    }
}

async function toggleWishlist(event, productId) {
    if (event) event.stopPropagation();
    if (!getLoggedInUser()) {
        showToast("Please log in to save items to your wishlist.");
        openLogin();
        return;
    }

    try {
        const res = await fetch("/api/wishlist/toggle", {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ product_id: productId })
        });
        const data = await res.json();

        if (data.action === "added") {
            cachedWishlistIds.push(productId);
            showToast("Saved to your personal wishlist.");
        } else {
            cachedWishlistIds = cachedWishlistIds.filter(id => id !== productId);
            showToast("Removed from wishlist.");
        }

        loadProducts();
        if (document.getElementById("wishlistView").style.display === "block") {
            loadWishlist();
        }
    } catch (err) {
        console.error(err);
    }
}

// ================= CART OPERATIONS =================
let clientCart = [];

function toggleCart() {
    const sidebar = document.getElementById("cartSidebar");
    sidebar.classList.toggle("open");
    document.getElementById("cartOverlay").style.display = sidebar.classList.contains("open") ? "block" : "none";
    if (sidebar.classList.contains("open")) {
        loadCart();
    }
}

async function loadCart() {
    if (!getLoggedInUser()) {
        // Fallback local memory cart for guest
        renderCartUI(clientCart, 0);
        return;
    }

    try {
        const res = await fetch("/api/cart", { headers: getAuthHeaders() });
        const data = await res.json();
        clientCart = data.items || [];
        renderCartUI(clientCart, data.subtotal || 0);
    } catch (err) {
        console.error(err);
    }
}

async function addToCartDirect(productId, event) {
    if (event) event.stopPropagation();
    await addToCartItem(productId, "50 mL", 1);
}

async function addCurrentToCart() {
    if (!currentViewingProduct) return;
    const size = `${currentSelectedSize} mL`;
    await addToCartItem(currentViewingProduct.id, size, detailCurrentQty);
    closeProductModal();
}

async function addToCartItem(productId, size, quantity) {
    if (!getLoggedInUser()) {
        showToast("Please log in to add formulations to your bag.");
        openLogin();
        return;
    }

    try {
        const res = await fetch("/api/cart", {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ product_id: productId, size, quantity })
        });
        const data = await res.json();

        if (!res.ok) {
            return alert(data.error || "Cannot add item to bag.");
        }

        showToast(data.message);
        loadCart();
        toggleCart();
    } catch (err) {
        console.error(err);
    }
}

async function updateQuantity(itemId, change) {
    const item = clientCart.find(i => i.id === itemId);
    if (!item) return;

    const newQty = item.quantity + change;
    try {
        await fetch(`/api/cart/${itemId}`, {
            method: "PUT",
            headers: getAuthHeaders(),
            body: JSON.stringify({ quantity: newQty })
        });
        loadCart();
    } catch (err) {
        console.error(err);
    }
}

async function removeFromCart(itemId) {
    try {
        await fetch(`/api/cart/${itemId}`, {
            method: "DELETE",
            headers: getAuthHeaders()
        });
        loadCart();
        showToast("Formulation removed from bag.");
    } catch (err) {
        console.error(err);
    }
}

function renderCartUI(items, subtotal) {
    const container = document.getElementById("cartItems");
    container.innerHTML = "";

    const totalCount = items.reduce((sum, i) => sum + i.quantity, 0);
    document.getElementById("cartCount").innerText = totalCount;

    if (items.length === 0) {
        container.innerHTML = `<p class="empty-cart-msg">Your cart is empty.</p>`;
        document.getElementById("cartSubtotalText").innerText = "$0.00";
        document.getElementById("cartTotal").innerText = "$0.00";
        document.getElementById("discountRow").style.display = "none";
        document.getElementById("discountMsg").style.display = "none";
        return;
    }

    items.forEach(item => {
        container.innerHTML += `
            <div class="cart-item">
                <img src="${item.image}" alt="${item.name}">
                <div class="cart-item-details">
                    <h4>${item.name}</h4>
                    <p style="font-size: 11px; color: #732a48;">Size: ${item.size}</p>
                    <p>$${item.price.toFixed(2)}</p>
                    <div class="qty-controls">
                        <button class="qty-btn" onclick="updateQuantity(${item.id}, -1)">-</button>
                        <span class="qty-number">${item.quantity}</span>
                        <button class="qty-btn" onclick="updateQuantity(${item.id}, 1)">+</button>
                    </div>
                    <span class="remove-item" onclick="removeFromCart(${item.id})">Remove</span>
                </div>
            </div>`;
    });

    document.getElementById("cartSubtotalText").innerText = `$${subtotal.toFixed(2)}`;

    // Member 10% discount
    const user = getLoggedInUser();
    let memberDiscount = 0;
    if (user) {
        memberDiscount = subtotal * 0.10;
        document.getElementById("discountMsg").innerText = "✨ 10% Member Privilege Applied! ✨";
        document.getElementById("discountMsg").className = "discount-msg success";
        document.getElementById("discountMsg").style.display = "block";
    } else {
        document.getElementById("discountMsg").innerText = "Become a Member to unlock a 10% discount!";
        document.getElementById("discountMsg").className = "discount-msg";
        document.getElementById("discountMsg").style.display = "block";
    }

    const totalDiscount = memberDiscount + activePromoDiscount;
    if (totalDiscount > 0) {
        document.getElementById("discountRow").style.display = "flex";
        document.getElementById("cartDiscountText").innerText = `-$${totalDiscount.toFixed(2)}`;
    } else {
        document.getElementById("discountRow").style.display = "none";
    }

    const finalTotal = Math.max(0, subtotal - totalDiscount);
    document.getElementById("cartTotal").innerText = `$${finalTotal.toFixed(2)}`;
}

async function applyPromo() {
    const code = document.getElementById("promoInput").value.trim().toUpperCase();
    if (!code) return alert("Please enter a promo code.");

    const subtotalText = document.getElementById("cartSubtotalText").innerText.replace('$', '');
    const subtotal = parseFloat(subtotalText) || 0;

    try {
        const res = await fetch("/api/coupons/validate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                code: code,
                subtotal: subtotal,
                is_member: !!getLoggedInUser()
            })
        });
        const data = await res.json();

        if (!res.ok) {
            return alert(data.error || "Invalid coupon.");
        }

        activePromoCode = data.code;
        activePromoDiscount = data.coupon_discount;

        const successMsg = document.getElementById("promoSuccessMsg");
        successMsg.innerText = `🎉 ${data.code} Applied: $${data.coupon_discount.toFixed(2)} Off!`;
        successMsg.style.display = "block";

        loadCart();
    } catch (err) {
        console.error(err);
    }
}

// ================= CHECKOUT & MULTI-STEP ORDERING =================
async function processCheckout() {
    if (clientCart.length === 0) return alert("Your bag is empty!");
    toggleCart();

    const user = getLoggedInUser();
    if (user) {
        document.getElementById("fullName").value = user.name || "";
        document.getElementById("phone").value = user.phone || "";
        await loadCheckoutAddresses();
    }

    document.getElementById("checkoutModal").style.display = "flex";
    updateCheckoutTotal();
}

function closeCheckoutModal() {
    document.getElementById("checkoutModal").style.display = "none";
}

async function loadCheckoutAddresses() {
    try {
        const res = await fetch("/api/addresses", { headers: getAuthHeaders() });
        const data = await res.json();
        const addrs = data.addresses || [];
        const picker = document.getElementById("checkoutAddressPicker");
        const container = document.getElementById("checkoutSavedAddressSelect");

        if (addrs.length > 0) {
            container.style.display = "block";
            picker.innerHTML = `<option value="">-- Choose from saved addresses --</option>`;
            addrs.forEach(a => {
                picker.innerHTML += `<option value="${a.id}" data-street="${a.street}" data-city="${a.city}" data-zip="${a.zip_code}" data-name="${a.full_name}" data-phone="${a.phone}">${a.full_name} (${a.city})</option>`;
            });

            // Auto-populate default if available
            const def = addrs.find(a => a.is_default);
            if (def) {
                document.getElementById("address").value = def.street;
                document.getElementById("city").value = def.city;
                document.getElementById("zipCode").value = def.zip_code;
            }
        }
    } catch (err) {
        console.error(err);
    }
}

function populateCheckoutAddress(addrId) {
    const picker = document.getElementById("checkoutAddressPicker");
    const opt = picker.options[picker.selectedIndex];
    if (opt && opt.value) {
        document.getElementById("fullName").value = opt.getAttribute("data-name");
        document.getElementById("phone").value = opt.getAttribute("data-phone");
        document.getElementById("address").value = opt.getAttribute("data-street");
        document.getElementById("city").value = opt.getAttribute("data-city");
        document.getElementById("zipCode").value = opt.getAttribute("data-zip");
    }
}

async function updateCheckoutTotal() {
    const shippingSpeed = document.querySelector('input[name="shipping"]:checked').value === "15" ? "express" : "standard";
    const user = getLoggedInUser();

    const itemsPayload = clientCart.map(i => ({
        product_id: i.product_id,
        size: i.size,
        quantity: i.quantity
    }));

    try {
        const res = await fetch("/api/checkout/calculate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                items: itemsPayload,
                coupon_code: activePromoCode,
                shipping_speed: shippingSpeed,
                is_member: !!user
            })
        });
        const calc = await res.json();

        document.getElementById("checkoutSubTotal").innerText = `$${calc.subtotal.toFixed(2)}`;
        document.getElementById("checkoutDiscount").innerText = `-$${calc.total_discount.toFixed(2)}`;
        document.getElementById("checkoutShipping").innerText = calc.shipping_cost === 0 ? "Free" : `+$${calc.shipping_cost.toFixed(2)}`;
        document.getElementById("finalCheckoutTotal").innerText = `$${calc.final_total.toFixed(2)}`;
    } catch (err) {
        console.error(err);
    }
}

function selectPayment(el, method) {
    selectedPaymentMethod = method;
    document.querySelectorAll(".pay-box").forEach(box => box.classList.remove("active"));
    el.classList.add("active");

    document.getElementById("razorpayForm").style.display = method === 'Razorpay' ? 'block' : 'none';
    document.getElementById("cardForm").style.display = method === 'Credit Card' ? 'flex' : 'none';
    document.getElementById("upiForm").style.display = method === 'UPI' ? 'flex' : 'none';
    document.getElementById("codForm").style.display = method === 'COD' ? 'block' : 'none';
}

async function placeOrder() {
    const name = document.getElementById("fullName").value.trim();
    const phone = document.getElementById("phone").value.trim();
    const address = document.getElementById("address").value.trim();
    const city = document.getElementById("city").value.trim();
    const zip = document.getElementById("zipCode").value.trim();

    if (!name || !phone || !address || !city || !zip) {
        return alert("Please complete all delivery destination details.");
    }

    const nameRegex = /^[A-Za-z\s]+$/;
    if (!nameRegex.test(name)) return alert("Full Name should contain alphabets only.");

    const shippingSpeed = document.querySelector('input[name="shipping"]:checked').value === "15" ? "VIP Express" : "Standard Delivery";
    const user = getLoggedInUser();

    const orderPayload = {
        customer_name: name,
        customer_email: user ? user.email : "guest@lumiere.com",
        customer_phone: phone,
        shipping_address: address,
        city: city,
        zip_code: zip,
        shipping_method: shippingSpeed,
        payment_method: selectedPaymentMethod,
        coupon_code: activePromoCode,
        items: clientCart.map(i => ({
            product_id: i.product_id,
            size: i.size,
            quantity: i.quantity
        }))
    };

    // If Razorpay is chosen
    if (selectedPaymentMethod === "Razorpay") {
        const totalStr = document.getElementById("finalCheckoutTotal").innerText.replace('$', '');
        const amountNum = parseFloat(totalStr);

        try {
            const rzpRes = await fetch("/api/payments/razorpay/create-order", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ amount: amountNum })
            });
            const rzpData = await rzpRes.json();

            // Setup Razorpay options
            const options = {
                "key": rzpData.key_id,
                "amount": rzpData.amount,
                "currency": "INR",
                "name": "LUMIÈRE Beauty Atelier",
                "description": "Luxury Dermatological Formulation Order",
                "order_id": rzpData.razorpay_order_id,
                "handler": async function (response) {
                    orderPayload.razorpay_order_id = response.razorpay_order_id;
                    orderPayload.razorpay_payment_id = response.razorpay_payment_id;
                    orderPayload.razorpay_signature = response.razorpay_signature;

                    await finalizeOrderSubmission(orderPayload);
                },
                "prefill": {
                    "name": name,
                    "email": user ? user.email : "client@lumiere.com",
                    "contact": phone
                },
                "theme": { "color": "#732a48" }
            };

            // In test mode without live gateway popup, simulate verified test transaction seamlessly
            if (rzpData.is_test_mode) {
                const proceed = confirm(`⚡ Razorpay Test Mode Active\nSimulate payment verification for $${amountNum.toFixed(2)}?`);
                if (proceed) {
                    orderPayload.razorpay_order_id = rzpData.razorpay_order_id;
                    orderPayload.razorpay_payment_id = `pay_test_${Date.now()}`;
                    await finalizeOrderSubmission(orderPayload);
                    return;
                }
            } else if (window.Razorpay) {
                const rzp = new Razorpay(options);
                rzp.open();
                return;
            }
        } catch (err) {
            console.error("Razorpay error, falling back:", err);
        }
    }

    // Direct Placement for Card, UPI or COD
    await finalizeOrderSubmission(orderPayload);
}

async function finalizeOrderSubmission(orderPayload) {
    try {
        const res = await fetch("/api/orders/place", {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify(orderPayload)
        });
        const data = await res.json();

        if (!res.ok) {
            return alert(data.error || "Order placement failed.");
        }

        closeCheckoutModal();
        clientCart = [];
        activePromoCode = "";
        activePromoDiscount = 0;
        document.getElementById("promoSuccessMsg").style.display = "none";

        // Display Cinematic Confirmation
        document.getElementById("randomOrderNum").innerText = data.order_number;
        document.getElementById("receiptName").innerText = data.customer_name.split(" ")[0];
        document.getElementById("receiptTotal").innerText = data.total;

        const cinematic = document.getElementById("cinematicConfirmation");
        cinematic.style.display = "flex";
        setTimeout(() => cinematic.classList.add("active"), 50);

        loadCart();
    } catch (err) {
        console.error(err);
        alert("An error occurred during order confirmation.");
    }
}

function closeCinematic() {
    const cinematic = document.getElementById("cinematicConfirmation");
    cinematic.classList.remove("active");
    setTimeout(() => {
        cinematic.style.display = "none";
        navigate('orders');
    }, 800);
}

// ================= ORDERS, TRACKING & INVOICES =================
let cachedOrders = [];

async function loadOrders() {
    if (!getLoggedInUser()) return;
    try {
        const res = await fetch("/api/orders", { headers: getAuthHeaders() });
        const data = await res.json();
        cachedOrders = data.orders || [];

        const container = document.getElementById("ordersContainer");
        const emptyMsg = document.getElementById("emptyOrdersMsg");
        container.innerHTML = "";

        if (cachedOrders.length === 0) {
            emptyMsg.style.display = "block";
        } else {
            emptyMsg.style.display = "none";
            cachedOrders.forEach(order => {
                const isDelivered = order.order_status === "Delivered";
                const isCancelled = order.order_status === "Cancelled";
                const isCanCancel = ["Order Placed", "Confirmed", "Order Confirmed"].includes(order.order_status);

                const itemsSummary = (order.items || []).map(i => `${i.quantity}x ${i.product_name}`).join(", ");

                container.innerHTML += `
                    <div class="order-card">
                        <div>
                            <h4>Order #${order.order_number}</h4>
                            <p style="font-size: 12px; color: #777;">Date: ${new Date(order.created_at).toLocaleDateString()} | Total Items: ${order.item_count}</p>
                            <p style="font-size: 12px; color: #555; margin-top: 4px;">Formulations: <em>${itemsSummary}</em></p>
                            <div style="display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap;">
                                <button class="btn-luxury" style="padding: 6px 12px; font-size: 10px;" onclick="trackOrder('${order.order_number}')">📍 Live Tracking</button>
                                <button class="btn-outline" style="padding: 6px 12px; font-size: 10px;" onclick="printInvoice('${order.order_number}')">🧾 View Invoice</button>
                                ${isCanCancel ? `<button class="btn-danger" style="padding: 6px 12px; font-size: 10px;" onclick="openCancelModal('${order.order_number}')">Cancel Order</button>` : ''}
                                ${isDelivered ? `<button class="btn-outline" style="padding: 6px 12px; font-size: 10px;" onclick="openReturnModal('${order.order_number}')">Request Return</button>` : ''}
                            </div>
                        </div>
                        <div style="text-align: right;">
                            <span class="status-badge badge-${order.order_status.toLowerCase().replace(/ /g, '_')}">${order.order_status}</span>
                            <p style="font-weight: 600; font-size: 16px; margin-top: 8px;">$${order.total_amount.toFixed(2)}</p>
                            <span style="font-size: 11px; color: #888;">${order.payment_method} (${order.payment_status})</span>
                        </div>
                    </div>`;
            });
        }

        // Curated bestsellers below orders
        const resProd = await fetch("/api/products?sort=rating-desc");
        const prodData = await resProd.json();
        renderProducts((prodData.products || []).slice(0, 4), "bestsellersGrid");
    } catch (err) {
        console.error(err);
    }
}

// 7-STAGE LIVE ORDER TRACKING
async function trackOrder(orderNumber) {
    try {
        const res = await fetch(`/api/orders/${orderNumber}`);
        const data = await res.json();
        const order = data.order;
        if (!order) return;

        document.getElementById("trackModalOrderNum").innerText = order.order_number;

        const container = document.getElementById("trackingStepperContainer");
        container.innerHTML = "";

        const allStages = [
            "Order Placed",
            "Confirmed",
            "Processing",
            "Packed",
            "Shipped",
            "Out for Delivery",
            "Delivered"
        ];

        const history = order.tracking_timeline || [];
        const currentStageIndex = allStages.indexOf(order.order_status);

        allStages.forEach((stg, index) => {
            const histItem = history.find(h => h.stage.toLowerCase() === stg.toLowerCase());
            const isCompleted = index <= currentStageIndex;
            const isActive = index === currentStageIndex;

            let statusClass = "";
            if (isCompleted) statusClass = "completed";
            if (isActive) statusClass += " active";

            const timeStr = histItem ? new Date(histItem.timestamp).toLocaleString() : "Pending progression";
            const noteStr = histItem ? histItem.status_text : `Formulation will proceed to ${stg}.`;
            const locStr = histItem ? histItem.location : "Lumiere Logistics";

            container.innerHTML += `
                <div class="stepper-item ${statusClass}">
                    <div class="stepper-icon">${isCompleted ? '✓' : index + 1}</div>
                    <div class="stepper-content">
                        <h5>${stg}</h5>
                        <p>${noteStr}</p>
                        <span class="timestamp">${timeStr} • ${locStr}</span>
                    </div>
                </div>`;
        });

        document.getElementById("trackingDetailModal").style.display = "flex";
    } catch (err) {
        console.error(err);
    }
}

function closeTrackingModal() {
    document.getElementById("trackingDetailModal").style.display = "none";
}

// INVOICE PRINT
async function printInvoice(orderNumber) {
    try {
        const res = await fetch(`/api/orders/${orderNumber}`);
        const data = await res.json();
        const order = data.order;
        if (!order) return;

        let itemsHtml = "";
        (order.items || []).forEach(item => {
            itemsHtml += `
                <tr class="item">
                    <td>${item.product_name} (${item.size})</td>
                    <td>$${item.price.toFixed(2)}</td>
                    <td>${item.quantity}</td>
                    <td style="text-align: right;">$${item.total.toFixed(2)}</td>
                </tr>`;
        });

        document.getElementById("invoiceContentArea").innerHTML = `
            <table class="invoice-table">
                <tr>
                    <td colspan="2">
                        <h2 style="font-family: 'Playfair Display', serif; font-size: 28px; margin: 0; color: #111;">LUMIÈRE</h2>
                        <span style="font-size: 11px; letter-spacing: 2px; color: #732a48;">LUXURY DERMATOLOGICAL ATELIER</span>
                    </td>
                    <td colspan="2" style="text-align: right;">
                        <strong>Invoice #${order.order_number}</strong><br>
                        Date: ${new Date(order.created_at).toLocaleDateString()}<br>
                        Payment: ${order.payment_method} (${order.payment_status})
                    </td>
                </tr>
                <tr style="height: 20px;"></tr>
                <tr>
                    <td colspan="2">
                        <strong>Billed To:</strong><br>
                        ${order.customer_name}<br>
                        ${order.customer_email}<br>
                        ${order.customer_phone}
                    </td>
                    <td colspan="2" style="text-align: right;">
                        <strong>Shipped To:</strong><br>
                        ${order.shipping_address}<br>
                        ${order.city} - ${order.zip_code}<br>
                        Speed: ${order.shipping_method}
                    </td>
                </tr>
                <tr style="height: 30px;"></tr>
                <tr class="heading">
                    <td>Formulation</td>
                    <td>Unit Price</td>
                    <td>Qty</td>
                    <td style="text-align: right;">Line Total</td>
                </tr>
                ${itemsHtml}
                <tr style="height: 20px;"></tr>
                <tr>
                    <td colspan="2"></td>
                    <td>Subtotal</td>
                    <td style="text-align: right;">$${order.subtotal.toFixed(2)}</td>
                </tr>
                <tr>
                    <td colspan="2"></td>
                    <td style="color: #27ae60;">Privilege Discounts</td>
                    <td style="text-align: right; color: #27ae60;">-$${order.discount_amount.toFixed(2)}</td>
                </tr>
                <tr>
                    <td colspan="2"></td>
                    <td>Shipping Fee</td>
                    <td style="text-align: right;">$${order.shipping_cost.toFixed(2)}</td>
                </tr>
                <tr class="total">
                    <td colspan="2"></td>
                    <td><strong>Total Amount</strong></td>
                    <td style="text-align: right;"><strong>$${order.total_amount.toFixed(2)}</strong></td>
                </tr>
            </table>
        `;
        document.getElementById("invoiceModal").style.display = "flex";
    } catch (err) {
        console.error(err);
    }
}

function closeInvoiceModal() {
    document.getElementById("invoiceModal").style.display = "none";
}

// CANCELLATION & RETURNS
function openCancelModal(orderNumber) {
    activeOrderForCancel = orderNumber;
    document.getElementById("cancelModalOrderNum").innerText = orderNumber;
    document.getElementById("cancelModal").style.display = "flex";
}

function closeCancelModal() {
    document.getElementById("cancelModal").style.display = "none";
}

async function confirmCancelOrder() {
    if (!activeOrderForCancel) return;
    const reason = document.getElementById("cancelReasonSelect").value;
    try {
        const res = await fetch(`/api/orders/${activeOrderForCancel}/cancel`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ reason })
        });
        const data = await res.json();
        if (res.ok) {
            closeCancelModal();
            showToast("Order has been cancelled.");
            loadOrders();
        } else {
            alert(data.error);
        }
    } catch (err) {
        console.error(err);
    }
}

function openReturnModal(orderNumber) {
    activeOrderForReturn = orderNumber;
    document.getElementById("returnModalOrderNum").innerText = orderNumber;
    document.getElementById("returnModal").style.display = "flex";
}

function closeReturnModal() {
    document.getElementById("returnModal").style.display = "none";
}

async function confirmReturnRequest() {
    if (!activeOrderForReturn) return;
    const reason = document.getElementById("returnReasonText").value.trim();
    if (!reason) return alert("Please specify the return reason.");

    try {
        const res = await fetch(`/api/orders/${activeOrderForReturn}/return`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ reason })
        });
        const data = await res.json();
        if (res.ok) {
            closeReturnModal();
            showToast("Return request submitted for concierge review.");
            loadOrders();
        } else {
            alert(data.error);
        }
    } catch (err) {
        console.error(err);
    }
}

// ================= REVIEWS =================
function openReviewModalForCurrent() {
    if (!currentViewingProduct) return;
    activeReviewProductId = currentViewingProduct.id;
    document.getElementById("reviewProductName").innerText = currentViewingProduct.name;
    document.getElementById("reviewModal").style.display = "flex";
    setRating(5);
}

function closeReviewModal() {
    document.getElementById("reviewModal").style.display = "none";
}

function setRating(rating) {
    document.getElementById("currentRating").value = rating;
    const stars = document.querySelectorAll(".star");
    stars.forEach((star, index) => {
        if (index < rating) star.classList.add("selected");
        else star.classList.remove("selected");
    });
}

async function submitReview() {
    const rating = parseInt(document.getElementById("currentRating").value);
    const comment = document.getElementById("reviewText").value.trim();
    if (!comment) return alert("Please share a few words about your experience.");

    try {
        const res = await fetch(`/api/products/${activeReviewProductId}/reviews`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ rating, comment })
        });
        const data = await res.json();
        if (res.ok) {
            closeReviewModal();
            document.getElementById("reviewText").value = "";
            const successModal = document.getElementById("reviewSuccessModal");
            successModal.style.display = "flex";
            setTimeout(() => successModal.classList.add("active"), 50);
            if (currentViewingProduct) openProductModal(currentViewingProduct.id);
        } else {
            alert(data.error || "Unable to publish review. Authentication required.");
        }
    } catch (err) {
        console.error(err);
        alert("An error occurred while publishing your review.");
    }
}

function closeReviewSuccessModal() {
    const successModal = document.getElementById("reviewSuccessModal");
    successModal.classList.remove("active");
    setTimeout(() => { successModal.style.display = "none"; }, 800);
}

// ================= PROFILE & ADDRESSES =================
async function loadProfile() {
    const user = getLoggedInUser();
    if (!user) return;

    document.getElementById("profName").value = user.name || "";
    document.getElementById("profEmail").value = user.email || "";
    document.getElementById("profPhone").value = user.phone || "";
    if (user.skin_type) document.getElementById("profSkinType").value = user.skin_type;
    if (user.hair_goals) document.getElementById("profHairGoals").value = user.hair_goals;

    loadSavedAddresses();
}

async function saveProfileChanges() {
    const name = document.getElementById("profName").value.trim();
    const phone = document.getElementById("profPhone").value.trim();
    const skin_type = document.getElementById("profSkinType").value;
    const hair_goals = document.getElementById("profHairGoals").value;

    try {
        const res = await fetch("/api/auth/profile", {
            method: "PUT",
            headers: getAuthHeaders(),
            body: JSON.stringify({ name, phone, skin_type, hair_goals })
        });
        const data = await res.json();
        if (res.ok) {
            localStorage.setItem("lumiere_user", JSON.stringify(data.user));
            updateNavAuthUI();
            showToast("Beauty profile updated successfully.");
        }
    } catch (err) {
        console.error(err);
    }
}

async function changeUserPassword() {
    const oldPass = document.getElementById("profOldPass").value;
    const newPass = document.getElementById("profNewPass").value;
    if (!oldPass || !newPass) return alert("Please enter both current and new password.");

    try {
        const res = await fetch("/api/auth/password", {
            method: "PUT",
            headers: getAuthHeaders(),
            body: JSON.stringify({ old_password: oldPass, new_password: newPass })
        });
        const data = await res.json();
        if (res.ok) {
            document.getElementById("profOldPass").value = "";
            document.getElementById("profNewPass").value = "";
            showToast("Password updated securely.");
        } else {
            alert(data.error);
        }
    } catch (err) {
        console.error(err);
    }
}

async function loadSavedAddresses() {
    try {
        const res = await fetch("/api/addresses", { headers: getAuthHeaders() });
        const data = await res.json();
        const list = document.getElementById("savedAddressesList");
        list.innerHTML = "";

        const addrs = data.addresses || [];
        if (addrs.length === 0) {
            list.innerHTML = `<p style="font-size: 13px; color: #888;">No saved addresses yet.</p>`;
        } else {
            addrs.forEach(a => {
                list.innerHTML += `
                    <div class="address-item ${a.is_default ? 'default' : ''}">
                        ${a.is_default ? '<span class="default-pill">Default</span>' : ''}
                        <strong>${a.full_name}</strong> (${a.phone})<br>
                        <span style="font-size: 13px; color: #555;">${a.street}, ${a.city} - ${a.zip_code}</span>
                    </div>`;
            });
        }
    } catch (err) {
        console.error(err);
    }
}

function openNewAddressModal() {
    document.getElementById("newAddressModal").style.display = "flex";
}

function closeNewAddressModal() {
    document.getElementById("newAddressModal").style.display = "none";
}

async function saveNewAddress() {
    const full_name = document.getElementById("newAddrName").value.trim();
    const phone = document.getElementById("newAddrPhone").value.trim();
    const street = document.getElementById("newAddrStreet").value.trim();
    const city = document.getElementById("newAddrCity").value.trim();
    const zip_code = document.getElementById("newAddrZip").value.trim();
    const is_default = document.getElementById("newAddrDefault").checked;

    if (!full_name || !phone || !street || !city || !zip_code) {
        return alert("Please complete all address fields.");
    }

    try {
        const res = await fetch("/api/addresses", {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ full_name, phone, street, city, zip_code, is_default })
        });
        if (res.ok) {
            closeNewAddressModal();
            showToast("Address added to your address book.");
            loadSavedAddresses();
        }
    } catch (err) {
        console.error(err);
    }
}

// ================= CONCIERGE & NEWSLETTER =================
async function submitContactForm() {
    const name = document.getElementById("contactName").value.trim();
    const email = document.getElementById("contactEmail").value.trim();
    const subject = document.getElementById("contactSubject").value.trim();
    const message = document.getElementById("contactMessage").value.trim();

    if (!name || !email || !message) return alert("Please fill name, email, and message.");

    try {
        const res = await fetch("/api/contact", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, email, subject, message })
        });
        const data = await res.json();
        showToast(data.message);
        document.getElementById("contactName").value = "";
        document.getElementById("contactEmail").value = "";
        document.getElementById("contactSubject").value = "";
        document.getElementById("contactMessage").value = "";
    } catch (err) {
        console.error(err);
    }
}

async function subscribeNewsletter() {
    const email = document.getElementById("newsletterInput").value.trim();
    if (!email) return alert("Please provide your email address.");

    try {
        const res = await fetch("/api/newsletter", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email })
        });
        const data = await res.json();
        showToast(data.message);
        document.getElementById("newsletterInput").value = "";
    } catch (err) {
        console.error(err);
    }
}

function toggleFaq(element) {
    const item = element.parentElement;
    item.classList.toggle("open");
}

// ================= APPLICATION INITIALIZATION =================
window.addEventListener("DOMContentLoaded", () => {
    updateNavAuthUI();
    loadWishlist();
    loadProducts();
    loadCart();
    loadRecentlyViewed();
});