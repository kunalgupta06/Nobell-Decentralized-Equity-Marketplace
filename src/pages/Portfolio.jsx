import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchWallet, fetchWalletHistory, depositWallet } from "../services/api";
import Navbar from "../components/Navbar";

function formatUSD(usd) {
  return "$" + Number(usd || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function Portfolio() {
  const navigate = useNavigate();
  const { wallet, role } = useWallet();
  const [activeTab, setActiveTab] = useState("holdings");
  const [walletData, setWalletData] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [holdings, setHoldings] = useState([]);
  const [listings, setListings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [depositing, setDepositing] = useState(false);
  const [depositAmount, setDepositAmount] = useState("");
  const [activeWalletAddr, setActiveWalletAddr] = useState("");

  const walletAddress = wallet?.address || "bc1q_demo_buyer";

  useEffect(() => {
    if (!wallet) { navigate("/"); return; }
    setLoading(true);

    const load = async () => {
      // 1. Load holdings from localStorage (saved by checkout)
      // 1. Load holdings from localStorage (saved by checkout)
      try {
        const saved = JSON.parse(localStorage.getItem("nobell_holdings") || "{}");
        const arr = Object.entries(saved).map(([name, data]) => ({
          asset: name,
          company: name,
          quantity: data.quantity || 0,
          totalInvested: data.totalInvested || 0,
        })).filter((h) => h.quantity > 0);
        if (arr.length > 0) setHoldings(arr);
      } catch (e) { /* ignore */ }

      // 2. Load sell listings from localStorage
      try {
        const saved = JSON.parse(localStorage.getItem("nobell_listings") || "[]");
        if (saved.length > 0) setListings(saved);
      } catch (e) { /* ignore */ }

      // 3. Load transactions from localStorage

      // 3. Load sell listings from localStorage
      try {
        const saved = JSON.parse(localStorage.getItem("nobell_listings") || "[]");
        if (saved.length > 0) setListings(saved);
      } catch (e) { /* ignore */ }

      // 4. Try wallet balance from backend (port 8001)
      const addrs = [
        walletAddress.toLowerCase(),
        "bc1q_kunal_investor",
        "bc1q_demo_buyer",
        "bc1q_bob_investor_demo",
        "bc1q_alice_founder_demo",
      ];

      for (const addr of addrs) {
        try {
          const w = await fetchWallet(addr);
          if (w && (w.balance_usd > 0 || w.total_spent_usd > 0 || w.transaction_count > 0)) {
            setWalletData(w);
            setActiveWalletAddr(addr);
            break;
          }
        } catch (e) { /* try next address */ }
      }

      // 5. Try wallet transaction history from backend
      for (const addr of addrs) {
        try {
          const h = await fetchWalletHistory(addr);
          if (h?.transactions?.length > 0) {
            // Merge backend transactions with localStorage transactions
            const localTxs = JSON.parse(localStorage.getItem("nobell_transactions") || "[]");
            const all = [...h.transactions, ...localTxs];
            // Deduplicate by timestamp + note
            const unique = all.filter((tx, i, arr) =>
              arr.findIndex((t) => t.timestamp === tx.timestamp && t.note === tx.note) === i
            );
            setTransactions(unique.sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp)));

            // Also build holdings from purchase transactions
            const holdingsMap = {};
            for (const tx of h.transactions) {
              if (tx.type === "purchase" && tx.asset_name) {
                if (!holdingsMap[tx.asset_name]) {
                  holdingsMap[tx.asset_name] = { asset: tx.asset_name, company: tx.asset_name, quantity: 0, totalInvested: 0 };
                }
                holdingsMap[tx.asset_name].quantity += tx.quantity || 0;
                holdingsMap[tx.asset_name].totalInvested += Math.abs(tx.amount_usd || 0);
              }
            }
            const backendHoldings = Object.values(holdingsMap).filter((h) => h.quantity > 0);
            if (backendHoldings.length > 0) {
              // Merge with localStorage holdings
              const localHoldings = JSON.parse(localStorage.getItem("nobell_holdings") || "{}");
              for (const bh of backendHoldings) {
                if (!localHoldings[bh.asset]) {
                  localHoldings[bh.asset] = { quantity: 0, totalInvested: 0 };
                }
                // Use the max of both sources
                localHoldings[bh.asset].quantity = Math.max(localHoldings[bh.asset].quantity, bh.quantity);
                localHoldings[bh.asset].totalInvested = Math.max(localHoldings[bh.asset].totalInvested, bh.totalInvested);
              }
              const merged = Object.entries(localHoldings).map(([name, data]) => ({
                asset: name, company: name, quantity: data.quantity || 0, totalInvested: data.totalInvested || 0,
              })).filter((h) => h.quantity > 0);
              if (merged.length > 0) setHoldings(merged);
            }

            if (!activeWalletAddr) setActiveWalletAddr(addr);
            break;
          }
        } catch (e) { /* try next address */ }
      }

      setLoading(false);
    };

    load();
  }, [wallet]);

  const handleDeposit = async () => {
    const amount = parseFloat(depositAmount);
    if (!amount || amount <= 0) return;
    setDepositing(true);
    try {
      const addr = activeWalletAddr || "bc1q_demo_buyer";
      const result = await depositWallet(addr, amount);
      if (result) {
        setWalletData((prev) => ({
          ...prev,
          balance_usd: result.balance_usd || (prev?.balance_usd || 0) + amount,
          total_deposited_usd: (prev?.total_deposited_usd || 0) + amount,
        }));
        setTransactions((prev) => [{
          type: "deposit",
          amount_usd: amount,
          note: `Deposited ${formatUSD(amount)}`,
          status: "completed",
          timestamp: new Date().toISOString(),
        }, ...prev]);
        setDepositAmount("");
      }
    } catch (e) {
      alert("Deposit failed: " + e.message);
    } finally {
      setDepositing(false);
    }
  };

  if (!wallet) return null;

  const totalBalance = walletData?.balance_usd || 0;
  const totalSpent = walletData?.total_spent_usd || 0;
  const totalReceived = walletData?.total_received_usd || 0;

  return (
    <div className="app-shell">
      <Navbar />
      <main className="portfolio">
        <h1 className="heading-lg" style={{ marginBottom: "1.25rem" }}>Portfolio</h1>

        {/* Summary cards */}
        <div className="portfolio__summary">
          <div className="summary-card">
            <div className="summary-card__label">Wallet Balance</div>
            <div className="summary-card__value summary-card__value--accent">{formatUSD(totalBalance)}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Total Spent</div>
            <div className="summary-card__value">{formatUSD(totalSpent)}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Total Received</div>
            <div className="summary-card__value">{formatUSD(totalReceived)}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Assets Held</div>
            <div className="summary-card__value">{holdings.length}</div>
          </div>
        </div>

        {/* Quick deposit */}
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap" }}>
          <input
            type="number"
            placeholder="Amount USD"
            value={depositAmount}
            onChange={(e) => setDepositAmount(e.target.value)}
            style={{
              background: "var(--bg-surface, #1a1b22)", border: "1px solid var(--border, #23242d)",
              borderRadius: "6px", padding: "0.5rem 0.75rem", color: "var(--text, #e8e6df)",
              fontSize: "0.85rem", width: "140px",
            }}
          />
          <button
            className="btn-primary"
            style={{ width: "auto", padding: "0.5rem 1rem", fontSize: "0.85rem" }}
            disabled={depositing || !depositAmount}
            onClick={handleDeposit}
          >
            {depositing ? "Depositing..." : "Deposit USD"}
          </button>
          {activeWalletAddr && (
            <span style={{ fontSize: "0.7rem", color: "var(--text-muted, #5f5e58)", fontFamily: "monospace" }}>
              Wallet: {activeWalletAddr.slice(0, 20)}...
            </span>
          )}
        </div>

        {/* Tabs */}
        <div className="portfolio__tabs">
          {[
            { id: "holdings", label: `Holdings (${holdings.length})` },
            { id: "history", label: `Transactions (${transactions.length})` },
            { id: "selling", label: `Sell Orders (${listings.length})` },
          ].map((tab) => (
            <button key={tab.id} className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`} onClick={() => setActiveTab(tab.id)}>
              {tab.label}
            </button>
          ))}
        </div>

        {/* Holdings */}
        {activeTab === "holdings" && (
          <div className="fade-in">
            {loading ? <p className="text-body">Loading...</p> : holdings.length === 0 ? (
              <div className="portfolio__empty">
                <p className="text-body">No holdings yet. Buy some shares to get started!</p>
                <button className="btn-primary" style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "0.75rem" }} onClick={() => navigate("/marketplace")}>
                  Browse marketplace
                </button>
              </div>
            ) : (
              <div className="portfolio__table">
                <div className="portfolio__table-header" style={{ gridTemplateColumns: "2fr 1fr 1fr 1fr 0.6fr" }}>
                  <span>Asset</span><span>Quantity</span><span>Total Invested</span><span>Avg Price</span><span></span>
                </div>
                {holdings.map((h) => (
                  <div key={h.asset} className="portfolio__table-row" style={{ gridTemplateColumns: "2fr 1fr 1fr 1fr 0.6fr" }}>
                    <span>
                      <strong className="portfolio__ticker">{h.asset}</strong>
                    </span>
                    <span>{h.quantity.toLocaleString()}</span>
                    <span>{formatUSD(h.totalInvested)}</span>
                    <span>{h.quantity > 0 ? formatUSD(h.totalInvested / h.quantity) : "$0.00"}</span>
                    <span>
                      <button className="portfolio__sell-btn" onClick={() => navigate("/create-listing")}>Sell</button>
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Transaction History */}
        {activeTab === "history" && (
          <div className="fade-in">
            {transactions.length === 0 ? (
              <div className="portfolio__empty"><p className="text-body">No transactions yet. Deposit USD to get started.</p></div>
            ) : (
              <div className="portfolio__table">
                <div className="portfolio__table-header" style={{ gridTemplateColumns: "0.8fr 1.8fr 1fr 0.8fr 1fr" }}>
                  <span>Type</span><span>Details</span><span>Amount</span><span>Status</span><span>Date</span>
                </div>
                {transactions.map((tx, i) => {
                  const typeColors = {
                    deposit: { bg: "#052e16", color: "#4ade80" },
                    purchase: { bg: "#172554", color: "#60a5fa" },
                    sale_credit: { bg: "#422006", color: "#fbbf24" },
                    withdrawal: { bg: "#450a0a", color: "#f87171" },
                  };
                  const tc = typeColors[tx.type] || { bg: "#1f2024", color: "#9a9890" };
                  const amt = tx.amount_usd || 0;

                  return (
                    <div key={i} className="portfolio__table-row" style={{ gridTemplateColumns: "0.8fr 1.8fr 1fr 0.8fr 1fr" }}>
                      <span>
                        <span style={{ fontSize: "0.7rem", fontWeight: 500, padding: "2px 6px", borderRadius: "4px", background: tc.bg, color: tc.color }}>
                          {tx.type}
                        </span>
                      </span>
                      <span className="text-small" style={{ color: "var(--text-muted)" }}>
                        {tx.note || tx.asset_name || ""}
                      </span>
                      <span style={{ fontWeight: 500, color: amt >= 0 ? "#4ade80" : "#f87171" }}>
                        {amt >= 0 ? "+" : ""}{formatUSD(amt)}
                      </span>
                      <span>
                        <span style={{
                          fontSize: "0.65rem", padding: "2px 6px", borderRadius: "4px",
                          background: tx.status === "completed" ? "#052e16" : "#422006",
                          color: tx.status === "completed" ? "#4ade80" : "#fbbf24",
                        }}>
                          {tx.status || "completed"}
                        </span>
                      </span>
                      <span className="text-small">
                        {tx.timestamp ? new Date(tx.timestamp).toLocaleDateString() + " " + new Date(tx.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Sell Orders */}
        {activeTab === "selling" && (
          <div className="fade-in">
            {listings.length === 0 ? (
              <div className="portfolio__empty">
                <p className="text-body">No active sell orders.</p>
                <button className="btn-primary" style={{ width: "auto", padding: "0.65rem 1.25rem", marginTop: "0.75rem" }} onClick={() => navigate("/create-listing")}>
                  + Sell shares
                </button>
              </div>
            ) : (
              <div className="portfolio__table">
                <div className="portfolio__table-header" style={{ gridTemplateColumns: "1.5fr 1fr 1fr 1fr 1fr" }}>
                  <span>Asset</span><span>Quantity</span><span>Price</span><span>Status</span><span>Date</span>
                </div>
                {listings.map((l, i) => (
                  <div key={i} className="portfolio__table-row" style={{ gridTemplateColumns: "1.5fr 1fr 1fr 1fr 1fr" }}>
                    <span><strong>{l.asset || l.ticker}</strong></span>
                    <span>{(l.quantity || l.amount || 0).toLocaleString()}</span>
                    <span>{formatUSD(l.pricePerShare || l.price_per_share_sats || 0)}</span>
                    <span>
                      <span style={{
                        fontSize: "0.65rem", padding: "2px 6px", borderRadius: "4px",
                        background: l.status === "approved" ? "#052e16" : l.status === "rejected" ? "#450a0a" : "#422006",
                        color: l.status === "approved" ? "#4ade80" : l.status === "rejected" ? "#f87171" : "#fbbf24",
                      }}>
                        {l.status || "pending"}
                      </span>
                    </span>
                    <span className="text-small">{l.createdAt ? new Date(l.createdAt).toLocaleDateString() : ""}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}