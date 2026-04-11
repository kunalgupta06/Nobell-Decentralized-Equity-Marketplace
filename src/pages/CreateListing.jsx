import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

const STEPS = ["Select asset", "Set price", "Review", "Submit"];

// Mock investor holdings — in production comes from wallet/API
const INVESTOR_ASSETS = [
  { name: "SUPA", company: "Supamoto Inc.", available: 50 },
  { name: "DWAI", company: "DataWeave AI", available: 200 },
  { name: "NXGN", company: "NexGen Robotics", available: 30 },
];

export default function CreateListing() {
  const navigate = useNavigate();
  const { wallet, role, profile } = useWallet();
  const [step, setStep] = useState(0);
  const [selectedAsset, setSelectedAsset] = useState(null);
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const isStartup = role === "startup";

  const startupAsset = {
    name: profile?.ticker || "TOKEN",
    company: profile?.companyName || "Your Company",
    available: 1000,
  };

  const asset = isStartup ? startupAsset : selectedAsset;
  const total = Number(quantity) * Number(price);

  const handleSubmit = async () => {
    setSubmitting(true);

    // TODO: POST /orders
    // {
    //   walletAddress: wallet.address,
    //   assetTicker: asset.name,
    //   quantity: Number(quantity),
    //   pricePerShare: Number(price),
    //   listingType: isStartup ? "primary" : "secondary",
    // }

    await new Promise((r) => setTimeout(r, 1000));
    setSubmitting(false);
    setSubmitted(true);
  };

  if (submitted) {
    return (
      <div className="app-shell">
        <Navbar />
        <main className="create-listing">
          <div className="card card--narrow" style={{ textAlign: "center" }}>
            <div style={{ fontSize: "2.5rem", marginBottom: "0.75rem" }}>✓</div>
            <h2 className="heading-md">Listing submitted</h2>
            <p className="text-body" style={{ margin: "0.5rem 0 1.5rem" }}>
              Your {quantity} {asset.name} shares are pending validation. You'll see them go live once approved by the inspector.
            </p>
            <button className="btn-primary" onClick={() => navigate("/marketplace")}>
              Back to marketplace
            </button>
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
            {isStartup
              ? "Issue tokenized equity to raise funding from investors."
              : "List shares you own for sale on the marketplace."}
          </p>

          <div className="stepper">
            {STEPS.map((label, i) => (
              <div key={label} className={`stepper__step ${i <= step ? "stepper__step--active" : ""}`}>
                <div className="stepper__dot">{i < step ? "✓" : i + 1}</div>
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
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                  <p className="text-small" style={{ marginBottom: "0.25rem" }}>Select an asset from your holdings:</p>
                  {INVESTOR_ASSETS.map((a) => (
                    <div
                      key={a.name}
                      className={`listing-asset-card listing-asset-card--selectable ${selectedAsset?.name === a.name ? "listing-asset-card--selected" : ""}`}
                      onClick={() => setSelectedAsset(a)}
                    >
                      <div>
                        <span className="order-card__ticker">{a.name}</span>
                        <span className="order-card__company">{a.company}</span>
                      </div>
                      <span className="text-small">{a.available.toLocaleString()} shares</span>
                    </div>
                  ))}
                </div>
              )}

              <p className="text-small" style={{ marginTop: "0.5rem" }}>
                {isStartup
                  ? "This asset is from your company registration."
                  : "These assets are loaded from your connected wallet."}
              </p>

              <button
                className="btn-primary"
                style={{ marginTop: "1.25rem" }}
                disabled={!isStartup && !selectedAsset}
                onClick={() => {
                  if (isStartup) setSelectedAsset(startupAsset);
                  setStep(1);
                }}
              >
                Continue
              </button>
            </div>
          )}

          {step === 1 && asset && (
            <div className="fade-in">
              <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                <div className="field">
                  <label className="field__label">Quantity to {isStartup ? "list" : "sell"}</label>
                  <input
                    type="number"
                    className="field__input"
                    placeholder="e.g. 100"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    min="1"
                    max={asset.available}
                  />
                  <span className="text-small" style={{ marginTop: "0.15rem" }}>
                    Max: {asset.available.toLocaleString()} {asset.name}
                  </span>
                </div>
                <div className="field">
                  <label className="field__label">Price per share (sats)</label>
                  <input
                    type="number"
                    className="field__input"
                    placeholder="e.g. 4200"
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                    min="1"
                  />
                </div>
                {quantity && price && (
                  <div className="listing-total">
                    Total: <strong>{total.toLocaleString()} sats</strong>
                  </div>
                )}
              </div>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "1.25rem" }}>
                <button className="btn-ghost" style={{ marginTop: 0 }} onClick={() => setStep(0)}>← Back</button>
                <button
                  className="btn-primary"
                  disabled={!quantity || !price || Number(quantity) < 1 || Number(price) < 1}
                  onClick={() => setStep(2)}
                >
                  Review
                </button>
              </div>
            </div>
          )}

          {step === 2 && asset && (
            <div className="fade-in">
              <div className="review-card">
                <div className="review-row">
                  <span className="review-label">Asset</span>
                  <span>{asset.name} — {asset.company}</span>
                </div>
                <div className="review-row">
                  <span className="review-label">Listing type</span>
                  <span>{isStartup ? "Primary (new issuance)" : "Secondary (resale)"}</span>
                </div>
                <div className="review-row">
                  <span className="review-label">Quantity</span>
                  <span>{Number(quantity).toLocaleString()} shares</span>
                </div>
                <div className="review-row">
                  <span className="review-label">Price per share</span>
                  <span>{Number(price).toLocaleString()} sats</span>
                </div>
                <div className="review-row review-row--total">
                  <span className="review-label">Total value</span>
                  <span>{total.toLocaleString()} sats</span>
                </div>
              </div>
              <p className="text-small" style={{ marginTop: "0.75rem" }}>
                {isStartup
                  ? "Your shares will be sent to escrow. The listing will go live after AI inspector validation."
                  : "Your shares will be verified via Merkle inclusion proof and sent to escrow. The AI inspector will validate the listing before it goes live."}
              </p>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "1.25rem" }}>
                <button className="btn-ghost" style={{ marginTop: 0 }} onClick={() => setStep(1)}>← Back</button>
                <button className="btn-primary" onClick={() => setStep(3)}>
                  Confirm listing
                </button>
              </div>
            </div>
          )}

          {step === 3 && asset && (
            <div className="fade-in" style={{ textAlign: "center" }}>
              <p className="text-body" style={{ marginBottom: "1rem" }}>
                Ready to submit your {isStartup ? "listing" : "sell order"} of <strong>{Number(quantity).toLocaleString()} {asset.name}</strong> at <strong>{Number(price).toLocaleString()} sats/share</strong>?
              </p>
              <button
                className="btn-primary"
                disabled={submitting}
                onClick={handleSubmit}
              >
                {submitting ? "Submitting..." : "Submit listing"}
              </button>
              <button className="btn-ghost" onClick={() => setStep(2)}>← Back to review</button>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
