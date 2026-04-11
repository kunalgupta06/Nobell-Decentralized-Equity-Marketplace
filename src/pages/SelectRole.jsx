import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { ShieldIcon, BuildingIcon, CheckIcon } from "../components/Icons";

const SECTORS = [
  "AI / Machine Learning",
  "Fintech",
  "Healthcare",
  "Clean Energy",
  "Robotics",
  "SaaS",
  "Biotech",
  "InsurTech",
  "Web3 / Crypto",
  "E-Commerce",
  "EdTech",
  "Other",
];

export default function SelectRole() {
  const navigate = useNavigate();
  const { wallet, completeOnboarding, disconnect } = useWallet();
  const [selectedRole, setSelectedRole] = useState(null);
  const [companyName, setCompanyName] = useState("");
  const [ticker, setTicker] = useState("");
  const [sector, setSector] = useState("");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!wallet) {
    navigate("/");
    return null;
  }

  const truncated = wallet.address.slice(0, 6) + "..." + wallet.address.slice(-4);

  const canSubmit =
    selectedRole &&
    !submitting &&
    (selectedRole === "investor" ||
      (companyName.trim() && ticker.trim() && sector));

  const handleContinue = async () => {
    if (!canSubmit) return;
    setSubmitting(true);

    const profileData =
      selectedRole === "startup"
        ? {
            companyName: companyName.trim(),
            ticker: ticker.trim(),
            sector,
            description: description.trim(),
          }
        : {};

    completeOnboarding(selectedRole, profileData);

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

        <div className="role-grid" style={{ marginBottom: "1.25rem" }}>
          <div
            className={`role-card ${selectedRole === "investor" ? "role-card--selected" : ""}`}
            onClick={() => setSelectedRole("investor")}
          >
            <div className="role-card__icon"><ShieldIcon size={28} /></div>
            <div className="role-card__name">Investor</div>
            <div className="role-card__desc">Buy and sell tokenized equity. List shares you own for resale.</div>
            {selectedRole === "investor" && (
              <div className="role-card__check"><CheckIcon size={16} /></div>
            )}
          </div>

          <div
            className={`role-card ${selectedRole === "startup" ? "role-card--selected" : ""}`}
            onClick={() => setSelectedRole("startup")}
          >
            <div className="role-card__icon"><BuildingIcon size={28} /></div>
            <div className="role-card__name">Startup / Company</div>
            <div className="role-card__desc">Tokenize your equity and raise funding from investors.</div>
            {selectedRole === "startup" && (
              <div className="role-card__check"><CheckIcon size={16} /></div>
            )}
          </div>
        </div>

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
            <div className="field">
              <label className="field__label">Sector</label>
              <select
                className="field__input"
                value={sector}
                onChange={(e) => setSector(e.target.value)}
              >
                <option value="">Select a sector...</option>
                {SECTORS.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label className="field__label">Short description (optional)</label>
              <input
                type="text"
                className="field__input"
                placeholder="e.g. AI-powered insurance platform backed by Sequoia"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                maxLength={120}
              />
            </div>
          </div>
        )}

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
