import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { ShieldIcon, BuildingIcon, CheckIcon } from "../components/Icons";

export default function SelectRole() {
  const navigate = useNavigate();
  const { wallet, completeOnboarding, disconnect } = useWallet();
  const [selectedRole, setSelectedRole] = useState(null);
  const [companyName, setCompanyName] = useState("");
  const [ticker, setTicker] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Guard: if no wallet connected, bounce back
  if (!wallet) {
    navigate("/");
    return null;
  }

  const truncated = wallet.address.slice(0, 6) + "..." + wallet.address.slice(-4);

  const canSubmit =
    selectedRole &&
    !submitting &&
    (selectedRole === "investor" || (companyName.trim() && ticker.trim()));

  const handleContinue = async () => {
    if (!canSubmit) return;
    setSubmitting(true);

    const profileData =
      selectedRole === "startup"
        ? { companyName: companyName.trim(), ticker: ticker.trim() }
        : {};

    completeOnboarding(selectedRole, profileData);

    // Small delay so the user sees the button state change
    await new Promise((r) => setTimeout(r, 400));
    navigate("/marketplace");
  };

  const handleDisconnect = () => {
    disconnect();
    navigate("/");
  };

  return (
    <div className="page-shell">
      <div className="page-grid-bg" />

      <div className="card card--wide">
        {/* Header */}
        <div style={{ textAlign: "center", marginBottom: "1.5rem" }}>
          <h1 className="heading-md">Choose your role</h1>
          <p className="text-body" style={{ marginTop: "0.4rem" }}>
            Connected as{" "}
            <span className="badge-wallet">{truncated}</span>
            <span className="text-small" style={{ marginLeft: "0.4rem" }}>
              ({wallet.type})
            </span>
          </p>
        </div>

        {/* Role cards */}
        <div className="role-grid" style={{ marginBottom: "1.25rem" }}>
          {/* Investor */}
          <div
            className={`role-card ${selectedRole === "investor" ? "role-card--selected" : ""}`}
            onClick={() => setSelectedRole("investor")}
          >
            <div className="role-card__icon"><ShieldIcon size={28} /></div>
            <div className="role-card__name">Investor</div>
            <div className="role-card__desc">Browse tokenized equity, purchase shares, manage your portfolio.</div>
            {selectedRole === "investor" && (
              <div className="role-card__check"><CheckIcon size={16} /></div>
            )}
          </div>

          {/* Startup */}
          <div
            className={`role-card ${selectedRole === "startup" ? "role-card--selected" : ""}`}
            onClick={() => setSelectedRole("startup")}
          >
            <div className="role-card__icon"><BuildingIcon size={28} /></div>
            <div className="role-card__name">Startup / Company</div>
            <div className="role-card__desc">Tokenize your equity, distribute shares, and manage listings.</div>
            {selectedRole === "startup" && (
              <div className="role-card__check"><CheckIcon size={16} /></div>
            )}
          </div>
        </div>

        {/* Extra fields for startups */}
        {selectedRole === "startup" && (
          <div className="fade-in" style={{ display: "flex", flexDirection: "column", gap: "0.65rem", marginBottom: "1.25rem" }}>
            <div className="field">
              <label className="field__label">Company name</label>
              <input
                type="text"
                className="field__input"
                placeholder="e.g. Supamoto Inc."
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
              />
            </div>
            <div className="field">
              <label className="field__label">Ticker symbol</label>
              <input
                type="text"
                className="field__input"
                placeholder="e.g. SUPA"
                value={ticker}
                onChange={(e) => setTicker(e.target.value.toUpperCase())}
                maxLength={6}
              />
            </div>
          </div>
        )}

        {/* Submit */}
        <button
          className="btn-primary"
          disabled={!canSubmit}
          onClick={handleContinue}
        >
          {submitting ? "Setting up..." : "Continue to marketplace"}
        </button>

        <button className="btn-ghost" onClick={handleDisconnect}>
          ← Disconnect &amp; go back
        </button>
      </div>
    </div>
  );
}
