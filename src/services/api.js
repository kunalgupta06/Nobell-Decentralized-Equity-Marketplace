const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8001";
const AI_INSPECTOR_URL = import.meta.env.VITE_AI_INSPECTOR_URL || "http://localhost:8000";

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

async function request(path, { method = "GET", body, headers = {}, isFormData = false, base = API_BASE } = {}) {
  const token = getToken();
  const reqHeaders = { ...headers };
  if (token) reqHeaders["Authorization"] = `Bearer ${token}`;
  if (body && !isFormData) reqHeaders["Content-Type"] = "application/json";

  const res = await fetch(`${base}${path}`, {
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

// Helper for AI Inspector requests
async function inspectorRequest(path, options = {}) {
  return request(path, { ...options, base: AI_INSPECTOR_URL });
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

// ── Cart (local state — no backend needed) ───────────────────────────────────

const CART_KEY = "nobell_cart";

function getLocalCart() {
  try {
    return JSON.parse(localStorage.getItem(CART_KEY)) || [];
  } catch {
    return [];
  }
}

function setLocalCart(cart) {
  localStorage.setItem(CART_KEY, JSON.stringify(cart));
}

export async function fetchCart() {
  const items = getLocalCart();
  return { items, total_items: items.length };
}

export async function addToCart(listing_id, quantity, listing_data = null) {
  const cart = getLocalCart();

  // Check if item already in cart
  const existing = cart.find((item) => item.listing_id === listing_id);
  if (existing) {
    existing.quantity += quantity;
  } else {
    cart.push({
      listing_id,
      quantity,
      added_at: new Date().toISOString(),
      ...(listing_data || {}),
    });
  }

  setLocalCart(cart);
  return { items: cart, total_items: cart.length };
}

export async function removeFromCart(listing_id) {
  const cart = getLocalCart().filter((item) => item.listing_id !== listing_id);
  setLocalCart(cart);
  return { items: cart, total_items: cart.length };
}

export function clearCart() {
  localStorage.removeItem(CART_KEY);
}

// ── Checkout (calls AI Inspector's Lightning pipeline) ───────────────────────

// ── REPLACE ONLY THE checkout FUNCTION in your api.js with this ──────────────

export async function checkout(buyerWallet, cartItems = null) {
  const items = cartItems || getLocalCart();

  if (!items || items.length === 0) {
    throw new Error("Cart is empty");
  }

  const cart = items.map((item) => ({
    asset_id: item.listing_id || item.asset_id,
    quantity: item.quantity || 1,
  }));

  const buyer = buyerWallet || getStoredUser()?.wallet_address || "bc1q_demo_buyer";

  // Run through AI Inspector's submarine swap pipeline
  const result = await inspectorRequest("/checkout", {
    method: "POST",
    body: { buyer_wallet: buyer, cart },
  });

  // If successful, update wallet + log transactions on backend (port 8001)
  if (result.status === "success" && result.processed?.length > 0) {

    // Save checkout result to localStorage so Portfolio can show it immediately
    localStorage.setItem("nobell_last_checkout", JSON.stringify(result));

    // Accumulate holdings in localStorage
    try {
      const existingHoldings = JSON.parse(localStorage.getItem("nobell_holdings") || "{}");
      for (const item of result.processed) {
        const key = item.asset_name || item.asset_id;
        if (!existingHoldings[key]) {
          existingHoldings[key] = { asset: key, quantity: 0, totalInvested: 0 };
        }
        existingHoldings[key].quantity += item.quantity || 0;
        existingHoldings[key].totalInvested += item.total_usd || 0;
      }
      localStorage.setItem("nobell_holdings", JSON.stringify(existingHoldings));
    } catch (e) { /* ignore */ }

    // Accumulate transactions in localStorage
    try {
      const existingTxs = JSON.parse(localStorage.getItem("nobell_transactions") || "[]");
      for (const item of result.processed) {
        const cert = (result.certificates || []).find(
          (c) => c.transaction_id === item.transaction_id
        );
        existingTxs.unshift({
          type: "purchase",
          amount_usd: -(item.total_usd || 0),
          asset_name: item.asset_name,
          quantity: item.quantity,
          transaction_id: item.transaction_id,
          certificate_id: item.certificate_id,
          note: `Bought ${item.quantity}x ${item.asset_name} for $${(item.total_usd || 0).toFixed(2)}`,
          status: "completed",
          timestamp: new Date().toISOString(),
        });
      }
      localStorage.setItem("nobell_transactions", JSON.stringify(existingTxs));
    } catch (e) { /* ignore */ }

    // Also try to update wallet on backend (port 8001) - may fail if wallet doesn't exist
    for (const item of result.processed) {
      try {
        const cert = (result.certificates || []).find(
          (c) => c.transaction_id === item.transaction_id
        );
        const sellerAddress = cert?.seller?.address || "bc1q_seller_treasury";

        await request("/wallet/purchase", {
          method: "POST",
          body: {
            buyer_wallet: buyer,
            seller_wallet: sellerAddress,
            amount_usd: item.total_usd,
            asset_name: item.asset_name,
            quantity: item.quantity,
            transaction_id: item.transaction_id,
          },
        });
      } catch (e) {
        console.warn("Wallet update failed for", item.asset_name, e.message);
      }
    }

    clearCart();
  }

  return result;
}

export async function getQuote(assetId, buyerWallet, quantity = 1) {
  return inspectorRequest("/transaction/quote", {
    method: "POST",
    body: {
      asset_id: assetId,
      buyer_wallet: buyerWallet || "bc1q_demo_buyer",
      quantity,
    },
  });
}

export async function fetchOrder(id) {
  return request(`/orders/${id}`);
}

// ── AI Inspector — Marketplace Data ──────────────────────────────────────────

export async function fetchStartups(params = {}) {
  const qs = new URLSearchParams(params).toString();
  return inspectorRequest(`/data/startups${qs ? "?" + qs : ""}`);
}

export async function fetchPeers(params = {}) {
  const qs = new URLSearchParams(params).toString();
  return inspectorRequest(`/data/peers${qs ? "?" + qs : ""}`);
}

export async function fetchStartupDetail(id) {
  return inspectorRequest(`/data/startups/${id}`);
}

export async function fetchPeerDetail(id) {
  return inspectorRequest(`/data/peers/${id}`);
}

export async function fetchPlatformStats() {
  return inspectorRequest("/data/stats");
}

// ── AI Inspector — Risk Analysis ─────────────────────────────────────────────

export async function inspectCompany(data) {
  return inspectorRequest("/inspect/company", { method: "POST", body: data });
}

export async function inspectPeer(data) {
  return inspectorRequest("/inspect/peer", { method: "POST", body: data });
}

// ── Taproot Assets ───────────────────────────────────────────────────────────

export async function mintTokens(data) {
  return inspectorRequest("/taproot/mint", { method: "POST", body: data });
}

export async function transferTokens(data) {
  return inspectorRequest("/taproot/transfer", { method: "POST", body: data });
}

export async function getOwnershipProof(assetId, ownerAddress) {
  return inspectorRequest(`/taproot/proof/${assetId}/${ownerAddress}`);
}

export async function verifyOwnership(assetId, ownerAddress, quantity) {
  return inspectorRequest(`/taproot/verify/${assetId}/${ownerAddress}/${quantity}`);
}

export async function fetchTaprootAssets() {
  return inspectorRequest("/taproot/assets");
}

// ── Merkle Verification ──────────────────────────────────────────────────────

export async function verifyMerkleProof(leafHash, proof, merkleRoot) {
  return inspectorRequest("/merkle/verify", {
    method: "POST",
    body: { leaf_hash: leafHash, proof, merkle_root: merkleRoot },
  });
}

export async function anchorBatch() {
  return inspectorRequest("/merkle/anchor-batch", { method: "POST" });
}

// ── Wallet ───────────────────────────────────────────────────────────────────

export async function fetchWallet(address) {
  return request(`/wallet/${address}`);
}

export async function depositWallet(address, amount) {
  return request("/wallet/deposit", {
    method: "POST",
    body: { wallet_address: address, amount_usd: amount },
  });
}

export async function fetchWalletHistory(address) {
  return request(`/wallet/${address}/history`);
}

// ── Loyalty ──────────────────────────────────────────────────────────────────

export async function fetchLoyalty(wallet) {
  return request(`/loyalty/${wallet}`);
}

export async function loyaltyLogin(wallet) {
  return request(`/loyalty/login?wallet=${wallet}`, { method: "POST" });
}

export async function fetchLeaderboard() {
  return request("/loyalty/board/top");
}

// ── Inspector Queue ──────────────────────────────────────────────────────────

export async function fetchInspectorQueue() {
  // Load pending listings from localStorage + fetch startups for inspector review
  const localListings = JSON.parse(localStorage.getItem("nobell_listings") || "[]");
  const pending = localListings.filter((l) => l.status === "pending_inspector" || !l.status);
  
  // Also fetch some startups from AI Inspector as sample queue items
  try {
    const data = await inspectorRequest("/data/startups?limit=10");
    if (data?.startups) {
      const inspectorItems = data.startups.slice(0, 5).map((s) => ({
        _id: s.startup_id,
        id: s.startup_id,
        company_name: s.company_name,
        ticker: s.startup_id,
        seller_wallet: "bc1q_seller_" + s.startup_id.toLowerCase(),
        amount: 1000,
        price_per_share_sats: Math.round((s.token_price_usd || 1) * 1000),
        created_at: new Date().toISOString(),
        listing_type: "primary",
        status: "pending_inspector",
        risk_score: { score: s.ai_risk_score, rationale: s.ai_risk_tier },
        inspector_decision: { reference_price: Math.round((s.token_price_usd || 1) * 1000) },
      }));
      return [...pending.map((l, i) => ({
        _id: `local_${i}`,
        id: `local_${i}`,
        company_name: l.asset || l.company,
        ticker: l.asset,
        seller_wallet: "you",
        amount: l.quantity,
        price_per_share_sats: l.pricePerShare,
        created_at: l.createdAt,
        listing_type: l.type,
        status: "pending_inspector",
        risk_score: { score: l.riskScore || 0 },
        inspector_decision: { reference_price: l.pricePerShare },
      })), ...inspectorItems];
    }
  } catch (e) { /* ignore */ }
  
  return pending;
}

export async function approveListing(id, reason) {
  // Update localStorage listing status
  try {
    const listings = JSON.parse(localStorage.getItem("nobell_listings") || "[]");
    const idx = listings.findIndex((l) => l.asset === id || `local_${listings.indexOf(l)}` === id);
    if (idx >= 0) {
      listings[idx].status = "approved";
      localStorage.setItem("nobell_listings", JSON.stringify(listings));
    }
  } catch (e) { /* ignore */ }
  return { status: "approved", id, reason };
}

export async function rejectListing(id, reason) {
  try {
    const listings = JSON.parse(localStorage.getItem("nobell_listings") || "[]");
    const idx = listings.findIndex((l) => l.asset === id || `local_${listings.indexOf(l)}` === id);
    if (idx >= 0) {
      listings[idx].status = "rejected";
      localStorage.setItem("nobell_listings", JSON.stringify(listings));
    }
  } catch (e) { /* ignore */ }
  return { status: "rejected", id, reason };
}
// ── Portfolio ─────────────────────────────────────────────────────────────────

export async function fetchPortfolio() {
  return request("/portfolio");
}

// ── Health ────────────────────────────────────────────────────────────────────

export async function healthCheck() {
  return request("/health");
}

export async function inspectorHealthCheck() {
  return inspectorRequest("/health");
}

export { getToken, setToken, clearToken, getStoredUser, setStoredUser };