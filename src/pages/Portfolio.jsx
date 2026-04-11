import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

// --- Investor mock data ---
const INVESTOR_HOLDINGS = [
  { asset: "SUPA", company: "Supamoto Inc.", quantity: 50, valuePerShare: 4200, acquiredAt: "2026-04-10" },
  { asset: "DWAI", company: "DataWeave AI", quantity: 200, valuePerShare: 950, acquiredAt: "2026-04-11" },
  { asset: "NXGN", company: "NexGen Robotics", quantity: 30, valuePerShare: 1800, acquiredAt: "2026-04-08" },
];

const INVESTOR_LISTINGS = [
  { id: "inv_001", asset: "SUPA", company: "Supamoto Inc.", quantity: 20, pricePerShare: 4500, status: "live", listedAt: "2026-04-11" },
];

const INVESTOR_TRANSACTIONS = [
  { id: "tx_001", type: "buy", asset: "SUPA", company: "Supamoto Inc.", quantity: 50, total: 210000, counterparty: "0xA3f1...8c2D", date: "2026-04-10T14:35:00Z", txHash: "a1b2c3...7890ab" },
  { id: "tx_002", type: "buy", asset: "DWAI", company: "DataWeave AI", quantity: 200, total: 190000, counterparty: "0x5Fc2...9aB1", date: "2026-04-11T11:25:00Z", txHash: "c3d4e5...bcde01" },
  { id: "tx_003", type: "sell", asset: "NXGN", company: "NexGen Robotics", quantity: 100, total: 180000, counterparty: "0x7B2e...1fA9", date: "2026-04-07T16:00:00Z", txHash: "f6a7b8...456789" },
  { id: "tx_004", type: "buy", asset: "NXGN", company: "NexGen Robotics", quantity: 30, total: 54000, counterparty: "0x3Dd7...4cE8", date: "2026-04-08T10:20:00Z", txHash: "d9e0f1...234567" },
];

// --- Startup mock data ---
const STARTUP_LISTINGS = [
  { id: "st_001", quantity: 500, pricePerShare: 4200, status: "live", listedAt: "2026-04-08" },
  { id: "st_002", quantity: 300, pricePerShare: 4350, status: "pending", listedAt: "2026-04-11" },
];

const STARTUP_STATS = {
  totalShares: 10000,
  sharesSold: 1200,
  totalRaised: 5040000,
};

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

// ==================== INVESTOR PORTFOLIO ====================
function InvestorPortfolio() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("holdings");
  const [listings, setListings] = useState(INVESTOR_LISTINGS);

  const totalValue = INVESTOR_HOLDINGS.reduce((sum, h) => sum + h.quantity * h.valuePerShare, 0);
  const totalAssets = INVESTOR_HOLDINGS.length;
  const activeListingsCount = listings.length;

  const handleCancel = (id) => {
    setListings((prev) => prev.filter((l) => l.id !== id));
  };

  return (
    <>
      <h1 className="heading-lg" style={{ marginBottom: "1.25rem" }}>Portfolio</h1>

      <div className="portfolio__summary">
        <div className="summary-card">
          <div className="summary-card__label">Portfolio value</div>
          <div className="summary-card__value summary-card__value--accent">{formatSats(totalValue)}</div>
        </div>
        <div className="summary-card">
          <div className="summary-card__label">Assets held</div>
          <div className="summary-card__value">{totalAssets}</div>
        </div>
        <div className="summary-card">
          <div className="summary-card__label">Active sell listings</div>
          <div className="summary-card__value">{activeListingsCount}</div>
        </div>
      </div>

      <div className="portfolio__tabs">
        {[
          { id: "holdings", label: "Holdings" },
          { id: "selling", label: "My Sell Orders" },
          { id: "history", label: "Transaction History" },
        ].map((tab) => (
          <button
            key={tab.id}
            className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "holdings" && (
        <div className="fade-in">
          <div className="portfolio__table">
            <div className="portfolio__table-header" style={{ gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 0.6fr" }}>
              <span>Asset</span>
              <span>Quantity</span>
              <span>Value / share</span>
              <span>Total value</span>
              <span>Acquired</span>
              <span></span>
            </div>
            {INVESTOR_HOLDINGS.map((h) => (
              <div key={h.asset} className="portfolio__table-row" style={{ gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 0.6fr" }}>
                <span>
                  <strong className="portfolio__ticker">{h.asset}</strong>
                  <span className="portfolio__company">{h.company}</span>
                </span>
                <span>{h.quantity.toLocaleString()}</span>
                <span>{formatSats(h.valuePerShare)}</span>
                <span style={{ fontWeight: 500 }}>{formatSats(h.quantity * h.valuePerShare)}</span>
                <span className="text-small">{h.acquiredAt}</span>
                <span>
                  <button
                    className="portfolio__sell-btn"
                    onClick={() => navigate("/create-listing")}
                  >
                    Sell
                  </button>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === "selling" && (
        <div className="fade-in">
          {listings.length === 0 ? (
            <div className="portfolio__empty">
              <p className="text-body">You have no active sell orders.</p>
              <button
                className="btn-primary"
                style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "0.75rem" }}
                onClick={() => navigate("/create-listing")}
              >
                + Sell shares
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
            {INVESTOR_TRANSACTIONS.map((tx) => (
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
                  <button className="portfolio__cert-link">View</button>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </>
  );
}

// ==================== STARTUP PORTFOLIO ====================
function StartupPortfolio() {
  const navigate = useNavigate();
  const { profile } = useWallet();
  const [activeTab, setActiveTab] = useState("overview");
  const [listings, setListings] = useState(STARTUP_LISTINGS);

  const companyName = profile?.companyName || "Your Company";
  const ticker = profile?.ticker || "TOKEN";
  const percentSold = Math.round((STARTUP_STATS.sharesSold / STARTUP_STATS.totalShares) * 100);

  const handleCancel = (id) => {
    setListings((prev) => prev.filter((l) => l.id !== id));
  };

  return (
    <>
      <h1 className="heading-lg" style={{ marginBottom: "0.25rem" }}>{companyName}</h1>
      <p className="text-body" style={{ marginBottom: "1.25rem" }}>
        <span className="badge-wallet">{ticker}</span>
        <span className="text-small" style={{ marginLeft: "0.5rem" }}>Fundraise dashboard</span>
      </p>

      <div className="portfolio__summary">
        <div className="summary-card">
          <div className="summary-card__label">Total raised</div>
          <div className="summary-card__value summary-card__value--accent">{formatSats(STARTUP_STATS.totalRaised)}</div>
        </div>
        <div className="summary-card">
          <div className="summary-card__label">Shares sold</div>
          <div className="summary-card__value">{STARTUP_STATS.sharesSold.toLocaleString()} / {STARTUP_STATS.totalShares.toLocaleString()}</div>
        </div>
        <div className="summary-card">
          <div className="summary-card__label">% distributed</div>
          <div className="summary-card__value">{percentSold}%</div>
        </div>
      </div>

      <div className="startup-progress">
        <div className="startup-progress__bar">
          <div className="startup-progress__fill" style={{ width: `${percentSold}%` }} />
        </div>
        <div className="startup-progress__labels">
          <span className="text-small">{percentSold}% distributed</span>
          <span className="text-small">{STARTUP_STATS.totalShares - STARTUP_STATS.sharesSold} shares remaining</span>
        </div>
      </div>

      <div className="portfolio__tabs">
        {[
          { id: "overview", label: "Active Listings" },
          { id: "history", label: "Sale History" },
        ].map((tab) => (
          <button
            key={tab.id}
            className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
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
            <>
              <div className="portfolio__table">
                <div className="portfolio__table-header" style={{ gridTemplateColumns: "1fr 1fr 1fr 1fr 0.6fr" }}>
                  <span>Quantity</span>
                  <span>Price / share</span>
                  <span>Total value</span>
                  <span>Status</span>
                  <span></span>
                </div>
                {listings.map((l) => (
                  <div key={l.id} className="portfolio__table-row" style={{ gridTemplateColumns: "1fr 1fr 1fr 1fr 0.6fr" }}>
                    <span>{l.quantity.toLocaleString()} {ticker}</span>
                    <span>{formatSats(l.pricePerShare)}</span>
                    <span style={{ fontWeight: 500 }}>{formatSats(l.quantity * l.pricePerShare)}</span>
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
              <button
                className="btn-primary"
                style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "1rem" }}
                onClick={() => navigate("/create-listing")}
              >
                + List more shares
              </button>
            </>
          )}
        </div>
      )}

      {activeTab === "history" && (
        <div className="fade-in">
          <div className="portfolio__table">
            <div className="portfolio__table-header" style={{ gridTemplateColumns: "1fr 1fr 1fr 1.5fr 1fr" }}>
              <span>Quantity</span>
              <span>Price / share</span>
              <span>Total</span>
              <span>Buyer</span>
              <span>Date</span>
            </div>
            <div className="portfolio__table-row" style={{ gridTemplateColumns: "1fr 1fr 1fr 1.5fr 1fr" }}>
              <span>500 {ticker}</span>
              <span>{formatSats(4200)}</span>
              <span style={{ fontWeight: 500 }}>{formatSats(2100000)}</span>
              <span className="text-mono" style={{ fontSize: "0.7rem", color: "var(--text-dim)" }}>0xA3f1...8c2D</span>
              <span className="text-small">4/10/2026</span>
            </div>
            <div className="portfolio__table-row" style={{ gridTemplateColumns: "1fr 1fr 1fr 1.5fr 1fr" }}>
              <span>700 {ticker}</span>
              <span>{formatSats(4100)}</span>
              <span style={{ fontWeight: 500 }}>{formatSats(2870000)}</span>
              <span className="text-mono" style={{ fontSize: "0.7rem", color: "var(--text-dim)" }}>0x7B2e...1fA9</span>
              <span className="text-small">4/8/2026</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

// ==================== MAIN PORTFOLIO COMPONENT ====================
export default function Portfolio() {
  const navigate = useNavigate();
  const { wallet, role } = useWallet();

  if (!wallet) {
    navigate("/");
    return null;
  }

  return (
    <div className="app-shell">
      <Navbar />
      <main className="portfolio">
        {role === "startup" ? <StartupPortfolio /> : <InvestorPortfolio />}
      </main>
    </div>
  );
}
