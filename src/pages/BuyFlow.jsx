import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchListing, fetchStartupDetail, checkout, getQuote, addToCart } from "../services/api";
import Navbar from "../components/Navbar";

const MOCK_ORDERS = [
  { id: "ord_001", company: "Supamoto Inc.", ticker: "SUPA", sector: "InsurTech", description: "AI-powered insurance platform for emerging markets.", sharesAvailable: 150, pricePerShare: 4200, seller: "0xA3f1...8c2D", listedAt: "2026-04-10T14:30:00Z", type: "secondary", riskScore: 81, riskTier: "Low Risk", recommendation: "Strong Buy", verification: "full", aiBrief: "Supamoto AI demonstrates exceptional growth at 92% YoY with a comfortable 19-month runway backed by Sequoia Capital.", priceVerdict: "fair", flags: [], features: { runway: 0.796, revenueGrowth: 0.947, churn: 0.962, grossMargin: 0.801, burnEfficiency: 0.530, leadInvestor: 1.0, fundingEfficiency: 0.614, teamStrength: 0.336, customerConcentration: 0.817, nps: 0.875, marketRisk: 0.820, regulatoryRisk: 0.960 } },
  { id: "ord_002", company: "NexGen Robotics", ticker: "NXGN", sector: "Robotics", description: "Industrial automation and warehouse robotics solutions.", sharesAvailable: 500, pricePerShare: 1800, seller: "0x7B2e...1fA9", listedAt: "2026-04-09T09:15:00Z", type: "primary", riskScore: 67, riskTier: "Medium Risk", recommendation: "Buy", verification: "full", aiBrief: "NexGen Robotics shows solid 45% revenue growth with healthy unit economics.", priceVerdict: "fair", flags: [], features: { runway: 0.583, revenueGrowth: 0.725, churn: 0.938, grossMargin: 0.720, burnEfficiency: 0.450, leadInvestor: 0.8, fundingEfficiency: 0.520, teamStrength: 0.500, customerConcentration: 0.700, nps: 0.780, marketRisk: 0.750, regulatoryRisk: 0.900 } },
];

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

function formatUSD(usd) {
  return "$" + usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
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
  const [pipelineStage, setPipelineStage] = useState(0);
  const [showFullReport, setShowFullReport] = useState(false);
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [checkoutResult, setCheckoutResult] = useState(null);

  useEffect(() => {
    // Try fetching from backend first, fall back to mock
    fetchListing(orderId)
      .then((data) => {
        const l = data.listing || data;
        setOrder({
          id: l._id || l.id || orderId,
          assetId: l.startup_id || l.loan_id || orderId,
          company: l.company_name || l.borrower_name || "Unknown",
          ticker: l.ticker || l.startup_id || "???",
          sector: l.sector || "",
          description: l.description || "",
          sharesAvailable: l.amount || l.available_tokens || 1000,
          pricePerShare: l.price_per_share_sats || l.token_price_usd || 0,
          priceUSD: l.token_price_usd || 0,
          seller: l.seller_wallet ? l.seller_wallet.slice(0, 6) + "..." + l.seller_wallet.slice(-4) : "Issuer",
          listedAt: l.created_at || "",
          type: l.listing_type || "primary",
          riskScore: l.risk_score?.score || l.composite_risk_score || 0,
          riskTier: l.risk_score?.rationale || l.risk_tier || "",
          recommendation: l.investment_recommendation || "",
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
        else {
          // Create order from orderId (for STP-XXX style IDs)
          setOrder({
            id: orderId,
            assetId: orderId,
            company: orderId,
            ticker: orderId,
            sector: "",
            description: "",
            sharesAvailable: 1000,
            pricePerShare: 0,
            priceUSD: 10,
            seller: "Issuer",
            listedAt: "",
            type: "primary",
            riskScore: 0,
            riskTier: "",
            recommendation: "",
            verification: "none",
            aiBrief: "",
            priceVerdict: "fair",
            flags: [],
            features: {},
          });
        }
      })
      .finally(() => setLoading(false));
  }, [orderId]);

  // Animate pipeline stages during checkout
  useEffect(() => {
    if (step !== "processing" || !checkoutResult) return;

    const processed = checkoutResult.processed?.[0];
    if (!processed?.pipeline_stages) {
      setStep("success");
      return;
    }

    const stages = processed.pipeline_stages;
    const interval = setInterval(() => {
      setPipelineStage((prev) => {
        if (prev >= stages.length - 1) {
          clearInterval(interval);
          setTimeout(() => setStep("success"), 800);
          return stages.length - 1;
        }
        return prev + 1;
      });
    }, 600);

    return () => clearInterval(interval);
  }, [step, checkoutResult]);

  const handleCheckout = async () => {
    setError("");
    setStep("processing");
    setPipelineStage(0);

    try {
      const buyerWallet = wallet?.address || "bc1q_demo_buyer";
      const assetId = order.assetId || order.id;

      // Call AI Inspector's checkout directly — submarine swap pipeline
      const result = await checkout(buyerWallet, [
        { asset_id: assetId, quantity },
      ]);

      setCheckoutResult(result);

      if (result.status === "failed" && (!result.processed || result.processed.length === 0)) {
        setError(result.message || "Transaction was blocked by the inspector");
        setStep("detail");
      }
      // If successful, the useEffect above animates through pipeline stages → success
    } catch (err) {
      setError(err.message || "Checkout failed. Make sure the AI Inspector is running on port 8000.");
      setStep("detail");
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

  const total = quantity * (order.pricePerShare || order.priceUSD || 0);
  const riskClass = getRiskClass(order.riskScore);

  return (
    <div className="app-shell">
      <Navbar />
      <main className="buy-flow">

        {/* ── STEP 1: Detail view ──────────────────────────────── */}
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
              <div><div className="buy-flow__label">Price per share</div><div className="buy-flow__price">{order.priceUSD ? formatUSD(order.priceUSD) : formatSats(order.pricePerShare)}</div></div>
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
              <div className="buy-flow__total-box"><div className="buy-flow__label">Total cost</div><div className="buy-flow__total-value">{order.priceUSD ? formatUSD(total) : formatSats(total)}</div></div>
            </div>
            {error && <p className="error-box">{error}</p>}
            <button className="btn-primary" style={{ marginTop: "1.25rem" }} onClick={handleCheckout}>
              Pay with Lightning ⚡
            </button>
          </div>
        )}

        {/* ── STEP 2: Processing — show pipeline stages ─────── */}
        {step === "processing" && (
          <div className="card card--wide fade-in" style={{ textAlign: "center" }}>
            <div className="buy-flow__spinner" />
            <h2 className="heading-md" style={{ marginTop: "1.25rem" }}>Submarine Swap in Progress</h2>
            <p className="text-body" style={{ margin: "0.5rem 0 1.5rem" }}>Processing atomic Lightning ↔ Taproot settlement...</p>

            {checkoutResult?.processed?.[0]?.pipeline_stages ? (
              <div style={{ textAlign: "left", maxWidth: "500px", margin: "0 auto" }}>
                {checkoutResult.processed[0].pipeline_stages.map((stage, i) => {
                  const isActive = i <= pipelineStage;
                  const isCurrent = i === pipelineStage;
                  return (
                    <div key={i} style={{
                      display: "flex", alignItems: "flex-start", gap: "0.75rem",
                      padding: "0.5rem 0", opacity: isActive ? 1 : 0.3,
                      transition: "opacity 0.3s ease",
                    }}>
                      <div style={{
                        width: "28px", height: "28px", borderRadius: "50%",
                        display: "flex", alignItems: "center", justifyContent: "center",
                        fontSize: "0.75rem", fontWeight: 600, flexShrink: 0,
                        background: isActive ? (stage.status === "failed" ? "#450a0a" : "#052e16") : "#1a1b22",
                        color: isActive ? (stage.status === "failed" ? "#f87171" : "#4ade80") : "#5f5e58",
                        border: isCurrent ? "2px solid #22c55e" : "none",
                      }}>
                        {isActive ? "✓" : i + 1}
                      </div>
                      <div>
                        <div style={{ fontSize: "0.8rem", fontWeight: 500, color: isActive ? "#e8e6df" : "#5f5e58" }}>
                          {stage.stage.replace(/_/g, " ")}
                        </div>
                        {isActive && (
                          <div style={{ fontSize: "0.7rem", color: "#9a9890", marginTop: "2px" }}>
                            {stage.message}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="buy-flow__confirmations">
                {[1, 2, 3].map((n) => (
                  <div key={n} className={`buy-flow__conf-block ${pipelineStage >= n ? "buy-flow__conf-block--done" : ""}`}>
                    <div className="buy-flow__conf-num">{n}</div>
                    <div className="buy-flow__conf-label">{pipelineStage >= n ? "Confirmed" : "Pending..."}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ── STEP 3: Success — show certificate ──────────── */}
        {step === "success" && (
          <div className="card card--wide fade-in" style={{ textAlign: "center" }}>
            <div className="buy-flow__success-icon">{"\u2713"}</div>
            <h2 className="heading-md">Shares acquired!</h2>
            <p className="text-body" style={{ margin: "0.5rem 0" }}>
              You've purchased {quantity} shares via Lightning submarine swap.
            </p>

            {checkoutResult?.summary && (
              <div style={{ display: "flex", gap: "1rem", justifyContent: "center", margin: "1rem 0", flexWrap: "wrap" }}>
                <div style={{ background: "#0f1014", padding: "0.75rem 1rem", borderRadius: "8px", border: "1px solid #23242d" }}>
                  <div style={{ fontSize: "0.65rem", color: "#5f5e58", textTransform: "uppercase" }}>Total</div>
                  <div style={{ fontSize: "1.2rem", fontWeight: 600 }}>{formatUSD(checkoutResult.summary.total_usd)}</div>
                  <div style={{ fontSize: "0.7rem", color: "#9a9890" }}>{checkoutResult.summary.total_sats?.toLocaleString()} sats</div>
                </div>
                <div style={{ background: "#0f1014", padding: "0.75rem 1rem", borderRadius: "8px", border: "1px solid #23242d" }}>
                  <div style={{ fontSize: "0.65rem", color: "#5f5e58", textTransform: "uppercase" }}>Settlement</div>
                  <div style={{ fontSize: "1.2rem", fontWeight: 600 }}>{checkoutResult.summary.avg_settlement_ms}ms</div>
                  <div style={{ fontSize: "0.7rem", color: "#9a9890" }}>Lightning speed</div>
                </div>
                <div style={{ background: "#0f1014", padding: "0.75rem 1rem", borderRadius: "8px", border: "1px solid #23242d" }}>
                  <div style={{ fontSize: "0.65rem", color: "#5f5e58", textTransform: "uppercase" }}>Items</div>
                  <div style={{ fontSize: "1.2rem", fontWeight: 600, color: "#22c55e" }}>{checkoutResult.summary.settled} settled</div>
                  {checkoutResult.summary.rejected > 0 && <div style={{ fontSize: "0.7rem", color: "#f87171" }}>{checkoutResult.summary.rejected} rejected</div>}
                </div>
              </div>
            )}

            {/* Certificate */}
            {checkoutResult?.certificates?.[0] && (
              <div className="buy-flow__certificate">
                <div className="buy-flow__cert-header">
                  <span className="buy-flow__cert-title">Submarine Swap Certificate</span>
                  <span className="buy-flow__cert-badge">Atomic ⚡</span>
                </div>
                <div className="review-row"><span className="review-label">Certificate</span><span style={{ fontSize: "0.7rem", fontFamily: "monospace" }}>{checkoutResult.certificates[0].certificate_id}</span></div>
                <div className="review-row"><span className="review-label">Asset</span><span>{checkoutResult.certificates[0].asset?.name} — {checkoutResult.certificates[0].asset?.quantity} shares</span></div>
                <div className="review-row"><span className="review-label">Total</span><span>{formatUSD(checkoutResult.certificates[0].asset?.total_usd || 0)}</span></div>
                <div className="review-row"><span className="review-label">HTLC</span><span style={{ fontSize: "0.65rem", fontFamily: "monospace", color: "#22c55e" }}>{checkoutResult.certificates[0].htlc?.htlc_id || "verified"}</span></div>
                <div className="review-row"><span className="review-label">Payment Hash</span><span style={{ fontSize: "0.6rem", fontFamily: "monospace", color: "#9a9890" }}>{(checkoutResult.certificates[0].lightning?.payment_hash || "").slice(0, 24)}...</span></div>
                <div className="review-row"><span className="review-label">Taproot TX</span><span style={{ fontSize: "0.6rem", fontFamily: "monospace", color: "#9a9890" }}>{(checkoutResult.certificates[0].taproot?.tx_hash || "").slice(0, 24)}...</span></div>
                <div className="review-row"><span className="review-label">Settlement</span><span>{checkoutResult.certificates[0].lightning?.settlement_time_ms}ms, {checkoutResult.certificates[0].lightning?.num_hops} hops</span></div>
                {checkoutResult.certificates[0].htlc?.atomic_guarantee && (
                  <div style={{ fontSize: "0.65rem", color: "#9a9890", marginTop: "0.5rem", lineHeight: 1.4, background: "#0a0a0a", padding: "0.5rem", borderRadius: "4px" }}>
                    {checkoutResult.certificates[0].htlc.atomic_guarantee}
                  </div>
                )}
              </div>
            )}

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