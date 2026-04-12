import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchInspectorQueue, approveListing, rejectListing, anchorBatch } from "../services/api";
import Navbar from "../components/Navbar";

function formatSats(sats) {
  if (sats >= 1000000) return (sats / 1000000).toFixed(2) + "M sats";
  if (sats >= 1000) return (sats / 1000).toFixed(1) + "k sats";
  return sats.toLocaleString() + " sats";
}

function getDeviation(requested, reference) {
  if (!reference) return 0;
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
  const { wallet, role } = useWallet();
  const [pending, setPending] = useState([]);
  const [history, setHistory] = useState([]);
  const [activeTab, setActiveTab] = useState("pending");
  const [rejectingId, setRejectingId] = useState(null);
  const [rejectReason, setRejectReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [anchoring, setAnchoring] = useState(false);
  const [anchorResult, setAnchorResult] = useState(null);

  useEffect(() => {
    if (!wallet) { navigate("/"); return; }
  }, [wallet, navigate]);

  useEffect(() => {
    fetchInspectorQueue()
      .then((data) => {
        const listings = Array.isArray(data) ? data : data.listings || [];
        setPending(listings.map((l) => ({
          id: l._id || l.id,
          company: l.company_name || "Unknown",
          ticker: l.ticker || "???",
          seller: l.seller_wallet || "?",
          quantity: l.amount || 0,
          requestedPrice: l.price_per_share_sats || 0,
          referencePrice: l.inspector_decision?.reference_price || l.price_per_share_sats || 0,
          submittedAt: l.created_at || "",
          raw: l,
        })));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleApprove = async (listing) => {
    try {
      await approveListing(listing.id, "Manually approved by inspector");
      setPending((prev) => prev.filter((l) => l.id !== listing.id));
      setHistory((prev) => [{ ...listing, decision: "approved", reason: "Manually approved", decidedAt: new Date().toISOString() }, ...prev]);
    } catch (err) {
      alert("Approve failed: " + err.message);
    }
  };

  const handleReject = async (listing) => {
    if (!rejectReason.trim()) return;
    try {
      await rejectListing(listing.id, rejectReason.trim());
      setPending((prev) => prev.filter((l) => l.id !== listing.id));
      setHistory((prev) => [{ ...listing, decision: "rejected", reason: rejectReason.trim(), decidedAt: new Date().toISOString() }, ...prev]);
      setRejectingId(null);
      setRejectReason("");
    } catch (err) {
      alert("Reject failed: " + err.message);
    }
  };

  const handleAnchorBatch = async () => {
    setAnchoring(true);
    setAnchorResult(null);
    try {
      const result = await anchorBatch();
      setAnchorResult(result);
    } catch (err) {
      setAnchorResult({ error: err.message });
    } finally {
      setAnchoring(false);
    }
  };

  return (
    <div className="app-shell">
      <Navbar />
      <main className="admin">
        <h1 className="heading-lg" style={{ marginBottom: "0.25rem" }}>Admin Panel</h1>
        <p className="text-body" style={{ marginBottom: "1.25rem" }}>Price validation inspector &mdash; review and approve listings before they go live.</p>

        <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
          <button className="btn-primary" style={{ width: "auto", padding: "0.5rem 1rem", fontSize: "0.85rem" }} disabled={anchoring} onClick={handleAnchorBatch}>
            {anchoring ? "Anchoring..." : "Anchor Merkle Batch"}
          </button>
          {anchorResult && !anchorResult.error && (
            <span className="text-small" style={{ alignSelf: "center", color: "var(--accent)" }}>
              Root: {anchorResult.merkle_root?.slice(0, 16)}... ({anchorResult.batch_size} certs)
            </span>
          )}
          {anchorResult?.error && (
            <span className="text-small" style={{ alignSelf: "center", color: "var(--danger)" }}>{anchorResult.error}</span>
          )}
        </div>

        <div className="portfolio__tabs">
          <button className={`portfolio__tab ${activeTab === "pending" ? "portfolio__tab--active" : ""}`} onClick={() => setActiveTab("pending")}>
            Pending ({pending.length})
          </button>
          <button className={`portfolio__tab ${activeTab === "history" ? "portfolio__tab--active" : ""}`} onClick={() => setActiveTab("history")}>
            History
          </button>
        </div>

        {activeTab === "pending" && (
          <div className="fade-in">
            {loading ? <p className="text-body">Loading queue...</p> : pending.length === 0 ? (
              <div className="portfolio__empty"><p className="text-body">No pending listings to review.</p></div>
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
                        <span className={`admin__deviation admin__deviation--${devClass}`}>{deviation >= 0 ? "+" : ""}{deviation}%</span>
                      </div>
                      <div className="admin__card-details">
                        <div className="admin__detail"><span className="admin__detail-label">Requested price</span><span className="admin__detail-value">{formatSats(listing.requestedPrice)}</span></div>
                        <div className="admin__detail"><span className="admin__detail-label">Reference price</span><span className="admin__detail-value">{formatSats(listing.referencePrice)}</span></div>
                        <div className="admin__detail"><span className="admin__detail-label">Quantity</span><span className="admin__detail-value">{listing.quantity.toLocaleString()}</span></div>
                        <div className="admin__detail"><span className="admin__detail-label">Seller</span><span className="text-mono" style={{ fontSize: "0.72rem", color: "var(--text-dim)" }}>{listing.seller}</span></div>
                      </div>
                      {devClass === "auto" && <div className="admin__auto-badge">Auto-approved &mdash; within 5% threshold</div>}
                      {rejectingId === listing.id ? (
                        <div className="admin__reject-form fade-in">
                          <input type="text" className="field__input" placeholder="Reason for rejection (required)" value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} autoFocus />
                          <div className="admin__reject-actions">
                            <button className="admin__btn admin__btn--cancel" onClick={() => { setRejectingId(null); setRejectReason(""); }}>Cancel</button>
                            <button className="admin__btn admin__btn--reject-confirm" disabled={!rejectReason.trim()} onClick={() => handleReject(listing)}>Confirm rejection</button>
                          </div>
                        </div>
                      ) : (
                        <div className="admin__actions">
                          <button className="admin__btn admin__btn--approve" onClick={() => handleApprove(listing)}>Approve</button>
                          <button className="admin__btn admin__btn--reject" onClick={() => setRejectingId(listing.id)}>Reject</button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {activeTab === "history" && (
          <div className="fade-in">
            {history.length === 0 ? (
              <div className="portfolio__empty"><p className="text-body">No inspection history yet.</p></div>
            ) : (
              <div className="portfolio__table">
                <div className="portfolio__table-header admin__history-row"><span>Asset</span><span>Requested</span><span>Decision</span><span>Reason</span><span>Date</span></div>
                {history.map((h, i) => (
                  <div key={i} className="portfolio__table-row admin__history-row">
                    <span><strong className="portfolio__ticker">{h.ticker}</strong><span className="portfolio__company">{h.company}</span></span>
                    <span>{formatSats(h.requestedPrice)}</span>
                    <span><span className={`admin__decision admin__decision--${h.decision}`}>{h.decision === "auto-approved" ? "Auto" : h.decision === "approved" ? "Approved" : "Rejected"}</span></span>
                    <span className="text-small" style={{ color: "var(--text-muted)" }}>{h.reason}</span>
                    <span className="text-small">{h.decidedAt ? new Date(h.decidedAt).toLocaleDateString() : ""}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
