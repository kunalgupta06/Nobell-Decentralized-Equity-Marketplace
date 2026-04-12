import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchPortfolio } from "../services/api";
import Navbar from "../components/Navbar";

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

const INVESTOR_HOLDINGS_MOCK = [
  { asset: "SUPA", company: "Supamoto Inc.", quantity: 50, valuePerShare: 4200, acquiredAt: "2026-04-10" },
  { asset: "DWAI", company: "DataWeave AI", quantity: 200, valuePerShare: 950, acquiredAt: "2026-04-11" },
  { asset: "NXGN", company: "NexGen Robotics", quantity: 30, valuePerShare: 1800, acquiredAt: "2026-04-08" },
];

function InvestorPortfolio() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("holdings");
  const [holdings, setHoldings] = useState(INVESTOR_HOLDINGS_MOCK);
  const [listings, setListings] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchPortfolio()
      .then((data) => {
        if (data?.holdings?.length) {
          setHoldings(data.holdings.map((h) => ({
            asset: h.ticker || h.asset || "???",
            company: h.company || "Unknown",
            quantity: h.quantity || h.balance || 0,
            valuePerShare: h.value_per_share || h.price_per_share_sats || 0,
            acquiredAt: h.acquired_at || "",
          })));
        }
        if (data?.listings) setListings(data.listings);
        if (data?.orders) setOrders(data.orders);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const totalValue = holdings.reduce((sum, h) => sum + h.quantity * h.valuePerShare, 0);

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
          <div className="summary-card__value">{holdings.length}</div>
        </div>
        <div className="summary-card">
          <div className="summary-card__label">Active sell listings</div>
          <div className="summary-card__value">{listings.length}</div>
        </div>
      </div>

      <div className="portfolio__tabs">
        {[{ id: "holdings", label: "Holdings" }, { id: "selling", label: "My Sell Orders" }, { id: "history", label: "Transaction History" }].map((tab) => (
          <button key={tab.id} className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`} onClick={() => setActiveTab(tab.id)}>
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "holdings" && (
        <div className="fade-in">
          {loading ? <p className="text-body">Loading...</p> : (
            <div className="portfolio__table">
              <div className="portfolio__table-header" style={{ gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 0.6fr" }}>
                <span>Asset</span><span>Quantity</span><span>Value / share</span><span>Total value</span><span>Acquired</span><span></span>
              </div>
              {holdings.map((h) => (
                <div key={h.asset} className="portfolio__table-row" style={{ gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 0.6fr" }}>
                  <span><strong className="portfolio__ticker">{h.asset}</strong><span className="portfolio__company">{h.company}</span></span>
                  <span>{h.quantity.toLocaleString()}</span>
                  <span>{formatSats(h.valuePerShare)}</span>
                  <span style={{ fontWeight: 500 }}>{formatSats(h.quantity * h.valuePerShare)}</span>
                  <span className="text-small">{h.acquiredAt}</span>
                  <span><button className="portfolio__sell-btn" onClick={() => navigate("/create-listing")}>Sell</button></span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === "selling" && (
        <div className="fade-in">
          {listings.length === 0 ? (
            <div className="portfolio__empty">
              <p className="text-body">You have no active sell orders.</p>
              <button className="btn-primary" style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "0.75rem" }} onClick={() => navigate("/create-listing")}>+ Sell shares</button>
            </div>
          ) : (
            <div className="portfolio__table">
              <div className="portfolio__table-header portfolio__table-row--listings"><span>Asset</span><span>Quantity</span><span>Price / share</span><span>Status</span></div>
              {listings.map((l, i) => (
                <div key={i} className="portfolio__table-row portfolio__table-row--listings">
                  <span>{l.ticker || l.token_id}</span>
                  <span>{(l.amount || 0).toLocaleString()}</span>
                  <span>{formatSats(l.price_per_share_sats || 0)}</span>
                  <span><span className={`portfolio__status portfolio__status--${l.status}`}>{l.status}</span></span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === "history" && (
        <div className="fade-in">
          {orders.length === 0 ? (
            <div className="portfolio__empty"><p className="text-body">No transactions yet.</p></div>
          ) : (
            <div className="portfolio__table">
              <div className="portfolio__table-header portfolio__table-row--history"><span>Status</span><span>Total</span><span>Lines</span><span>Date</span></div>
              {orders.map((o, i) => (
                <div key={i} className="portfolio__table-row portfolio__table-row--history">
                  <span><span className={`portfolio__status portfolio__status--${o.status}`}>{o.status}</span></span>
                  <span>{formatSats(o.total_sats || 0)}</span>
                  <span>{(o.lines || []).length}</span>
                  <span className="text-small">{o.created_at ? new Date(o.created_at).toLocaleDateString() : ""}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </>
  );
}

function StartupPortfolio() {
  const navigate = useNavigate();
  const { user } = useWallet();
  const [activeTab, setActiveTab] = useState("overview");
  const [listings, setListings] = useState([]);
  const [loading, setLoading] = useState(true);

  const companyName = user?.display_name || "Your Company";

  useEffect(() => {
    fetchPortfolio()
      .then((data) => {
        if (data?.listings) setListings(data.listings);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <>
      <h1 className="heading-lg" style={{ marginBottom: "0.25rem" }}>{companyName}</h1>
      <p className="text-body" style={{ marginBottom: "1.25rem" }}>Fundraise dashboard</p>

      <div className="portfolio__tabs">
        {[{ id: "overview", label: "Active Listings" }, { id: "history", label: "Sale History" }].map((tab) => (
          <button key={tab.id} className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`} onClick={() => setActiveTab(tab.id)}>
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
        <div className="fade-in">
          {loading ? <p className="text-body">Loading...</p> : listings.length === 0 ? (
            <div className="portfolio__empty">
              <p className="text-body">You have no active listings.</p>
              <button className="btn-primary" style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "0.75rem" }} onClick={() => navigate("/create-listing")}>+ List shares</button>
            </div>
          ) : (
            <div className="portfolio__table">
              <div className="portfolio__table-header" style={{ gridTemplateColumns: "1fr 1fr 1fr 1fr" }}><span>Quantity</span><span>Price / share</span><span>Total value</span><span>Status</span></div>
              {listings.map((l, i) => (
                <div key={i} className="portfolio__table-row" style={{ gridTemplateColumns: "1fr 1fr 1fr 1fr" }}>
                  <span>{(l.amount || 0).toLocaleString()}</span>
                  <span>{formatSats(l.price_per_share_sats || 0)}</span>
                  <span style={{ fontWeight: 500 }}>{formatSats((l.amount || 0) * (l.price_per_share_sats || 0))}</span>
                  <span><span className={`portfolio__status portfolio__status--${l.status}`}>{l.status}</span></span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </>
  );
}

export default function Portfolio() {
  const navigate = useNavigate();
  const { wallet, role } = useWallet();

  useEffect(() => {
    if (!wallet) navigate("/");
  }, [wallet, navigate]);

  if (!wallet) return null;

  return (
    <div className="app-shell">
      <Navbar />
      <main className="portfolio">
        {role === "startup" ? <StartupPortfolio /> : <InvestorPortfolio />}
      </main>
    </div>
  );
}
