import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { WalletIcon, BitcoinIcon } from "../components/Icons";

export default function ConnectWallet() {
  const navigate = useNavigate();
  const { wallet, user, connectMetaMask, connectDemo, connecting, error, setError } = useWallet();

  useEffect(() => {
    if (wallet && user) {
      navigate(user.role ? "/marketplace" : "/select-role");
    }
  }, [wallet, user, navigate]);

  const handleMetaMask = async () => {
    const u = await connectMetaMask();
    if (u) {
      navigate(u.role ? "/marketplace" : "/select-role");
    }
  };

  const handleDemo = async () => {
    const u = await connectDemo("individual");
    if (u) {
      navigate(u.role ? "/marketplace" : "/select-role");
    }
  };

  return (
    <div className="page-shell">
      <div className="page-grid-bg" />

      <div className="card card--narrow">
        <div style={{ textAlign: "center", marginBottom: "1.25rem" }}>
          <div style={{ display: "inline-flex", marginBottom: "0.6rem" }}>
            <BitcoinIcon size={38} />
          </div>
          <h1 className="heading-lg">NoBell</h1>
          <p className="text-small" style={{ marginTop: "0.2rem", letterSpacing: "0.08em", textTransform: "uppercase" }}>
            Decentralized Equity Marketplace
          </p>
        </div>

        <div className="divider" />

        <div style={{ textAlign: "center", marginBottom: "1.5rem" }}>
          <h2 className="heading-md">Connect your wallet</h2>
          <p className="text-body" style={{ marginTop: "0.35rem" }}>
            Your wallet is your identity. Choose a wallet to get started.
          </p>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          <button
            className="wallet-option"
            disabled={connecting}
            onClick={handleMetaMask}
          >
            <div className="wallet-option__icon">
              <WalletIcon name="metamask" size={22} />
            </div>
            <div className="wallet-option__info">
              <div className="wallet-option__name">MetaMask</div>
              <div className="wallet-option__tag">EVM - Browser extension</div>
            </div>
            <div className="wallet-option__arrow">{connecting ? "..." : ">"}</div>
          </button>
        </div>

        {error && <p className="error-box">{error}</p>}

        <div className="divider" />

        <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
          <button className="demo-btn" onClick={() => connectDemo("individual").then((u) => u && navigate(u.role ? "/marketplace" : "/select-role"))} disabled={connecting}>
            Demo as Investor
            <span className="demo-btn__sub">Buy and sell tokenized equity</span>
          </button>
          <button className="demo-btn" onClick={() => connectDemo("startup").then((u) => u && navigate(u.role ? "/marketplace" : "/select-role"))} disabled={connecting}>
            Demo as Startup
            <span className="demo-btn__sub">List shares for funding</span>
          </button>
          <button className="demo-btn" onClick={() => connectDemo("inspector").then((u) => u && navigate(u.role ? "/admin" : "/select-role"))} disabled={connecting}>
            Demo as Inspector
            <span className="demo-btn__sub">Review and approve listings</span>
          </button>
        </div>

        <p className="text-small" style={{ textAlign: "center", marginTop: "1.25rem" }}>
          Powered by Bitcoin &amp; Taproot Assets
        </p>
      </div>
    </div>
  );
}
