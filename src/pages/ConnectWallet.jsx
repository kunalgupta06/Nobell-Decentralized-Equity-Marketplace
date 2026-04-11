import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import walletRegistry from "../wallets";
import { WalletIcon, BitcoinIcon } from "../components/Icons";

export default function ConnectWallet() {
  const navigate = useNavigate();
  const { connect, connecting, error } = useWallet();

  const handleSelect = async (adapter) => {
    const result = await connect(adapter);
    if (result) {
      // TODO: ask backend if this wallet is already registered
      // If yes → navigate("/marketplace")
      // If new → navigate("/select-role")
      navigate("/select-role");
    }
  };

  return (
    <div className="page-shell">
      <div className="page-grid-bg" />

      <div className="card card--narrow">
        {/* Branding */}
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

        {/* Heading */}
        <div style={{ textAlign: "center", marginBottom: "1.5rem" }}>
          <h2 className="heading-md">Connect your wallet</h2>
          <p className="text-body" style={{ marginTop: "0.35rem" }}>
            Your wallet is your identity. Choose a wallet to get started.
          </p>
        </div>

        {/* Wallet options — one per adapter in the registry */}
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {walletRegistry.map((adapter) => (
            <button
              key={adapter.id}
              className="wallet-option"
              disabled={connecting}
              onClick={() => handleSelect(adapter)}
            >
              <div className="wallet-option__icon">
                <WalletIcon name={adapter.icon} size={22} />
              </div>
              <div className="wallet-option__info">
                <div className="wallet-option__name">{adapter.name}</div>
                <div className="wallet-option__tag">
                  {adapter.type === "evm" ? "EVM · Browser extension" : "Lightning · WebLN"}
                </div>
              </div>
              <div className="wallet-option__arrow">›</div>
            </button>
          ))}
        </div>

        {error && <p className="error-box">{error}</p>}

        {/* Footer */}
        <p className="text-small" style={{ textAlign: "center", marginTop: "1.5rem" }}>
          Powered by Bitcoin &amp; Taproot Assets
        </p>
      </div>
    </div>
  );
}
