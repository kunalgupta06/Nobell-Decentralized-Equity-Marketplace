import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchStartups, fetchPeers, fetchPlatformStats } from "../services/api";
import Navbar from "../components/Navbar";

function formatUSD(usd) {
  return "$" + Number(usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function getRiskClass(score) {
  if (score >= 75) return "low";
  if (score >= 60) return "medium";
  if (score >= 45) return "medium-high";
  return "high";
}

export default function Marketplace() {
  const navigate = useNavigate();
  const { role } = useWallet();
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("recent");
  const [filterType, setFilterType] = useState("all");
  const [orders, setOrders] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    Promise.all([
      fetchStartups().catch(() => null),
      fetchPeers().catch(() => null),
      fetchPlatformStats().catch(() => null),
    ]).then(([startupsData, peersData, statsData]) => {
      if (cancelled) return;

      const allOrders = [];

      // Map startups — response: { startups: [...], total, limit, offset }
      if (startupsData?.startups) {
        for (const s of startupsData.startups) {
          allOrders.push({
            id: s.startup_id,
            assetId: s.startup_id,
            company: s.company_name,
            ticker: s.startup_id,
            sector: s.sector || "",
            sharesAvailable: 1000,
            priceUSD: s.token_price_usd || 0,
            location: `${s.hq_city || ""}, ${s.hq_country || ""}`,
            fundingStage: s.funding_stage || "",
            revenueGrowth: s.revenue_growth_yoy_pct || 0,
            runwayMonths: s.runway_months || 0,
            valuation: s.current_valuation_usd || 0,
            type: "startup",
            riskScore: s.ai_risk_score || 0,
            riskTier: s.ai_risk_tier || "",
            recommendation: s.ai_recommendation || "",
            flagsCount: s.flags_count || 0,
            criticalFlags: s.critical_flags || 0,
          });
        }
      }

      // Map peers — response: { peers: [...], total, limit, offset }
      if (peersData?.peers) {
        for (const p of peersData.peers) {
          allOrders.push({
            id: p.loan_id,
            assetId: p.loan_id,
            company: p.borrower_name,
            ticker: p.loan_id,
            sector: "P2P Lending",
            sharesAvailable: 100,
            priceUSD: (p.loan_amount_requested_usd || 0) / 100,
            location: `${p.hq_city || ""}, ${p.hq_country || ""}`,
            fundingStage: p.employment_status || "",
            revenueGrowth: 0,
            runwayMonths: 0,
            valuation: 0,
            loanAmount: p.loan_amount_requested_usd || 0,
            interestRate: p.interest_rate_offered_pct || 0,
            creditScore: p.credit_score || 0,
            defaultProb: p.default_probability_pct || 0,
            loanPurpose: p.loan_purpose || "",
            type: "peer",
            riskScore: p.ai_risk_score || 0,
            riskTier: p.ai_risk_grade || "",
            recommendation: p.ai_recommendation || "",
            flagsCount: p.flags_count || 0,
            criticalFlags: p.critical_flags || 0,
          });
        }
      }

      setOrders(allOrders);
      if (statsData) setStats(statsData);
    }).finally(() => {
      if (!cancelled) setLoading(false);
    });

    return () => { cancelled = true; };
  }, []);

  // Filter
  let filtered = orders.filter((o) =>
    o.company.toLowerCase().includes(search.toLowerCase()) ||
    o.ticker.toLowerCase().includes(search.toLowerCase()) ||
    o.sector.toLowerCase().includes(search.toLowerCase())
  );

  if (filterType === "startups") filtered = filtered.filter((o) => o.type === "startup");
  if (filterType === "peers") filtered = filtered.filter((o) => o.type === "peer");

  // Sort
  const sorted = [...filtered].sort((a, b) => {
    if (sortBy === "price-low") return a.priceUSD - b.priceUSD;
    if (sortBy === "price-high") return b.priceUSD - a.priceUSD;
    if (sortBy === "risk-low") return b.riskScore - a.riskScore;
    if (sortBy === "risk-high") return a.riskScore - b.riskScore;
    return b.riskScore - a.riskScore; // default: best score first
  });

  return (
    <div className="app-shell">
      <Navbar />
      <main className="marketplace">
        <div className="marketplace__header">
          <div>
            <h1 className="heading-lg">Marketplace</h1>
            <p className="text-body" style={{ marginTop: "0.25rem" }}>
              {loading ? "Loading..." : `${sorted.length} active listings`}
            </p>
          </div>
          <button className="btn-primary" style={{ width: "auto", padding: "0.65rem 1.25rem" }} onClick={() => navigate("/create-listing")}>
            {role === "startup" ? "+ List shares" : "+ Sell shares"}
          </button>
        </div>

        {/* Stats bar */}
        {stats && (
          <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1rem", flexWrap: "wrap" }}>
            <div style={{ background: "var(--bg-surface, #1a1b22)", padding: "0.5rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border, #23242d)", fontSize: "0.75rem" }}>
              <span style={{ color: "var(--text-muted, #5f5e58)" }}>Avg Score: </span>
              <span style={{ fontWeight: 600 }}>{stats.avg_risk_score}/100</span>
            </div>
            <div style={{ background: "var(--bg-surface, #1a1b22)", padding: "0.5rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border, #23242d)", fontSize: "0.75rem" }}>
              <span style={{ color: "var(--text-muted, #5f5e58)" }}>Companies: </span>
              <span style={{ fontWeight: 600 }}>{stats.company_listings}</span>
            </div>
            <div style={{ background: "var(--bg-surface, #1a1b22)", padding: "0.5rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border, #23242d)", fontSize: "0.75rem" }}>
              <span style={{ color: "var(--text-muted, #5f5e58)" }}>P2P: </span>
              <span style={{ fontWeight: 600 }}>{stats.peer_listings}</span>
            </div>
            <div style={{ background: "var(--bg-surface, #1a1b22)", padding: "0.5rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border, #23242d)", fontSize: "0.75rem" }}>
              <span style={{ color: "var(--text-muted, #5f5e58)" }}>Auto-approvable: </span>
              <span style={{ fontWeight: 600, color: "#4ade80" }}>{stats.auto_approve_eligible}</span>
            </div>
            <div style={{ background: "var(--bg-surface, #1a1b22)", padding: "0.5rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border, #23242d)", fontSize: "0.75rem" }}>
              <span style={{ color: "var(--text-muted, #5f5e58)" }}>High Risk: </span>
              <span style={{ fontWeight: 600, color: "#f87171" }}>{stats.high_risk_count}</span>
            </div>
          </div>
        )}

        {/* Controls */}
        <div className="marketplace__controls">
          <div className="search-box">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" style={{ flexShrink: 0 }}>
              <circle cx="7" cy="7" r="5.5" stroke="currentColor" strokeWidth="1.2" />
              <path d="M11 11L14 14" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
            </svg>
            <input type="text" className="search-box__input" placeholder="Search company, ticker, or sector..." value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <div className="marketplace__controls-right">
            <select className="sort-select" value={filterType} onChange={(e) => setFilterType(e.target.value)}>
              <option value="all">All ({orders.length})</option>
              <option value="startups">Startups ({orders.filter((o) => o.type === "startup").length})</option>
              <option value="peers">P2P Lending ({orders.filter((o) => o.type === "peer").length})</option>
            </select>
            <select className="sort-select" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="recent">Best score first</option>
              <option value="price-low">Price: low → high</option>
              <option value="price-high">Price: high → low</option>
              <option value="risk-low">Lowest risk first</option>
              <option value="risk-high">Highest risk first</option>
            </select>
          </div>
        </div>

        {/* Listing grid */}
        {sorted.length === 0 ? (
          <div className="marketplace__empty">
            <p className="text-body">{loading ? "Loading listings from AI Inspector..." : "No listings match your search."}</p>
          </div>
        ) : (
          <div className="order-grid">
            {sorted.map((order) => {
              const riskClass = getRiskClass(order.riskScore);
              const isStartup = order.type === "startup";

              return (
                <div key={order.id} className="order-card" onClick={() => navigate(`/order/${order.assetId}`)}>
                  {/* Header */}
                  <div className="order-card__top">
                    <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", flexWrap: "wrap" }}>
                      <span className="order-card__ticker">{order.ticker}</span>
                      <span className={`order-card__type order-card__type--${isStartup ? "primary" : "secondary"}`}>
                        {isStartup ? "Startup" : "P2P"}
                      </span>
                    </div>
                    {isStartup && order.fundingStage && (
                      <span style={{ fontSize: "0.65rem", color: "var(--text-muted, #5f5e58)", background: "var(--bg-surface, #1a1b22)", padding: "1px 6px", borderRadius: "3px" }}>
                        {order.fundingStage}
                      </span>
                    )}
                  </div>

                  {/* Company name + sector */}
                  <div className="order-card__company-row">
                    <span className="order-card__company">{order.company}</span>
                    <span className="order-card__sector">{order.sector}</span>
                  </div>

                  {/* Recommendation badge */}
                  {order.recommendation && (
                    <div style={{ marginBottom: "0.5rem" }}>
                      <span style={{
                        fontSize: "0.7rem", fontWeight: 500, padding: "2px 8px", borderRadius: "4px",
                        background: order.riskScore >= 60 ? "#052e16" : order.riskScore >= 45 ? "#422006" : "#450a0a",
                        color: order.riskScore >= 60 ? "#4ade80" : order.riskScore >= 45 ? "#fbbf24" : "#f87171",
                      }}>
                        {order.recommendation}
                      </span>
                      {order.criticalFlags > 0 && (
                        <span style={{ fontSize: "0.65rem", color: "#f87171", marginLeft: "0.35rem" }}>
                          ⚠ {order.criticalFlags} critical
                        </span>
                      )}
                    </div>
                  )}

                  {/* Key metrics */}
                  {isStartup ? (
                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.5rem", flexWrap: "wrap" }}>
                      {order.revenueGrowth !== 0 && (
                        <span style={{ fontSize: "0.65rem", color: order.revenueGrowth >= 0 ? "#4ade80" : "#f87171" }}>
                          Growth: {order.revenueGrowth >= 0 ? "+" : ""}{order.revenueGrowth.toFixed(1)}%
                        </span>
                      )}
                      {order.runwayMonths > 0 && (
                        <span style={{ fontSize: "0.65rem", color: order.runwayMonths >= 12 ? "#9a9890" : order.runwayMonths >= 6 ? "#fbbf24" : "#f87171" }}>
                          Runway: {order.runwayMonths.toFixed(1)}mo
                        </span>
                      )}
                    </div>
                  ) : (
                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.5rem", flexWrap: "wrap" }}>
                      <span style={{ fontSize: "0.65rem", color: "var(--text-muted, #9a9890)" }}>
                        Credit: {order.creditScore}
                      </span>
                      <span style={{ fontSize: "0.65rem", color: order.defaultProb < 30 ? "#4ade80" : order.defaultProb < 60 ? "#fbbf24" : "#f87171" }}>
                        Default: {order.defaultProb?.toFixed(1)}%
                      </span>
                      {order.loanPurpose && (
                        <span style={{ fontSize: "0.65rem", color: "var(--text-muted, #9a9890)" }}>
                          {order.loanPurpose}
                        </span>
                      )}
                    </div>
                  )}

                  {/* Risk score */}
                  <div className="order-card__inspector">
                    <div className={`order-card__risk order-card__risk--${riskClass}`}>
                      <span className="order-card__risk-score">{order.riskScore}</span>
                      <span className="order-card__risk-label">{order.riskTier}</span>
                    </div>
                  </div>

                  {/* Price */}
                  <div className="order-card__price">
                    {formatUSD(order.priceUSD)}
                    <span className="order-card__per">/ {isStartup ? "share" : "token"}</span>
                  </div>

                  {/* Details */}
                  <div className="order-card__details">
                    <div className="order-card__detail">
                      <span className="order-card__detail-label">{isStartup ? "Available" : "Tokens"}</span>
                      <span className="order-card__detail-value">{order.sharesAvailable.toLocaleString()}</span>
                    </div>
                    <div className="order-card__detail">
                      <span className="order-card__detail-label">Location</span>
                      <span className="order-card__detail-value">{order.location}</span>
                    </div>
                  </div>

                  {/* Footer */}
                  <div className="order-card__footer">
                    <span className="order-card__seller text-mono">{order.assetId}</span>
                    <button className="order-card__action order-card__action--buy" onClick={(e) => { e.stopPropagation(); navigate(`/order/${order.assetId}`); }}>
                      Buy ⚡
                    </button>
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