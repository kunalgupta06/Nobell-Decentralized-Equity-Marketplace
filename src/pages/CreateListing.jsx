import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

const STEPS = ["Select asset", "Set price", "Review", "Submit"];

export default function CreateListing() {
  const navigate = useNavigate();
  const { wallet, profile } = useWallet();
  const [step, setStep] = useState(0);
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  // Mock asset from profile — in production this comes from tapd wallet
  const asset = {
    name: profile?.ticker || "TOKEN",
    company: profile?.companyName || "Your Company",
    available: 1000,
  };

  const total = Number(quantity) * Number(price);

  const handleSubmit = async () => {
    setSubmitting(true);

    // TODO: POST /orders
    // {
    //   walletAddress: wallet.address,
    //   assetTicker: asset.name,
    //   quantity: Number(quantity),
    //   pricePerShare: Number(price),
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
              Your {quantity} {asset.name} shares are pending validation. You'll see them go live once approved.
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
          <h1 className="heading-md" style={{ marginBottom: "1.5rem" }}>List shares for sale</h1>

          {/* Step indicator */}
          <div className="stepper">
            {STEPS.map((label, i) => (
              <div key={label} className={`stepper__step ${i <= step ? "stepper__step--active" : ""}`}>
                <div className="stepper__dot">{i < step ? "✓" : i + 1}</div>
                <span className="stepper__label">{label}</span>
              </div>
            ))}
          </div>

          {/* Step 0: Select asset */}
          {step === 0 && (
            <div className="fade-in">
              <div className="listing-asset-card">
                <div>
                  <span className="order-card__ticker">{asset.name}</span>
                  <span className="order-card__company">{asset.company}</span>
                </div>
                <span className="text-small">{asset.available.toLocaleString()} shares available</span>
              </div>
              <p className="text-small" style={{ marginTop: "0.5rem" }}>
                This asset is loaded from your connected wallet.
              </p>
              <button
                className="btn-primary"
                style={{ marginTop: "1.25rem" }}
                onClick={() => setStep(1)}
              >
                Continue
              </button>
            </div>
          )}

          {/* Step 1: Set price */}
          {step === 1 && (
            <div className="fade-in">
              <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                <div className="field">
                  <label className="field__label">Quantity to sell</label>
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
                    Max: {asset.available.toLocaleString()}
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

          {/* Step 2: Review */}
          {step === 2 && (
            <div className="fade-in">
              <div className="review-card">
                <div className="review-row">
                  <span className="review-label">Asset</span>
                  <span>{asset.name} — {asset.company}</span>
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
                Your shares will be sent to escrow and a Merkle inclusion proof will be generated. The listing will go live after price validation.
              </p>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "1.25rem" }}>
                <button className="btn-ghost" style={{ marginTop: 0 }} onClick={() => setStep(1)}>← Back</button>
                <button className="btn-primary" onClick={() => setStep(3)}>
                  Confirm listing
                </button>
              </div>
            </div>
          )}

          {/* Step 3: Submit */}
          {step === 3 && (
            <div className="fade-in" style={{ textAlign: "center" }}>
              <p className="text-body" style={{ marginBottom: "1rem" }}>
                Ready to submit your listing of <strong>{Number(quantity).toLocaleString()} {asset.name}</strong> at <strong>{Number(price).toLocaleString()} sats/share</strong>?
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
