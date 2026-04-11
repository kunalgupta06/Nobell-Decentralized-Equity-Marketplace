import { useNavigate, useLocation } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { BitcoinIcon, LightningIcon, MetaMaskIcon } from "./Icons";

export default function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { wallet, role, disconnect } = useWallet();

  if (!wallet) return null;

  const truncated = wallet.address.slice(0, 6) + "..." + wallet.address.slice(-4);

  const navItems = [
    { label: "Marketplace", path: "/marketplace" },
    { label: "Portfolio", path: "/portfolio" },
    ...(role === "startup"
      ? [{ label: "List Shares", path: "/create-listing" }]
      : []),
    { label: "Admin", path: "/admin" },
  ];

  const handleDisconnect = () => {
    disconnect();
    navigate("/");
  };

  return (
    <nav className="navbar">
      <div className="navbar__inner">
        {/* Logo */}
        <div className="navbar__brand" onClick={() => navigate("/marketplace")}>
          <BitcoinIcon size={26} />
          <span className="navbar__logo-text">NoBell</span>
        </div>

        {/* Nav links */}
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

        {/* Wallet info */}
        <div className="navbar__wallet">
          <div className="navbar__wallet-icon">
            {wallet.type === "evm" ? <MetaMaskIcon size={16} /> : <LightningIcon size={16} />}
          </div>
          <span className="navbar__address">{truncated}</span>
          <button className="navbar__disconnect" onClick={handleDisconnect}>
            ✕
          </button>
        </div>
      </div>
    </nav>
  );
}
