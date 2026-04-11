import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

// Mock data — includes both primary (company) and secondary (investor resale) listings
const MOCK_ORDERS = [
  {
    id: "ord_001",
    company: "Supamoto Inc.",
    ticker: "SUPA",
    sharesAvailable: 150,
    pricePerShare: 4200,
    seller: "0xA3f1...8c2D",
    listedAt: "2026-04-10T14:30:00Z",
    type: "secondary",
    status: "live",
  },
  {
    id: "ord_002",
    company: "NexGen Robotics",
    ticker: "NXGN",
    sharesAvailable: 500,
    pricePerShare: 1800,
    seller: "0x7B2e...1fA9",
    listedAt: "2026-04-09T09:15:00Z",
    type: "primary",
    status: "live",
  },
  {
    id: "ord_003",
    company: "SolarMint Energy",
    ticker: "SLRM",
    sharesAvailable: 75,
    pricePerShare: 12500,
    seller: "0xC9d4...3e7B",
    listedAt: "2026-04-11T08:00:00Z",
    type: "primary",
    status: "live",
  },
  {
    id: "ord_004",
    company: "Supamoto Inc.",
    ticker: "SUPA",
    sharesAvailable: 300,
    pricePerShare: 4350,
    seller: "0xE1a8...6d0F",
    listedAt: "2026-04-08T16:45:00Z",
    type: "secondary",
    status: "live",
  },
  {
    id: "ord_005",
    company: "DataWeave AI",
    ticker: "DWAI",
    sharesAvailable: 1000,
    pricePerShare: 950,
    seller: "0x5Fc2...9aB1",
    listedAt: "2026-04-11T11:20:00Z",
    type: "primary",
    status: "live",
  },
  {
    id: "ord_006",
    company: "NexGen Robotics",
    ticker: "NXGN",
    sharesAvailable: 200,
    pricePerShare: 1750,
    seller: "0x3Dd7...4cE8",
    listedAt: "2026-04-07T13:00:00Z",
    type: "secondary",
    status: "live",
  },
];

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
  const days = Math.floor(hours / 24);
  return days + "d ago";
}

export default function Marketplace() {
  const navigate = useNavigate();
  const { role } = useWallet();
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("recent");
  const [filterType, setFilterType] = useState("all");
  const [viewMode, setViewMode] = useState("grid");

  let filtered = MOCK_ORDERS.filter(
    (o) =>
      o.company.toLowerCase().includes(search.toLowerCase()) ||
      o.ticker.toLowerCase().includes(search.toLowerCase())
  );

  if (filterType !== "all") {
    filtered = filtered.filter((o) => o.type === filterType);
  }

  const sorted = [...filtered].sort((a, b) => {
    if (sortBy === "price-low") return a.pricePerShare - b.pricePerShare;
    if (sortBy === "price-high") return b.pricePerShare - a.pricePerShare;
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
              {sorted.length} active listing{sorted.length !== 1 ? "s" : ""}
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
              placeholder="Search by company or ticker..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="marketplace__controls-right">
            <select
              className="sort-select"
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
            >
              <option value="all">All listings</option>
              <option value="primary">Primary (from company)</option>
              <option value="secondary">Secondary (resale)</option>
            </select>

            <select
              className="sort-select"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
            >
              <option value="recent">Recently listed</option>
              <option value="price-low">Price: low to high</option>
              <option value="price-high">Price: high to low</option>
            </select>

            <div className="view-toggle">
              <button
                className={`view-toggle__btn ${viewMode === "grid" ? "view-toggle__btn--active" : ""}`}
                onClick={() => setViewMode("grid")}
                title="Grid view"
              >
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                  <rect x="1" y="1" width="5" height="5" rx="1" stroke="currentColor" strokeWidth="1.2" />
                  <rect x="8" y="1" width="5" height="5" rx="1" stroke="currentColor" strokeWidth="1.2" />
                  <rect x="1" y="8" width="5" height="5" rx="1" stroke="currentColor" strokeWidth="1.2" />
                  <rect x="8" y="8" width="5" height="5" rx="1" stroke="currentColor" strokeWidth="1.2" />
                </svg>
              </button>
              <button
                className={`view-toggle__btn ${viewMode === "list" ? "view-toggle__btn--active" : ""}`}
                onClick={() => setViewMode("list")}
                title="List view"
              >
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                  <path d="M1 3H13M1 7H13M1 11H13" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
                </svg>
              </button>
            </div>
          </div>
        </div>

        {sorted.length === 0 ? (
          <div className="marketplace__empty">
            <p className="text-body">No listings match your search.</p>
          </div>
        ) : viewMode === "grid" ? (
          <div className="order-grid">
            {sorted.map((order) => (
              <div
                key={order.id}
                className="order-card"
                onClick={() => navigate(`/order/${order.id}`)}
              >
                <div className="order-card__top">
                  <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
                    <span className="order-card__ticker">{order.ticker}</span>
                    <span className="order-card__company">{order.company}</span>
                    <span className={`order-card__type order-card__type--${order.type}`}>
                      {order.type === "primary" ? "Primary" : "Resale"}
                    </span>
                  </div>
                  <span className="order-card__time">{timeAgo(order.listedAt)}</span>
                </div>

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
                  {role === "investor" ? (
                    <button className="order-card__action order-card__action--buy">Buy</button>
                  ) : (
                    <span className="order-card__status">Live</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="order-list">
            <div className="order-list__header" style={{ gridTemplateColumns: "2fr 0.7fr 1fr 1fr 1fr 0.75fr 0.6fr" }}>
              <span>Company</span>
              <span>Type</span>
              <span>Price / share</span>
              <span>Available</span>
              <span>Total value</span>
              <span>Listed</span>
              <span></span>
            </div>
            {sorted.map((order) => (
              <div
                key={order.id}
                className="order-list__row"
                style={{ gridTemplateColumns: "2fr 0.7fr 1fr 1fr 1fr 0.75fr 0.6fr" }}
                onClick={() => navigate(`/order/${order.id}`)}
              >
                <span>
                  <strong className="order-list__ticker">{order.ticker}</strong>
                  <span className="order-list__company">{order.company}</span>
                </span>
                <span>
                  <span className={`order-card__type order-card__type--${order.type}`}>
                    {order.type === "primary" ? "Primary" : "Resale"}
                  </span>
                </span>
                <span>{formatSats(order.pricePerShare)}</span>
                <span>{order.sharesAvailable.toLocaleString()}</span>
                <span>{formatSats(order.pricePerShare * order.sharesAvailable)}</span>
                <span className="text-small">{timeAgo(order.listedAt)}</span>
                <span>
                  {role === "investor" ? (
                    <button className="order-card__action order-card__action--buy">Buy</button>
                  ) : (
                    <span className="order-card__status">Live</span>
                  )}
                </span>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
