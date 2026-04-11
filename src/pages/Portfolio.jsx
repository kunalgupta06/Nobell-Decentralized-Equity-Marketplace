import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

// Mock portfolio data — replace with API calls
const MOCK_HOLDINGS = [
  { asset: "SUPA", company: "Supamoto Inc.", quantity: 50, valuePerShare: 4200, acquiredAt: "2026-04-10" },
  { asset: "DWAI", company: "DataWeave AI", quantity: 200, valuePerShare: 950, acquiredAt: "2026-04-11" },
  { asset: "NXGN", company: "NexGen Robotics", quantity: 30, valuePerShare: 1800, acquiredAt: "2026-04-08" },
];

const MOCK_ACTIVE_LISTINGS = [
  { id: "my_001", asset: "SUPA", company: "Supamoto Inc.", quantity: 100, pricePerShare: 4500, status: "live", listedAt: "2026-04-09" },
  { id: "my_002", asset: "DWAI", company: "DataWeave AI", quantity: 50, pricePerShare: 1000, status: "pending", listedAt: "2026-04-11" },
];

const MOCK_TRANSACTIONS = [
  { id: "tx_001", type: "buy", asset: "SUPA", company: "Supamoto Inc.", quantity: 50, total: 210000, counterparty: "0xA3f1...8c2D", date: "2026-04-10T14:35:00Z", txHash: "a1b2c3...7890ab" },
  { id: "tx_002", type: "buy", asset: "DWAI", company: "DataWeave AI", quantity: 200, total: 190000, counterparty: "0x5Fc2...9aB1", date: "2026-04-11T11:25:00Z", txHash: "c3d4e5...bcde01" },
  { id: "tx_003", type: "sell", asset: "NXGN", company: "NexGen Robotics", quantity: 100, total: 180000, counterparty: "0x7B2e...1fA9", date: "2026-04-07T16:00:00Z", txHash: "f6a7b8...456789" },
  { id: "tx_004", type: "buy", asset: "NXGN", company: "NexGen Robotics", quantity: 30, total: 54000, counterparty: "0x3Dd7...4cE8", date: "2026-04-08T10:20:00Z", txHash: "d9e0f1...234567" },
];

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

export default function Portfolio() {
  const navigate = useNavigate();
  const { wallet, role } = useWallet();
  const [activeTab, setActiveTab] = useState("holdings");
  const [listings, setListings] = useState(MOCK_ACTIVE_LISTINGS);

  if (!wallet) {
    navigate("/");
    return null;
  }

  const totalValue = MOCK_HOLDINGS.reduce((sum, h) => sum + h.quantity * h.valuePerShare, 0);
  const totalAssets = MOCK_HOLDINGS.length;
  const activeListingsCount = listings.filter((l) => l.status === "live" || l.status === "pending").length;

  const handleCancel = (listingId) => {
    // TODO: DELETE /orders/:id
    setListings((prev) => prev.filter((l) => l.id !== listingId));
  };

  const tabs = [
    { id: "holdings", label: "Holdings" },
    ...(role === "startup" ? [{ id: "listings", label: "My Listings" }] : []),
    { id: "history", label: "Transaction History" },
  ];

  return (
    <div className="app-shell">
      <Navbar />

      <main className="portfolio">
        <h1 className="heading-lg" style={{ marginBottom: "1.25rem" }}>Portfolio</h1>

        {/* Summary cards */}
        <div className="portfolio__summary">
          <div className="summary-card">
            <div className="summary-card__label">Total portfolio value</div>
            <div className="summary-card__value summary-card__value--accent">{formatSats(totalValue)}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Assets held</div>
            <div className="summary-card__value">{totalAssets}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Active listings</div>
            <div className="summary-card__value">{activeListingsCount}</div>
          </div>
        </div>

        {/* Tabs */}
        <div className="portfolio__tabs">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Holdings tab */}
        {activeTab === "holdings" && (
          <div className="fade-in">
            <div className="portfolio__table">
              <div className="portfolio__table-header portfolio__table-row--holdings">
                <span>Asset</span>
                <span>Quantity</span>
                <span>Value / share</span>
                <span>Total value</span>
                <span>Acquired</span>
              </div>
              {MOCK_HOLDINGS.map((h) => (
                <div key={h.asset} className="portfolio__table-row portfolio__table-row--holdings">
                  <span>
                    <strong className="portfolio__ticker">{h.asset}</strong>
                    <span className="portfolio__company">{h.company}</span>
                  </span>
                  <span>{h.quantity.toLocaleString()}</span>
                  <span>{formatSats(h.valuePerShare)}</span>
                  <span style={{ fontWeight: 500 }}>{formatSats(h.quantity * h.valuePerShare)}</span>
                  <span className="text-small">{h.acquiredAt}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* My Listings tab (startup only) */}
        {activeTab === "listings" && (
          <div className="fade-in">
            {listings.length === 0 ? (
              <div className="portfolio__empty">
                <p className="text-body">You have no active listings.</p>
                <button
                  className="btn-primary"
                  style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "0.75rem" }}
                  onClick={() => navigate("/create-listing")}
                >
                  + List shares
                </button>
              </div>
            ) : (
              <div className="portfolio__table">
                <div className="portfolio__table-header portfolio__table-row--listings">
                  <span>Asset</span>
                  <span>Quantity</span>
                  <span>Price / share</span>
                  <span>Total</span>
                  <span>Status</span>
                  <span></span>
                </div>
                {listings.map((l) => (
                  <div key={l.id} className="portfolio__table-row portfolio__table-row--listings">
                    <span>
                      <strong className="portfolio__ticker">{l.asset}</strong>
                      <span className="portfolio__company">{l.company}</span>
                    </span>
                    <span>{l.quantity.toLocaleString()}</span>
                    <span>{formatSats(l.pricePerShare)}</span>
                    <span>{formatSats(l.quantity * l.pricePerShare)}</span>
                    <span>
                      <span className={`portfolio__status portfolio__status--${l.status}`}>
                        {l.status === "live" ? "Live" : "Pending"}
                      </span>
                    </span>
                    <span>
                      <button className="portfolio__cancel-btn" onClick={() => handleCancel(l.id)}>
                        Cancel
                      </button>
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Transaction History tab */}
        {activeTab === "history" && (
          <div className="fade-in">
            <div className="portfolio__table">
              <div className="portfolio__table-header portfolio__table-row--history">
                <span>Type</span>
                <span>Asset</span>
                <span>Quantity</span>
                <span>Total</span>
                <span>Counterparty</span>
                <span>Date</span>
                <span>Certificate</span>
              </div>
              {MOCK_TRANSACTIONS.map((tx) => (
                <div key={tx.id} className="portfolio__table-row portfolio__table-row--history">
                  <span>
                    <span className={`portfolio__tx-type portfolio__tx-type--${tx.type}`}>
                      {tx.type === "buy" ? "Buy" : "Sell"}
                    </span>
                  </span>
                  <span>
                    <strong className="portfolio__ticker">{tx.asset}</strong>
                    <span className="portfolio__company">{tx.company}</span>
                  </span>
                  <span>{tx.quantity.toLocaleString()}</span>
                  <span>{formatSats(tx.total)}</span>
                  <span className="text-mono" style={{ fontSize: "0.7rem", color: "var(--text-dim)" }}>{tx.counterparty}</span>
                  <span className="text-small">{new Date(tx.date).toLocaleDateString()}</span>
                  <span>
                    <button className="portfolio__cert-link">
                      View
                    </button>
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
