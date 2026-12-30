const API_BASE = "";
const state = {
  products: [],
  cart: JSON.parse(localStorage.getItem("nova_cart") || "{}"),
  history: [],
};

const rupees = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      data.error?.message ||
      data.detail ||
      "The request could not be completed.",
    );
  }
  return data;
}

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = String(value);
  return element.innerHTML;
}

function renderProducts(products) {
  const grid = document.getElementById("productGrid");
  if (!products.length) {
    grid.innerHTML = '<p class="empty-cart">No products match your filters.</p>';
    return;
  }
  grid.innerHTML = products.map((product) => `
    <article class="product-card">
      <img class="product-image" src="${escapeHtml(product.image)}" alt="${escapeHtml(product.name)}" data-product-id="${product.id}">
      <div class="product-info">
        <span class="product-category">${escapeHtml(product.category)}</span>
        <h3>${escapeHtml(product.name)}</h3>
        <div class="product-meta">
          <span class="product-price">${rupees(product.price)}</span>
          <span class="rating">★ ${product.rating}</span>
        </div>
        <div class="product-actions">
          <button class="primary-button add-cart" type="button" data-product-id="${product.id}" ${product.stock === 0 ? "disabled" : ""}>
            ${product.stock === 0 ? "Out of stock" : "Add to cart"}
          </button>
          <button class="details-button" type="button" data-product-id="${product.id}" aria-label="View ${escapeHtml(product.name)}">Details</button>
        </div>
      </div>
    </article>
  `).join("");
}

async function loadProducts() {
  const loading = document.getElementById("loadingStatus");
  loading.textContent = "Loading products...";
  try {
    const [products, categories] = await Promise.all([
      apiRequest("/api/products"),
      apiRequest("/api/products/categories"),
    ]);
    state.products = products;
    const filter = document.getElementById("categoryFilter");
    filter.innerHTML = '<option value="">All categories</option>' +
      categories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join("");
    renderProducts(products);
  } catch (err) {
    showError(err.message);
  } finally {
    loading.textContent = "";
  }
}

function showError(message) {
  const error = document.getElementById("errorMessage");
  error.textContent = message;
  error.hidden = false;
}

async function applyFilters() {
  const search = document.getElementById("searchInput").value.trim();
  const category = document.getElementById("categoryFilter").value;
  const sort = document.getElementById("sortFilter").value;
  const maxPrice = document.getElementById("maxPriceFilter").value;
  const params = new URLSearchParams();
  if (search) params.set("search", search);
  if (category) params.set("category", category);
  if (sort) params.set("sort", sort);
  if (maxPrice) params.set("max_price", maxPrice);
  try {
    renderProducts(await apiRequest(`/api/products${params.size ? `?${params}` : ""}`));
  } catch (err) {
    showError(err.message);
  }
}

function saveCart() {
  localStorage.setItem("nova_cart", JSON.stringify(state.cart));
  renderCart();
}

function addToCart(productId) {
  const product = state.products.find((item) => item.id === productId);
  if (!product || product.stock === 0) return;
  const quantity = state.cart[productId] || 0;
  if (quantity >= product.stock) return;
  state.cart[productId] = quantity + 1;
  saveCart();
  openCart();
}

function renderCart() {
  const count = Object.values(state.cart).reduce((sum, quantity) => sum + quantity, 0);
  document.getElementById("cartCount").textContent = count;
  const container = document.getElementById("cartItems");
  const ids = Object.keys(state.cart).map(Number).filter((id) => state.cart[id] > 0);
  if (!ids.length) {
    container.innerHTML = '<div class="empty-cart"><strong>Your cart is empty</strong><p>Add a product to get started.</p></div>';
    document.getElementById("cartTotal").textContent = rupees(0);
    return;
  }
  let total = 0;
  container.innerHTML = ids.map((id) => {
    const product = state.products.find((item) => item.id === id);
    if (!product) return "";
    const quantity = state.cart[id];
    total += product.price * quantity;
    return `
      <article class="cart-item">
        <img src="${escapeHtml(product.image)}" alt="">
        <div>
          <h4>${escapeHtml(product.name)}</h4>
          <strong>${rupees(product.price)}</strong>
          <div class="cart-controls">
            <button type="button" data-action="decrease" data-product-id="${id}" aria-label="Decrease quantity">−</button>
            <span>${quantity}</span>
            <button type="button" data-action="increase" data-product-id="${id}" aria-label="Increase quantity">+</button>
          </div>
        </div>
        <button class="remove-button" type="button" data-action="remove" data-product-id="${id}">Remove</button>
      </article>
    `;
  }).join("");
  document.getElementById("cartTotal").textContent = rupees(total);
}

function openCart() {
  const drawer = document.getElementById("cartDrawer");
  const overlay = document.getElementById("cartOverlay");
  drawer.classList.add("open");
  drawer.setAttribute("aria-hidden", "false");
  overlay.hidden = false;
}

function closeCart() {
  document.getElementById("cartDrawer").classList.remove("open");
  document.getElementById("cartDrawer").setAttribute("aria-hidden", "true");
  document.getElementById("cartOverlay").hidden = true;
}

async function openProductDetails(productId) {
  try {
    const product = await apiRequest(`/api/products/${productId}`);
    const specs = Object.entries(product.specifications)
      .map(([key, value]) => `<span><strong>${escapeHtml(key)}:</strong> ${escapeHtml(value)}</span>`)
      .join("");
    document.getElementById("productDetail").innerHTML = `
      <div class="detail-layout">
        <img src="${escapeHtml(product.image)}" alt="${escapeHtml(product.name)}">
        <div>
          <span class="product-category">${escapeHtml(product.category)}</span>
          <h2>${escapeHtml(product.name)}</h2>
          <p>${escapeHtml(product.description)}</p>
          <div class="spec-list">${specs}</div>
          <p><strong>${rupees(product.price)}</strong> · ★ ${product.rating} · ${product.stock} in stock</p>
          <button class="primary-button add-cart" type="button" data-product-id="${product.id}" ${product.stock === 0 ? "disabled" : ""}>Add to cart</button>
        </div>
      </div>
    `;
    document.getElementById("productDialog").showModal();
  } catch (err) {
    showError(err.message);
  }
}

function appendChat(role, text) {
  const messages = document.getElementById("chatMessages");
  const element = document.createElement("div");
  element.className = `chat-message ${role === "user" ? "user-message" : "assistant-message"}`;
  element.textContent = text;
  messages.appendChild(element);
  messages.scrollTop = messages.scrollHeight;
  return element;
}

async function submitChat(event) {
  event.preventDefault();
  const input = document.getElementById("chatInput");
  const message = input.value.trim();
  if (!message) return;
  appendChat("user", message);
  state.history.push({ role: "user", content: message });
  input.value = "";
  const typing = appendChat("assistant", "Thinking...");
  try {
    const data = await apiRequest("/api/ai/chat", {
      method: "POST",
      body: JSON.stringify({ message, history: state.history.slice(-6, -1) }),
    });
    typing.textContent = data.response;
    state.history.push({ role: "assistant", content: data.response });
  } catch (err) {
    typing.textContent = `Sorry, ${err.message}`;
  }
}

document.getElementById("searchInput").addEventListener("input", applyFilters);
document.getElementById("categoryFilter").addEventListener("change", applyFilters);
document.getElementById("sortFilter").addEventListener("change", applyFilters);
document.getElementById("maxPriceFilter").addEventListener("input", applyFilters);
document.getElementById("cartButton").addEventListener("click", openCart);
document.getElementById("closeCart").addEventListener("click", closeCart);
document.getElementById("cartOverlay").addEventListener("click", closeCart);
document.getElementById("chatForm").addEventListener("submit", submitChat);
document.getElementById("clearChat").addEventListener("click", () => {
  state.history = [];
  document.getElementById("chatMessages").innerHTML =
    '<div class="chat-message assistant-message">Hi! Tell me what you are looking for.</div>';
});
document.getElementById("closeProductDialog").addEventListener("click", () =>
  document.getElementById("productDialog").close()
);
document.getElementById("checkoutButton").addEventListener("click", () =>
  alert("This demo checkout does not process payments.")
);

document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-product-id]");
  if (!target) return;
  const productId = Number(target.dataset.productId);
  if (target.classList.contains("add-cart")) addToCart(productId);
  if (
    target.classList.contains("details-button") ||
    target.classList.contains("product-image") ||
    target.classList.contains("recommendation-card")
  ) {
    openProductDetails(productId);
  }
});

document.getElementById("cartItems").addEventListener("click", (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const productId = Number(button.dataset.productId);
  const action = button.dataset.action;
  if (action === "remove") {
    delete state.cart[productId];
  } else if (action === "increase") {
    const product = state.products.find((item) => item.id === productId);
    if (product && state.cart[productId] < product.stock) state.cart[productId]++;
  } else if (action === "decrease") {
    state.cart[productId]--;
    if (state.cart[productId] <= 0) delete state.cart[productId];
  }
  saveCart();
});

const assistantToggle = document.getElementById("assistantToggle");
const floatingAssistant = document.getElementById("floatingAssistant");
let floatingChatPending = false;

assistantToggle.addEventListener("click", () => {
  floatingAssistant.classList.add("open");
  floatingAssistant.setAttribute("aria-hidden", "false");
  document.getElementById("floatingChatInput").focus();
});

document.getElementById("closeAssistant").addEventListener("click", () => {
  floatingAssistant.classList.remove("open");
  floatingAssistant.setAttribute("aria-hidden", "true");
});

document.querySelectorAll("[data-question]").forEach((button) => {
  button.addEventListener("click", () => {
    document.getElementById("floatingChatInput").value = button.dataset.question;
    document.getElementById("floatingChatForm").requestSubmit();
  });
});

function appendFloatingMessage(role, text) {
  const messages = document.getElementById("floatingMessages");
  const element = document.createElement("div");
  element.className = `chat-message ${role === "user" ? "user-message" : "assistant-message"}`;
  element.textContent = text;
  messages.appendChild(element);
  messages.scrollTop = messages.scrollHeight;
  return element;
}

document.getElementById("floatingChatForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (floatingChatPending) return;
  const input = document.getElementById("floatingChatInput");
  const message = input.value.trim();
  if (!message) return;
  floatingChatPending = true;
  const submitButton = event.currentTarget.querySelector("button");
  submitButton.disabled = true;
  submitButton.textContent = "Sending...";
  appendFloatingMessage("user", message);
  input.value = "";
  const typing = appendFloatingMessage("assistant", "Thinking...");
  try {
    const data = await apiRequest("/api/ai/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        history: state.history.slice(-6),
      }),
    });
    const reply = data.reply || data.response;
    typing.textContent = reply;
    state.history.push({ role: "user", content: message });
    state.history.push({ role: "assistant", content: reply });
    if (data.products?.length) {
      const cards = document.createElement("div");
      cards.innerHTML = data.products.map((product) => `
        <button class="recommendation-card" type="button" data-product-id="${product.product_id}">
          <span>${escapeHtml(product.name)}</span>
          <strong>${rupees(product.price)}</strong>
        </button>
      `).join("");
      typing.appendChild(cards);
    }
  } catch (err) {
    typing.textContent = err.message;
  } finally {
    floatingChatPending = false;
    submitButton.disabled = false;
    submitButton.textContent = "Send";
  }
});

loadProducts();
renderCart();