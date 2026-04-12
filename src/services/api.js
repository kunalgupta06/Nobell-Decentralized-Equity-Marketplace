const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8001";

function getToken() {
  return localStorage.getItem("nobell_token");
}

function setToken(token) {
  localStorage.setItem("nobell_token", token);
}

function clearToken() {
  localStorage.removeItem("nobell_token");
  localStorage.removeItem("nobell_user");
}

function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem("nobell_user"));
  } catch {
    return null;
  }
}

function setStoredUser(user) {
  localStorage.setItem("nobell_user", JSON.stringify(user));
}

async function request(path, { method = "GET", body, headers = {}, isFormData = false } = {}) {
  const token = getToken();
  const reqHeaders = { ...headers };
  if (token) reqHeaders["Authorization"] = `Bearer ${token}`;
  if (body && !isFormData) reqHeaders["Content-Type"] = "application/json";

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: reqHeaders,
    body: isFormData ? body : body ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

// ── Auth ──────────────────────────────────────────────────────────────────────

export async function fetchNonce(address) {
  return request("/auth/nonce", { method: "POST", body: { address } });
}

export async function login(message, signature) {
  const data = await request("/auth/login", { method: "POST", body: { message, signature } });
  setToken(data.token);
  setStoredUser(data.user);
  return data;
}

export async function demoLogin(role) {
  const data = await request("/auth/demo-login", { method: "POST", body: { role } });
  setToken(data.token);
  setStoredUser(data.user);
  return data;
}

// ── Users ─────────────────────────────────────────────────────────────────────

export async function registerRole(role, display_name) {
  const data = await request("/users/register", {
    method: "POST",
    body: { role, display_name: display_name || undefined },
  });
  setToken(data.token);
  setStoredUser(data.user);
  return data;
}

export async function fetchMe() {
  return request("/users/me");
}

// ── Companies ─────────────────────────────────────────────────────────────────

export async function createCompany({ name, ticker, metadata_json, initial_supply }) {
  return request("/companies", {
    method: "POST",
    body: { name, ticker, metadata_json, initial_supply },
  });
}

export async function fetchCompanies() {
  return request("/companies");
}

// ── Listings ──────────────────────────────────────────────────────────────────

export async function fetchListings(params = {}) {
  const qs = new URLSearchParams(params).toString();
  return request(`/listings${qs ? "?" + qs : ""}`);
}

export async function fetchListing(id) {
  return request(`/listings/${id}`);
}

export async function createListing(formData) {
  return request("/listings", { method: "POST", body: formData, isFormData: true });
}

export async function verifyProof(id) {
  return request(`/listings/${id}/verify-proof`);
}

// ── Cart ──────────────────────────────────────────────────────────────────────

export async function fetchCart() {
  return request("/cart");
}

export async function addToCart(listing_id, quantity) {
  return request("/cart/items", { method: "POST", body: { listing_id, quantity } });
}

export async function removeFromCart(listing_id) {
  return request(`/cart/items/${listing_id}`, { method: "DELETE" });
}

// ── Checkout ──────────────────────────────────────────────────────────────────

export async function checkout() {
  return request("/checkout", { method: "POST" });
}

export async function fetchOrder(id) {
  return request(`/orders/${id}`);
}

// ── Inspector ─────────────────────────────────────────────────────────────────

export async function fetchInspectorQueue() {
  return request("/inspector/queue");
}

export async function approveListing(id, reason) {
  return request(`/inspector/${id}/approve`, { method: "POST", body: { reason } });
}

export async function rejectListing(id, reason) {
  return request(`/inspector/${id}/reject`, { method: "POST", body: { reason } });
}

export async function anchorBatch() {
  return request("/inspector/anchor-batch", { method: "POST" });
}

// ── Portfolio ─────────────────────────────────────────────────────────────────

export async function fetchPortfolio() {
  return request("/portfolio");
}

// ── Health ────────────────────────────────────────────────────────────────────

export async function healthCheck() {
  return request("/health");
}

export { getToken, setToken, clearToken, getStoredUser, setStoredUser };
