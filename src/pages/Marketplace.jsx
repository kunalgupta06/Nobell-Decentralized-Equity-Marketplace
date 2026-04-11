import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";

export default function Marketplace() {
  const navigate = useNavigate();
  const { wallet, role, profile, disconnect } = useWallet();

  const handleDisconnect = () => {
    disconnect();
    navigate("/");
  };

  const truncated = wallet
    ? wallet.address.slice(0, 6) + "..." + wallet.address.slice(-4)
    : "—";

  return (
    <div className="page-shell">
      <div className="card card--narrow" style={{ textAlign: "center" }}>
        <h1 style={{ fontSize: "2rem", marginBottom: "1rem" }}>You're in!</h1>

        <p className="text-body" style={{ marginBottom: "0.4rem" }}>
          Role:{" "}
          <span className="badge-wallet" style={{ textTransform: "capitalize" }}>
            {role || "—"}
          </span>
        </p>

        <p className="text-mono" style={{ color: "var(--text-muted)", marginBottom: "0.3rem" }}>
          {truncated}
        </p>

        {wallet && (
          <p className="text-small" style={{ marginBottom: "1.5rem" }}>
            Wallet type: {wallet.type}
          </p>
        )}

        {profile?.companyName && (
          <p className="text-body" style={{ marginBottom: "1.5rem" }}>
            {profile.companyName} ({profile.ticker})
          </p>
        )}

        <p className="text-small" style={{ marginBottom: "2rem" }}>
          Marketplace UI coming next.
        </p>

        <button className="btn-primary" onClick={handleDisconnect}>
          Disconnect wallet
        </button>
      </div>
    </div>
  );
}
