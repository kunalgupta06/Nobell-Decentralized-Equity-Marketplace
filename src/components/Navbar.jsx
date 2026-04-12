import { useNavigate, useLocation } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { BitcoinIcon, LightningIcon, MetaMaskIcon } from "./Icons";

export default function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { wallet, role, isDemo, disconnect } = useWallet();

  if (!wallet) return null;

  const truncated = wallet.address.slice(0, 6) + "..." + wallet.address.slice(-4);

  const navItems = [
    { label: "Marketplace", path: "/marketplace" },
    { label: "Portfolio", path: "/portfolio" },
    { label: role === "startup" ? "List Shares" : "Sell Shares", path: "/create-listing" },
    { label: "Rewards", path: "/rewards" },
    ...(role === "inspector" ? [{ label: "Admin", path: "/admin" }] : []),
  ];

  const handleDisconnect = () => {
    disconnect();
    navigate("/");
  };

  return (
    <nav className="navbar">
      <div className="navbar__inner">
        <div className="navbar__brand" onClick={(e) => { if (e.detail === 3) navigate("/admin"); else navigate("/marketplace"); }}>
          <BitcoinIcon size={26} />
          <span className="navbar__logo-text">NoBell</span>
        </div>

        <div className="navbar__links">
          {navItems.map((item) => (
            <button
              key={item.path}
              className={`navbar__link ${location.pathname === item.path ? "navbar__link--active" : ""}`}
              onClick={() => navigate(item.path)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="navbar__wallet">
          {isDemo && <span style={{ fontSize: "0.65rem", color: "var(--accent)", marginRight: "0.4rem" }}>(demo)</span>}
          <div className="navbar__wallet-icon">
            {wallet.type === "evm" ? <MetaMaskIcon size={16} /> : <LightningIcon size={16} />}
          </div>
          <span className="navbar__address">{truncated}</span>
          <button className="navbar__disconnect" onClick={handleDisconnect}>
            {"\u2715"}
          </button>
        </div>
      </div>
    </nav>
  );
}
