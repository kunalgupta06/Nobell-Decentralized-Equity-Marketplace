import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

// Mock pending listings for validation
const MOCK_PENDING = [
  { id: "val_001", company: "Supamoto Inc.", ticker: "SUPA", seller: "0xE1a8...6d0F", quantity: 300, requestedPrice: 4350, referencePrice: 4200, submittedAt: "2026-04-11T09:30:00Z" },
  { id: "val_002", company: "DataWeave AI", ticker: "DWAI", seller: "0x5Fc2...9aB1", quantity: 1000, requestedPrice: 950, referencePrice: 900, submittedAt: "2026-04-11T10:15:00Z" },
  { id: "val_003", company: "SolarMint Energy", ticker: "SLRM", seller: "0xC9d4...3e7B", quantity: 75, requestedPrice: 12500, referencePrice: 8000, submittedAt: "2026-04-11T08:00:00Z" },
  { id: "val_004", company: "NexGen Robotics", ticker: "NXGN", seller: "0x3Dd7...4cE8", quantity: 200, requestedPrice: 1750, referencePrice: 1800, submittedAt: "2026-04-10T16:45:00Z" },
];

const MOCK_HISTORY = [
  { id: "hist_001", company: "Supamoto Inc.", ticker: "SUPA", seller: "0xA3f1...8c2D", quantity: 150, requestedPrice: 4200, referencePrice: 4200, decision: "auto-approved", reason: "Within threshold", decidedAt: "2026-04-10T14:00:00Z" },
  { id: "hist_002", company: "NexGen Robotics", ticker: "NXGN", seller: "0x7B2e...1fA9", quantity: 500, requestedPrice: 1800, referencePrice: 1800, decision: "auto-approved", reason: "Within threshold", decidedAt: "2026-04-09T09:00:00Z" },
  { id: "hist_003", company: "FakeToken Co.", ticker: "FAKE", seller: "0x9Ab1...2cD3", quantity: 10000, requestedPrice: 50000, referencePrice: 100, decision: "rejected", reason: "Price deviation exceeds 500% — suspected manipulation", decidedAt: "2026-04-08T11:30:00Z" },
];

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

function getDeviation(requested, reference) {
  if (reference === 0) return 999;
  return Math.round(((requested - reference) / reference) * 100);
}

function getDeviationClass(deviation) {
  const abs = Math.abs(deviation);
  if (abs <= 5) return "auto";
  if (abs <= 20) return "review";
  return "reject";
}

export default function AdminPanel() {
  const navigate = useNavigate();
  const { wallet } = useWallet();
  const [pending, setPending] = useState(MOCK_PENDING);
  const [history, setHistory] = useState(MOCK_HISTORY);
  const [activeTab, setActiveTab] = useState("pending");
  const [rejectingId, setRejectingId] = useState(null);
  const [rejectReason, setRejectReason] = useState("");

  if (!wallet) {
    navigate("/");
    return null;
  }

  const handleApprove = (listing) => {
    setPending((prev) => prev.filter((l) => l.id !== listing.id));
    setHistory((prev) => [
      {
        id: "hist_new_" + listing.id,
        company: listing.company,
        ticker: listing.ticker,
        seller: listing.seller,
        quantity: listing.quantity,
        requestedPrice: listing.requestedPrice,
        referencePrice: listing.referencePrice,
        decision: "approved",
        reason: "Manually approved by validator",
        decidedAt: new Date().toISOString(),
      },
      ...prev,
    ]);
  };

  const handleReject = (listing) => {
    if (!rejectReason.trim()) return;
    setPending((prev) => prev.filter((l) => l.id !== listing.id));
    setHistory((prev) => [
      {
        id: "hist_rej_" + listing.id,
        company: listing.company,
        ticker: listing.ticker,
        seller: listing.seller,
        quantity: listing.quantity,
        requestedPrice: listing.requestedPrice,
        referencePrice: listing.referencePrice,
        decision: "rejected",
        reason: rejectReason.trim(),
        decidedAt: new Date().toISOString(),
      },
      ...prev,
    ]);
    setRejectingId(null);
    setRejectReason("");
  };

  return (
    <div className="app-shell">
      <Navbar />

      <main className="admin">
        <h1 className="heading-lg" style={{ marginBottom: "0.25rem" }}>Admin Panel</h1>
        <p className="text-body" style={{ marginBottom: "1.25rem" }}>Price validation inspector — review and approve listings before they go live.</p>

        {/* Tabs */}
        <div className="portfolio__tabs">
          <button
            className={`portfolio__tab ${activeTab === "pending" ? "portfolio__tab--active" : ""}`}
            onClick={() => setActiveTab("pending")}
          >
            Pending ({pending.length})
          </button>
          <button
            className={`portfolio__tab ${activeTab === "history" ? "portfolio__tab--active" : ""}`}
            onClick={() => setActiveTab("history")}
          >
            History
          </button>
        </div>

        {/* Pending tab */}
        {activeTab === "pending" && (
          <div className="fade-in">
            {pending.length === 0 ? (
              <div className="portfolio__empty">
                <p className="text-body">No pending listings to review.</p>
              </div>
            ) : (
              <div className="admin__queue">
                {pending.map((listing) => {
                  const deviation = getDeviation(listing.requestedPrice, listing.referencePrice);
                  const devClass = getDeviationClass(deviation);

                  return (
                    <div key={listing.id} className={`admin__card admin__card--${devClass}`}>
                      <div className="admin__card-top">
                        <div>
                          <span className="order-card__ticker">{listing.ticker}</span>
                          <span className="order-card__company">{listing.company}</span>
                        </div>
                        <span className={`admin__deviation admin__deviation--${devClass}`}>
                          {deviation >= 0 ? "+" : ""}{deviation}%
                        </span>
                      </div>

                      <div className="admin__card-details">
                        <div className="admin__detail">
                          <span className="admin__detail-label">Requested price</span>
                          <span className="admin__detail-value">{formatSats(listing.requestedPrice)}</span>
                        </div>
                        <div className="admin__detail">
                          <span className="admin__detail-label">Reference price</span>
                          <span className="admin__detail-value">{formatSats(listing.referencePrice)}</span>
                        </div>
                        <div className="admin__detail">
                          <span className="admin__detail-label">Quantity</span>
                          <span className="admin__detail-value">{listing.quantity.toLocaleString()}</span>
                        </div>
                        <div className="admin__detail">
                          <span className="admin__detail-label">Seller</span>
                          <span className="text-mono" style={{ fontSize: "0.72rem", color: "var(--text-dim)" }}>{listing.seller}</span>
                        </div>
                      </div>

                      {devClass === "auto" && (
                        <div className="admin__auto-badge">Auto-approved — within 5% threshold</div>
                      )}

                      {rejectingId === listing.id ? (
                        <div className="admin__reject-form fade-in">
                          <input
                            type="text"
                            className="field__input"
                            placeholder="Reason for rejection (required)"
                            value={rejectReason}
                            onChange={(e) => setRejectReason(e.target.value)}
                            autoFocus
                          />
                          <div className="admin__reject-actions">
                            <button
                              className="admin__btn admin__btn--cancel"
                              onClick={() => { setRejectingId(null); setRejectReason(""); }}
                            >
                              Cancel
                            </button>
                            <button
                              className="admin__btn admin__btn--reject-confirm"
                              disabled={!rejectReason.trim()}
                              onClick={() => handleReject(listing)}
                            >
                              Confirm rejection
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="admin__actions">
                          <button
                            className="admin__btn admin__btn--approve"
                            onClick={() => handleApprove(listing)}
                          >
                            Approve
                          </button>
                          <button
                            className="admin__btn admin__btn--reject"
                            onClick={() => setRejectingId(listing.id)}
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* History tab */}
        {activeTab === "history" && (
          <div className="fade-in">
            <div className="portfolio__table">
              <div className="portfolio__table-header admin__history-row">
                <span>Asset</span>
                <span>Requested</span>
                <span>Reference</span>
                <span>Decision</span>
                <span>Reason</span>
                <span>Date</span>
              </div>
              {history.map((h) => (
                <div key={h.id} className="portfolio__table-row admin__history-row">
                  <span>
                    <strong className="portfolio__ticker">{h.ticker}</strong>
                    <span className="portfolio__company">{h.company}</span>
                  </span>
                  <span>{formatSats(h.requestedPrice)}</span>
                  <span>{formatSats(h.referencePrice)}</span>
                  <span>
                    <span className={`admin__decision admin__decision--${h.decision}`}>
                      {h.decision === "auto-approved" ? "Auto" : h.decision === "approved" ? "Approved" : "Rejected"}
                    </span>
                  </span>
                  <span className="text-small" style={{ color: "var(--text-muted)" }}>{h.reason}</span>
                  <span className="text-small">{new Date(h.decidedAt).toLocaleDateString()}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
