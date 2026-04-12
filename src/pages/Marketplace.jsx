import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchListings } from "../services/api";
import Navbar from "../components/Navbar";

const MOCK_ORDERS = [
  { id: "ord_001", company: "Supamoto Inc.", ticker: "SUPA", sector: "InsurTech", description: "AI-powered insurance platform for emerging markets.", sharesAvailable: 150, pricePerShare: 4200, seller: "0xA3f1...8c2D", listedAt: "2026-04-10T14:30:00Z", type: "secondary", riskScore: 81, riskTier: "Low Risk", verification: "full", flags: [] },
  { id: "ord_002", company: "NexGen Robotics", ticker: "NXGN", sector: "Robotics", description: "Industrial automation and warehouse robotics solutions.", sharesAvailable: 500, pricePerShare: 1800, seller: "0x7B2e...1fA9", listedAt: "2026-04-09T09:15:00Z", type: "primary", riskScore: 67, riskTier: "Medium Risk", verification: "full", flags: [] },
  { id: "ord_003", company: "SolarMint Energy", ticker: "SLRM", sector: "Clean Energy", description: "Decentralized solar energy trading and tokenization.", sharesAvailable: 75, pricePerShare: 12500, seller: "0xC9d4...3e7B", listedAt: "2026-04-11T08:00:00Z", type: "primary", riskScore: 52, riskTier: "Medium-High", verification: "certificate_only", flags: ["Elevated price (+56%)"] },
  { id: "ord_004", company: "Supamoto Inc.", ticker: "SUPA", sector: "InsurTech", description: "AI-powered insurance platform for emerging markets.", sharesAvailable: 300, pricePerShare: 4350, seller: "0xE1a8...6d0F", listedAt: "2026-04-08T16:45:00Z", type: "secondary", riskScore: 81, riskTier: "Low Risk", verification: "full", flags: [] },
  { id: "ord_005", company: "DataWeave AI", ticker: "DWAI", sector: "AI / Machine Learning", description: "Enterprise data pipeline automation powered by LLMs.", sharesAvailable: 1000, pricePerShare: 950, seller: "0x5Fc2...9aB1", listedAt: "2026-04-11T11:20:00Z", type: "primary", riskScore: 74, riskTier: "Medium Risk", verification: "full", flags: [] },
  { id: "ord_006", company: "NexGen Robotics", ticker: "NXGN", sector: "Robotics", description: "Industrial automation and warehouse robotics solutions.", sharesAvailable: 200, pricePerShare: 1750, seller: "0x3Dd7...4cE8", listedAt: "2026-04-07T13:00:00Z", type: "secondary", riskScore: 67, riskTier: "Medium Risk", verification: "merkle_only", flags: [] },
];

function normalizeBackendListing(l) {
  return {
    id: l._id || l.id,
    company: l.company_name || l.company || "Unknown",
    ticker: l.ticker || "???",
    sector: l.sector || "",
    description: l.description || "",
    sharesAvailable: l.amount ?? 0,
    pricePerShare: l.price_per_share_sats ?? 0,
    seller: l.seller_wallet ? l.seller_wallet.slice(0, 6) + "..." + l.seller_wallet.slice(-4) : "?",
    sellerFull: l.seller_wallet || "",
    listedAt: l.created_at || new Date().toISOString(),
    type: l.listing_type || "primary",
    riskScore: l.risk_score?.score ?? 0,
    riskTier: l.risk_score?.rationale ?? "",
    verification: l.merkle_root ? "full" : l.certificate_ipfs_uri ? "certificate_only" : "none",
    flags: [],
    status: l.status,
  };
}

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

function timeAgo(dateStr) {
  const diff = Date.now() - new Date(dateStr).getTime();
  const hours = Math.floor(diff / 3600000);
  if (hours < 1) return "Just now";
  if (hours < 24) return hours + "h ago";
  return Math.floor(hours / 24) + "d ago";
}

function getRiskClass(score) {
  if (score >= 75) return "low";
  if (score >= 60) return "medium";
  if (score >= 45) return "medium-high";
  return "high";
}

function getVerificationLabel(v) {
  if (v === "full") return "Fully verified";
  if (v === "certificate_only") return "Certificate only";
  if (v === "merkle_only") return "On-chain only";
  return "Unverified";
}

export default function Marketplace() {
  const navigate = useNavigate();
  const { role } = useWallet();
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("recent");
  const [filterType, setFilterType] = useState("all");
  const [orders, setOrders] = useState(MOCK_ORDERS);
  const [usingMock, setUsingMock] = useState(true);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchListings({ status: "active" })
      .then((data) => {
        if (cancelled) return;
        const listings = Array.isArray(data) ? data : data.listings || data;
        if (Array.isArray(listings) && listings.length > 0) {
          setOrders(listings.map(normalizeBackendListing));
          setUsingMock(false);
        }
      })
      .catch(() => { /* keep mock data */ })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  let filtered = orders.filter(
    (o) =>
      o.company.toLowerCase().includes(search.toLowerCase()) ||
      o.ticker.toLowerCase().includes(search.toLowerCase()) ||
      (o.sector || "").toLowerCase().includes(search.toLowerCase())
  );

  if (filterType !== "all") filtered = filtered.filter((o) => o.type === filterType);

  const sorted = [...filtered].sort((a, b) => {
    if (sortBy === "price-low") return a.pricePerShare - b.pricePerShare;
    if (sortBy === "price-high") return b.pricePerShare - a.pricePerShare;
    if (sortBy === "risk-low") return b.riskScore - a.riskScore;
    return new Date(b.listedAt) - new Date(a.listedAt);
  });

  return (
    <div className="app-shell">
      <Navbar />

      <main className="marketplace">
        <div className="marketplace__header">
          <div>
            <h1 className="heading-lg">Marketplace</h1>
            <p className="text-body" style={{ marginTop: "0.25rem" }}>
              {loading ? "Loading..." : `${sorted.length} active listing${sorted.length !== 1 ? "s" : ""}`}
              {usingMock && !loading && <span className="text-small" style={{ marginLeft: "0.5rem", opacity: 0.5 }}>(demo data)</span>}
            </p>
          </div>

          <button
            className="btn-primary"
            style={{ width: "auto", padding: "0.65rem 1.25rem" }}
            onClick={() => navigate("/create-listing")}
          >
            {role === "startup" ? "+ List shares" : "+ Sell shares"}
          </button>
        </div>

        <div className="marketplace__controls">
          <div className="search-box">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" style={{ flexShrink: 0 }}>
              <circle cx="7" cy="7" r="5.5" stroke="currentColor" strokeWidth="1.2" />
              <path d="M11 11L14 14" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
            </svg>
            <input
              type="text"
              className="search-box__input"
              placeholder="Search company, ticker, or sector..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="marketplace__controls-right">
            <select className="sort-select" value={filterType} onChange={(e) => setFilterType(e.target.value)}>
              <option value="all">All listings</option>
              <option value="primary">Primary (from company)</option>
              <option value="secondary">Secondary (resale)</option>
            </select>

            <select className="sort-select" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="recent">Recently listed</option>
              <option value="price-low">Price: low to high</option>
              <option value="price-high">Price: high to low</option>
              <option value="risk-low">Lowest risk first</option>
            </select>
          </div>
        </div>

        {sorted.length === 0 ? (
          <div className="marketplace__empty">
            <p className="text-body">No listings match your search.</p>
          </div>
        ) : (
          <div className="order-grid">
            {sorted.map((order) => {
              const riskClass = getRiskClass(order.riskScore);
              return (
                <div key={order.id} className="order-card" onClick={() => navigate(`/order/${order.id}`)}>
                  <div className="order-card__top">
                    <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", flexWrap: "wrap" }}>
                      <span className="order-card__ticker">{order.ticker}</span>
                      <span className={`order-card__type order-card__type--${order.type}`}>
                        {order.type === "primary" ? "Primary" : "Resale"}
                      </span>
                    </div>
                    <span className="order-card__time">{timeAgo(order.listedAt)}</span>
                  </div>

                  <div className="order-card__company-row">
                    <span className="order-card__company">{order.company}</span>
                    <span className="order-card__sector">{order.sector}</span>
                  </div>

                  <p className="order-card__desc">{order.description}</p>

                  <div className="order-card__inspector">
                    <div className={`order-card__risk order-card__risk--${riskClass}`}>
                      <span className="order-card__risk-score">{order.riskScore}</span>
                      <span className="order-card__risk-label">{order.riskTier}</span>
                    </div>
                    <div className={`order-card__verification order-card__verification--${order.verification}`}>
                      {order.verification === "full" ? "\u2713 " : ""}{getVerificationLabel(order.verification)}
                    </div>
                  </div>

                  {order.flags.length > 0 && (
                    <div className="order-card__flags">
                      {order.flags.map((flag, i) => (
                        <span key={i} className="order-card__flag">{flag}</span>
                      ))}
                    </div>
                  )}

                  <div className="order-card__price">
                    {formatSats(order.pricePerShare)}
                    <span className="order-card__per">/ share</span>
                  </div>

                  <div className="order-card__details">
                    <div className="order-card__detail">
                      <span className="order-card__detail-label">Available</span>
                      <span className="order-card__detail-value">{order.sharesAvailable.toLocaleString()}</span>
                    </div>
                    <div className="order-card__detail">
                      <span className="order-card__detail-label">Total</span>
                      <span className="order-card__detail-value">{formatSats(order.pricePerShare * order.sharesAvailable)}</span>
                    </div>
                  </div>

                  <div className="order-card__footer">
                    <span className="order-card__seller text-mono">{order.seller}</span>
                    {role === "individual" || role === "investor" ? (
                      <button className="order-card__action order-card__action--buy">Buy</button>
                    ) : (
                      <span className="order-card__status">Live</span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
