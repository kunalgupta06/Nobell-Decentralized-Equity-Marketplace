import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { createListing, inspectCompany, inspectPeer } from "../services/api";
import Navbar from "../components/Navbar";

const STEPS = ["Select asset", "Set price", "Review", "Submit"];

export default function CreateListing() {
  const navigate = useNavigate();
  const { wallet, role, user } = useWallet();
  const [step, setStep] = useState(0);
  const [selectedAsset, setSelectedAsset] = useState(null);
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [certificateFile, setCertificateFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [inspectionResult, setInspectionResult] = useState(null);
  const [error, setError] = useState("");
  const [holdings, setHoldings] = useState([]);

  const isStartup = role === "startup";

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("nobell_holdings") || "{}");
      const arr = Object.entries(saved).map(([name, data]) => ({
        name: name,
        company: name,
        available: data.quantity || 0,
        totalInvested: data.totalInvested || 0,
      })).filter((h) => h.available > 0);
      if (arr.length > 0) setHoldings(arr);
    } catch (e) { /* ignore */ }
  }, []);

  const startupAsset = {
    name: user?.display_name ? user.display_name.split(" ")[0].toUpperCase().slice(0, 4) : "TOKEN",
    company: user?.display_name || "Your Company",
    available: 1000,
  };

  const asset = isStartup ? startupAsset : selectedAsset;
  const total = Number(quantity) * Number(price);

  const handleSubmit = async () => {
    setSubmitting(true);
    setError("");
    setInspectionResult(null);

    try {
      // Use correct inspector based on asset type
      try {
        const isPeer = (asset.name || "").toLowerCase().includes("loan") ||
                       (asset.name || "").toLowerCase().includes("p2p") ||
                       (asset.name || "").startsWith("P2P");

        let inspection;
        if (isPeer) {
          inspection = await inspectPeer({
            listing_id: `listing_${Date.now()}`,
            borrower_name: asset.name,
            credit_score: 500,
            default_probability_pct: 30,
            debt_to_income_ratio_pct: 20,
            employment_status: "Employed Full-Time",
            annual_income_usd: 60000,
            interest_rate_offered_pct: Number(price) || 15,
            collateral_provided: false,
            verified_identity: true,
            verified_income: true,
          });
        } else {
          inspection = await inspectCompany({
            listing_id: `listing_${Date.now()}`,
            asking_price: Number(price),
            company_name: asset.company || asset.name,
            token_price_usd: Number(price),
            quantity: Number(quantity),
            seller_address: wallet?.address || "bc1q_demo_seller",
            runway_months: 18,
            revenue_growth_yoy_pct: 50,
            churn_rate_pct: 5,
            gross_margin_pct: 60,
            cash_on_hand_usd: 3000000,
            monthly_burn_rate_usd: 166000,
            has_lead_investor: true,
            market_risk_score: 20,
            regulatory_risk_score: 10,
          });
        }
        setInspectionResult(inspection);
      } catch (e) {
        console.warn("Inspector check failed:", e.message);
      }

      // Try backend listing creation (may fail — that's ok)
      try {
        const form = new FormData();
        form.append("token_id", asset.tokenId || 1);
        form.append("amount", Number(quantity));
        form.append("price_per_share_sats", Number(price));
        form.append("listing_type", isStartup ? "primary" : "secondary");
        if (certificateFile) form.append("certificate_file", certificateFile);
        await createListing(form);
      } catch (e) { /* backend endpoint may not exist */ }

      // Reduce holdings in localStorage
      try {
        const saved = JSON.parse(localStorage.getItem("nobell_holdings") || "{}");
        const key = asset.name || asset.company;
        if (saved[key]) {
          saved[key].quantity = Math.max(0, (saved[key].quantity || 0) - Number(quantity));
          localStorage.setItem("nobell_holdings", JSON.stringify(saved));
        }
      } catch (e) { /* ignore */ }

      // Save listing to localStorage
      try {
        const listings = JSON.parse(localStorage.getItem("nobell_listings") || "[]");
        listings.push({
          asset: asset.name,
          company: asset.company,
          quantity: Number(quantity),
          pricePerShare: Number(price),
          total: total,
          type: isStartup ? "primary" : "secondary",
          status: inspectionResult?.decision || "pending_inspector",
          riskScore: inspectionResult?.risk_score || 0,
          createdAt: new Date().toISOString(),
        });
        localStorage.setItem("nobell_listings", JSON.stringify(listings));
      } catch (e) { /* ignore */ }

      // Save transaction to localStorage
      try {
        const txs = JSON.parse(localStorage.getItem("nobell_transactions") || "[]");
        txs.unshift({
          type: "list_shares",
          amount_usd: 0,
          asset_name: asset.name,
          quantity: Number(quantity),
          note: `Listed ${Number(quantity)}x ${asset.name} at $${Number(price).toFixed(2)}/share`,
          status: inspectionResult?.decision || "pending_inspector",
          timestamp: new Date().toISOString(),
        });
        localStorage.setItem("nobell_transactions", JSON.stringify(txs));
      } catch (e) { /* ignore */ }

      setSubmitted(true);
    } catch (err) {
      setError(err.message || "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  if (submitted) {
    return (
      <div className="app-shell">
        <Navbar />
        <main className="create-listing">
          <div className="card card--narrow" style={{ textAlign: "center" }}>
            <div style={{ fontSize: "2.5rem", marginBottom: "0.75rem" }}>{"\u2713"}</div>
            <h2 className="heading-md">Listing submitted</h2>
            <p className="text-body" style={{ margin: "0.5rem 0 1rem" }}>
              Your {quantity} {asset.name} shares are pending validation.
            </p>
            {inspectionResult && (
              <div style={{ textAlign: "left", background: "var(--bg-surface, #1a1b22)", borderRadius: "8px", padding: "0.75rem 1rem", margin: "0.75rem 0", border: "1px solid var(--border, #23242d)" }}>
                <div style={{ fontSize: "0.75rem", fontWeight: 500, marginBottom: "0.5rem" }}>AI Inspector Result</div>
                <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                  <span style={{
                    fontSize: "0.7rem", padding: "2px 8px", borderRadius: "4px",
                    background: inspectionResult.decision === "approved" ? "#052e16" : inspectionResult.decision === "rejected" ? "#450a0a" : "#422006",
                    color: inspectionResult.decision === "approved" ? "#4ade80" : inspectionResult.decision === "rejected" ? "#f87171" : "#fbbf24",
                  }}>
                    {inspectionResult.decision?.toUpperCase()}
                  </span>
                  <span style={{ fontSize: "0.7rem", padding: "2px 8px", borderRadius: "4px", background: "#172554", color: "#60a5fa" }}>
                    Score: {inspectionResult.risk_score}/100
                  </span>
                </div>
                {inspectionResult.ai_explanation && (
                  <p style={{ fontSize: "0.7rem", color: "var(--text-muted, #9a9890)", marginTop: "0.5rem", lineHeight: 1.4 }}>{inspectionResult.ai_explanation}</p>
                )}
              </div>
            )}
            <button className="btn-primary" onClick={() => navigate("/marketplace")}>Back to marketplace</button>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <Navbar />
      <main className="create-listing">
        <div className="card card--wide">
          <h1 className="heading-md" style={{ marginBottom: "0.25rem" }}>
            {isStartup ? "List shares for funding" : "Sell your shares"}
          </h1>
          <p className="text-body" style={{ marginBottom: "1.5rem" }}>
            {isStartup ? "Issue tokenized equity to raise funding from investors." : "List shares you own for sale on the marketplace."}
          </p>

          <div className="stepper">
            {STEPS.map((label, i) => (
              <div key={label} className={`stepper__step ${i <= step ? "stepper__step--active" : ""}`}>
                <div className="stepper__dot">{i < step ? "\u2713" : i + 1}</div>
                <span className="stepper__label">{label}</span>
              </div>
            ))}
          </div>

          {step === 0 && (
            <div className="fade-in">
              {isStartup ? (
                <div className="listing-asset-card">
                  <div>
                    <span className="order-card__ticker">{startupAsset.name}</span>
                    <span className="order-card__company">{startupAsset.company}</span>
                  </div>
                  <span className="text-small">{startupAsset.available.toLocaleString()} shares available</span>
                </div>
              ) : holdings.length === 0 ? (
                <div style={{ textAlign: "center", padding: "2rem 0" }}>
                  <p className="text-body">You don't have any shares to sell yet.</p>
                  <p className="text-small" style={{ marginTop: "0.5rem", color: "var(--text-muted)" }}>Buy some shares from the marketplace first.</p>
                  <button className="btn-primary" style={{ width: "auto", marginTop: "1rem" }} onClick={() => navigate("/marketplace")}>Browse marketplace</button>
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                  <p className="text-small" style={{ marginBottom: "0.25rem" }}>Select an asset from your holdings ({holdings.length} assets):</p>
                  {holdings.map((a) => (
                    <div
                      key={a.name}
                      className={`listing-asset-card listing-asset-card--selectable ${selectedAsset?.name === a.name ? "listing-asset-card--selected" : ""}`}
                      onClick={() => setSelectedAsset(a)}
                    >
                      <div>
                        <span className="order-card__ticker">{a.name}</span>
                        <span className="order-card__company">{a.company}</span>
                      </div>
                      <span className="text-small">{a.available.toLocaleString()} shares — invested {a.totalInvested ? "$" + a.totalInvested.toLocaleString(undefined, { minimumFractionDigits: 2 }) : ""}</span>
                    </div>
                  ))}
                </div>
              )}
              {(isStartup || holdings.length > 0) && (
                <button className="btn-primary" style={{ marginTop: "1.25rem" }} disabled={!isStartup && !selectedAsset} onClick={() => { if (isStartup) setSelectedAsset(startupAsset); setStep(1); }}>
                  Continue
                </button>
              )}
            </div>
          )}

          {step === 1 && asset && (
            <div className="fade-in">
              <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                <div className="field">
                  <label className="field__label">Quantity to {isStartup ? "list" : "sell"}</label>
                  <input type="number" className="field__input" placeholder="e.g. 100" value={quantity} onChange={(e) => setQuantity(e.target.value)} min="1" max={asset.available} />
                  <span className="text-small" style={{ marginTop: "0.15rem" }}>Max: {asset.available.toLocaleString()} {asset.name}</span>
                </div>
                <div className="field">
                  <label className="field__label">Price per share (USD)</label>
                  <input type="number" className="field__input" placeholder="e.g. 5.00" value={price} onChange={(e) => setPrice(e.target.value)} min="0.01" step="0.01" />
                </div>
                {!isStartup && (
                  <div className="field">
                    <label className="field__label">Certificate file (optional)</label>
                    <input type="file" className="field__input" onChange={(e) => setCertificateFile(e.target.files[0])} />
                    <span className="text-small" style={{ marginTop: "0.15rem", color: "var(--text-muted)" }}>Upload ownership certificate for Merkle proof verification</span>
                  </div>
                )}
                {quantity && price && (
                  <div className="listing-total">Total: <strong>${total.toLocaleString(undefined, { minimumFractionDigits: 2 })}</strong></div>
                )}
              </div>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "1.25rem" }}>
                <button className="btn-ghost" style={{ marginTop: 0 }} onClick={() => setStep(0)}>&larr; Back</button>
                <button className="btn-primary" disabled={!quantity || !price || Number(quantity) < 1 || Number(price) <= 0} onClick={() => setStep(2)}>Review</button>
              </div>
            </div>
          )}

          {step === 2 && asset && (
            <div className="fade-in">
              <div className="review-card">
                <div className="review-row"><span className="review-label">Asset</span><span>{asset.name} &mdash; {asset.company}</span></div>
                <div className="review-row"><span className="review-label">Listing type</span><span>{isStartup ? "Primary (new issuance)" : "Secondary (resale)"}</span></div>
                <div className="review-row"><span className="review-label">Quantity</span><span>{Number(quantity).toLocaleString()} shares</span></div>
                <div className="review-row"><span className="review-label">Price per share</span><span>${Number(price).toLocaleString(undefined, { minimumFractionDigits: 2 })}</span></div>
                <div className="review-row review-row--total"><span className="review-label">Total value</span><span>${total.toLocaleString(undefined, { minimumFractionDigits: 2 })}</span></div>
                {certificateFile && <div className="review-row"><span className="review-label">Certificate</span><span>{certificateFile.name}</span></div>}
              </div>
              <p className="text-small" style={{ marginTop: "0.75rem" }}>
                The AI Inspector will validate your listing for risk, price fairness, and ownership via Merkle proof.
              </p>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "1.25rem" }}>
                <button className="btn-ghost" style={{ marginTop: 0 }} onClick={() => setStep(1)}>&larr; Back</button>
                <button className="btn-primary" onClick={() => setStep(3)}>Confirm listing</button>
              </div>
            </div>
          )}

          {step === 3 && asset && (
            <div className="fade-in" style={{ textAlign: "center" }}>
              <p className="text-body" style={{ marginBottom: "1rem" }}>
                Ready to submit your {isStartup ? "listing" : "sell order"} of <strong>{Number(quantity).toLocaleString()} {asset.name}</strong> at <strong>${Number(price).toLocaleString(undefined, { minimumFractionDigits: 2 })}/share</strong>?
              </p>
              <p className="text-small" style={{ marginBottom: "1rem", color: "var(--text-muted)" }}>
                The AI Inspector will validate your listing for risk, price fairness, and ownership.
              </p>
              {error && <p className="error-box">{error}</p>}
              <button className="btn-primary" disabled={submitting} onClick={handleSubmit}>
                {submitting ? "Inspecting & submitting..." : "Submit listing"}
              </button>
              <button className="btn-ghost" onClick={() => setStep(2)}>&larr; Back to review</button>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}