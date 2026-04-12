import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchListing, addToCart, checkout, fetchOrder } from "../services/api";
import Navbar from "../components/Navbar";

const MOCK_ORDERS = [
  { id: "ord_001", company: "Supamoto Inc.", ticker: "SUPA", sector: "InsurTech", description: "AI-powered insurance platform for emerging markets.", sharesAvailable: 150, pricePerShare: 4200, seller: "0xA3f1...8c2D", listedAt: "2026-04-10T14:30:00Z", type: "secondary", riskScore: 81, riskTier: "Low Risk", recommendation: "Strong Buy", verification: "full", aiBrief: "Supamoto AI demonstrates exceptional growth at 92% YoY with a comfortable 19-month runway backed by Sequoia Capital.", priceVerdict: "fair", flags: [], features: { runway: 0.796, revenueGrowth: 0.947, churn: 0.962, grossMargin: 0.801, burnEfficiency: 0.530, leadInvestor: 1.0, fundingEfficiency: 0.614, teamStrength: 0.336, customerConcentration: 0.817, nps: 0.875, marketRisk: 0.820, regulatoryRisk: 0.960 } },
  { id: "ord_002", company: "NexGen Robotics", ticker: "NXGN", sector: "Robotics", description: "Industrial automation and warehouse robotics solutions.", sharesAvailable: 500, pricePerShare: 1800, seller: "0x7B2e...1fA9", listedAt: "2026-04-09T09:15:00Z", type: "primary", riskScore: 67, riskTier: "Medium Risk", recommendation: "Buy", verification: "full", aiBrief: "NexGen Robotics shows solid 45% revenue growth with healthy unit economics.", priceVerdict: "fair", flags: [], features: { runway: 0.583, revenueGrowth: 0.725, churn: 0.938, grossMargin: 0.720, burnEfficiency: 0.450, leadInvestor: 0.8, fundingEfficiency: 0.520, teamStrength: 0.500, customerConcentration: 0.700, nps: 0.780, marketRisk: 0.750, regulatoryRisk: 0.900 } },
  { id: "ord_003", company: "SolarMint Energy", ticker: "SLRM", sector: "Clean Energy", description: "Decentralized solar energy trading and tokenization.", sharesAvailable: 75, pricePerShare: 12500, seller: "0xC9d4...3e7B", listedAt: "2026-04-11T08:00:00Z", type: "primary", riskScore: 52, riskTier: "Medium-High", recommendation: "Hold", verification: "certificate_only", aiBrief: "SolarMint Energy operates in a promising sector but faces headwinds.", priceVerdict: "elevated_but_acceptable", flags: ["Elevated price (+56%)"], features: { runway: 0.333, revenueGrowth: 0.575, churn: 0.720, grossMargin: 0.550, burnEfficiency: 0.300, leadInvestor: 0.5, fundingEfficiency: 0.400, teamStrength: 0.450, customerConcentration: 0.600, nps: 0.650, marketRisk: 0.700, regulatoryRisk: 0.850 } },
  { id: "ord_004", company: "Supamoto Inc.", ticker: "SUPA", sector: "InsurTech", description: "AI-powered insurance platform for emerging markets.", sharesAvailable: 300, pricePerShare: 4350, seller: "0xE1a8...6d0F", listedAt: "2026-04-08T16:45:00Z", type: "secondary", riskScore: 81, riskTier: "Low Risk", recommendation: "Strong Buy", verification: "full", aiBrief: "Strong product-market fit in the InsurTech space.", priceVerdict: "elevated_but_acceptable", flags: ["Price slightly elevated (+4%)"], features: { runway: 0.796, revenueGrowth: 0.947, churn: 0.962, grossMargin: 0.801, burnEfficiency: 0.530, leadInvestor: 1.0, fundingEfficiency: 0.614, teamStrength: 0.336, customerConcentration: 0.817, nps: 0.875, marketRisk: 0.820, regulatoryRisk: 0.960 } },
  { id: "ord_005", company: "DataWeave AI", ticker: "DWAI", sector: "AI / Machine Learning", description: "Enterprise data pipeline automation powered by LLMs.", sharesAvailable: 1000, pricePerShare: 950, seller: "0x5Fc2...9aB1", listedAt: "2026-04-11T11:20:00Z", type: "primary", riskScore: 74, riskTier: "Medium Risk", recommendation: "Buy", verification: "full", aiBrief: "DataWeave AI leverages LLM technology for enterprise data pipelines with impressive 68% growth.", priceVerdict: "fair", flags: [], features: { runway: 0.667, revenueGrowth: 0.840, churn: 0.945, grossMargin: 0.750, burnEfficiency: 0.500, leadInvestor: 0.9, fundingEfficiency: 0.580, teamStrength: 0.600, customerConcentration: 0.750, nps: 0.840, marketRisk: 0.780, regulatoryRisk: 0.920 } },
  { id: "ord_006", company: "NexGen Robotics", ticker: "NXGN", sector: "Robotics", description: "Industrial automation and warehouse robotics solutions.", sharesAvailable: 200, pricePerShare: 1750, seller: "0x3Dd7...4cE8", listedAt: "2026-04-07T13:00:00Z", type: "secondary", riskScore: 67, riskTier: "Medium Risk", recommendation: "Buy", verification: "merkle_only", aiBrief: "Solid 45% revenue growth with healthy unit economics.", priceVerdict: "fair", flags: [], features: { runway: 0.583, revenueGrowth: 0.725, churn: 0.938, grossMargin: 0.720, burnEfficiency: 0.450, leadInvestor: 0.8, fundingEfficiency: 0.520, teamStrength: 0.500, customerConcentration: 0.700, nps: 0.780, marketRisk: 0.750, regulatoryRisk: 0.900 } },
];

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

function getRiskClass(score) { return score >= 75 ? "low" : score >= 60 ? "medium" : score >= 45 ? "medium-high" : "high"; }
function getVerificationLabel(v) { return v === "full" ? "Fully verified" : v === "certificate_only" ? "Certificate only" : v === "merkle_only" ? "On-chain only" : "Unverified"; }
function getPriceVerdictLabel(v) { return v === "fair" ? "Fair price" : v === "elevated_but_acceptable" ? "Elevated but acceptable" : v === "overpriced" ? "Overpriced" : "Unknown"; }

const FEATURE_LABELS = {
  runway: { label: "Runway", weight: "18%" }, revenueGrowth: { label: "Revenue Growth", weight: "15%" }, churn: { label: "Churn Rate", weight: "12%" }, grossMargin: { label: "Gross Margin", weight: "10%" }, burnEfficiency: { label: "Burn Efficiency", weight: "10%" }, leadInvestor: { label: "Lead Investor", weight: "8%" }, fundingEfficiency: { label: "Funding Efficiency", weight: "7%" }, teamStrength: { label: "Team Strength", weight: "5%" }, customerConcentration: { label: "Customer Concentration", weight: "5%" }, nps: { label: "NPS", weight: "5%" }, marketRisk: { label: "Market Risk", weight: "3%" }, regulatoryRisk: { label: "Regulatory Risk", weight: "2%" },
};

export default function BuyFlow() {
  const { orderId } = useParams();
  const navigate = useNavigate();
  const { wallet } = useWallet();
  const [quantity, setQuantity] = useState(1);
  const [step, setStep] = useState("detail");
  const [confirmations, setConfirmations] = useState(0);
  const [showFullReport, setShowFullReport] = useState(false);
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [checkoutOrder, setCheckoutOrder] = useState(null);

  useEffect(() => {
    fetchListing(orderId)
      .then((data) => {
        const l = data.listing || data;
        setOrder({
          id: l._id || l.id || orderId,
          company: l.company_name || "Unknown",
          ticker: l.ticker || "???",
          sector: l.sector || "",
          description: l.description || "",
          sharesAvailable: l.amount || 0,
          pricePerShare: l.price_per_share_sats || 0,
          seller: l.seller_wallet ? l.seller_wallet.slice(0, 6) + "..." + l.seller_wallet.slice(-4) : "?",
          listedAt: l.created_at || "",
          type: l.listing_type || "primary",
          riskScore: l.risk_score?.score ?? 0,
          riskTier: l.risk_score?.rationale ?? "",
          recommendation: "",
          verification: l.merkle_root ? "full" : l.certificate_ipfs_uri ? "certificate_only" : "none",
          aiBrief: "",
          priceVerdict: "fair",
          flags: [],
          features: {},
        });
      })
      .catch(() => {
        const mock = MOCK_ORDERS.find((o) => o.id === orderId);
        if (mock) setOrder(mock);
      })
      .finally(() => setLoading(false));
  }, [orderId]);

  useEffect(() => {
    if (step !== "waiting") return;
    const interval = setInterval(() => {
      setConfirmations((prev) => {
        if (prev >= 3) { clearInterval(interval); setStep("success"); return 3; }
        return prev + 1;
      });
    }, 1500);
    return () => clearInterval(interval);
  }, [step]);

  const handleCheckout = async () => {
    setError("");
    try {
      await addToCart(order.id, quantity);
      const result = await checkout();
      setCheckoutOrder(result.order || result);
      setStep("waiting");
      setConfirmations(0);
    } catch (err) {
      setError(err.message || "Checkout failed");
    }
  };

  if (loading) return <div className="app-shell"><Navbar /><main className="buy-flow"><p className="text-body">Loading...</p></main></div>;

  if (!order) return (
    <div className="app-shell"><Navbar /><main className="buy-flow">
      <div className="card card--narrow" style={{ textAlign: "center" }}>
        <h2 className="heading-md">Order not found</h2>
        <p className="text-body" style={{ margin: "0.5rem 0 1.5rem" }}>This listing may have been filled or cancelled.</p>
        <button className="btn-primary" onClick={() => navigate("/marketplace")}>Back to marketplace</button>
      </div>
    </main></div>
  );

  const total = quantity * order.pricePerShare;
  const riskClass = getRiskClass(order.riskScore);

  return (
    <div className="app-shell">
      <Navbar />
      <main className="buy-flow">
        {step === "detail" && (
          <div className="card card--wide fade-in">
            <button className="buy-flow__back" onClick={() => navigate("/marketplace")}>&larr; Back to marketplace</button>
            <div className="buy-flow__header">
              <div>
                <span className="order-card__ticker" style={{ fontSize: "1.1rem" }}>{order.ticker}</span>
                <span className="order-card__company" style={{ fontSize: "0.95rem" }}>{order.company}</span>
                <span className={`order-card__type order-card__type--${order.type}`} style={{ marginLeft: "0.5rem" }}>
                  {order.type === "primary" ? "Primary" : "Resale"}
                </span>
              </div>
              <span className="order-card__sector">{order.sector}</span>
            </div>
            <p className="text-body" style={{ marginBottom: "1rem" }}>{order.description}</p>

            {order.riskScore > 0 && (
              <div className="inspector-summary">
                <div className="inspector-summary__header">
                  <span className="inspector-summary__title">AI Inspector Report</span>
                  <div className={`order-card__risk order-card__risk--${riskClass}`}>
                    <span className="order-card__risk-score">{order.riskScore}</span>
                    <span className="order-card__risk-label">{order.recommendation || order.riskTier}</span>
                  </div>
                </div>
                {order.aiBrief && <p className="inspector-summary__brief">{order.aiBrief}</p>}
                <div className="inspector-summary__meta">
                  <div className="inspector-summary__item">
                    <span className="inspector-summary__item-label">Verification</span>
                    <span className={`order-card__verification order-card__verification--${order.verification}`}>
                      {order.verification === "full" ? "\u2713 " : ""}{getVerificationLabel(order.verification)}
                    </span>
                  </div>
                  <div className="inspector-summary__item">
                    <span className="inspector-summary__item-label">Price assessment</span>
                    <span className={`inspector-summary__verdict inspector-summary__verdict--${order.priceVerdict}`}>{getPriceVerdictLabel(order.priceVerdict)}</span>
                  </div>
                </div>
                {order.flags?.length > 0 && (
                  <div className="order-card__flags" style={{ marginTop: "0.75rem" }}>
                    {order.flags.map((flag, i) => (<span key={i} className="order-card__flag">{flag}</span>))}
                  </div>
                )}
                {order.features && Object.keys(order.features).length > 0 && (
                  <>
                    <button className="inspector-summary__toggle" onClick={() => setShowFullReport(!showFullReport)}>
                      {showFullReport ? "Hide detailed breakdown" : "View detailed breakdown"}
                    </button>
                    {showFullReport && (
                      <div className="inspector-features fade-in">
                        {Object.entries(order.features).map(([key, value]) => {
                          const info = FEATURE_LABELS[key] || { label: key, weight: "" };
                          const percent = Math.round(value * 100);
                          return (
                            <div key={key} className="inspector-feature">
                              <div className="inspector-feature__header"><span className="inspector-feature__name">{info.label}</span><span className="inspector-feature__weight">{info.weight}</span></div>
                              <div className="inspector-feature__bar"><div className={`inspector-feature__fill inspector-feature__fill--${percent >= 70 ? "good" : percent >= 40 ? "mid" : "low"}`} style={{ width: `${percent}%` }} /></div>
                              <span className="inspector-feature__score">{percent}%</span>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </>
                )}
              </div>
            )}

            <div className="divider" />
            <div className="buy-flow__price-row">
              <div><div className="buy-flow__label">Price per share</div><div className="buy-flow__price">{formatSats(order.pricePerShare)}</div></div>
              <div><div className="buy-flow__label">Available</div><div className="buy-flow__price">{order.sharesAvailable.toLocaleString()}</div></div>
              <div><div className="buy-flow__label">Seller</div><div className="text-mono" style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>{order.seller}</div></div>
            </div>
            <div className="divider" />
            <div className="buy-flow__qty-section">
              <div className="field">
                <label className="field__label">Shares to buy</label>
                <div className="buy-flow__qty-row">
                  <button className="buy-flow__qty-btn" onClick={() => setQuantity(Math.max(1, quantity - 1))}>-</button>
                  <input type="number" className="field__input buy-flow__qty-input" value={quantity} onChange={(e) => setQuantity(Math.max(1, Math.min(order.sharesAvailable, Number(e.target.value) || 1)))} min="1" max={order.sharesAvailable} />
                  <button className="buy-flow__qty-btn" onClick={() => setQuantity(Math.min(order.sharesAvailable, quantity + 1))}>+</button>
                </div>
              </div>
              <div className="buy-flow__total-box"><div className="buy-flow__label">Total cost</div><div className="buy-flow__total-value">{formatSats(total)}</div></div>
            </div>
            {error && <p className="error-box">{error}</p>}
            <button className="btn-primary" style={{ marginTop: "1.25rem" }} onClick={handleCheckout}>
              Proceed to payment
            </button>
          </div>
        )}

        {step === "waiting" && (
          <div className="card card--narrow fade-in" style={{ textAlign: "center" }}>
            <div className="buy-flow__spinner" />
            <h2 className="heading-md" style={{ marginTop: "1.25rem" }}>Waiting for confirmation</h2>
            <p className="text-body" style={{ margin: "0.5rem 0 1.5rem" }}>Processing Lightning payment...</p>
            <div className="buy-flow__confirmations">
              {[1, 2, 3].map((n) => (
                <div key={n} className={`buy-flow__conf-block ${confirmations >= n ? "buy-flow__conf-block--done" : ""}`}>
                  <div className="buy-flow__conf-num">{n}</div>
                  <div className="buy-flow__conf-label">{confirmations >= n ? "Confirmed" : confirmations === n - 1 ? "Pending..." : "Waiting"}</div>
                </div>
              ))}
            </div>
            <p className="text-small" style={{ marginTop: "1.25rem" }}>{confirmations}/3 confirmations</p>
          </div>
        )}

        {step === "success" && (
          <div className="card card--wide fade-in" style={{ textAlign: "center" }}>
            <div className="buy-flow__success-icon">{"\u2713"}</div>
            <h2 className="heading-md">Shares acquired!</h2>
            <p className="text-body" style={{ margin: "0.5rem 0 1.5rem" }}>You've purchased {quantity} {order.ticker} shares from {order.company}.</p>
            <div className="buy-flow__certificate">
              <div className="buy-flow__cert-header"><span className="buy-flow__cert-title">Transfer certificate</span><span className="buy-flow__cert-badge">On-chain</span></div>
              <div className="review-row"><span className="review-label">Asset</span><span>{order.ticker} &mdash; {order.company}</span></div>
              <div className="review-row"><span className="review-label">Quantity</span><span>{quantity} shares</span></div>
              <div className="review-row"><span className="review-label">Price paid</span><span>{formatSats(total)}</span></div>
              <div className="review-row"><span className="review-label">Seller</span><span className="text-mono" style={{ fontSize: "0.75rem" }}>{order.seller}</span></div>
              <div className="review-row"><span className="review-label">Buyer</span><span className="text-mono" style={{ fontSize: "0.75rem" }}>{wallet ? wallet.address.slice(0, 6) + "..." + wallet.address.slice(-4) : "\u2014"}</span></div>
            </div>
            <div style={{ display: "flex", gap: "0.5rem", marginTop: "1.25rem" }}>
              <button className="btn-ghost" style={{ marginTop: 0 }} onClick={() => navigate("/portfolio")}>View portfolio</button>
              <button className="btn-primary" onClick={() => navigate("/marketplace")}>Back to marketplace</button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
