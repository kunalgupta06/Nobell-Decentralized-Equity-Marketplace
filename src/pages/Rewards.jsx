import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import { fetchLoyalty, loyaltyLogin, fetchLeaderboard } from "../services/api";
import Navbar from "../components/Navbar";

const ALL_ACHIEVEMENTS = [
  { id: "first_blood", name: "First Blood", desc: "Make your first purchase", bonus_points: 100 },
  { id: "whale", name: "Whale", desc: "Total volume exceeds $10,000", bonus_points: 500 },
  { id: "streak_7", name: "Week Warrior", desc: "7-day login streak", bonus_points: 200 },
  { id: "streak_30", name: "Dedicated", desc: "30-day login streak", bonus_points: 1000 },
  { id: "seller_5", name: "Active Seller", desc: "Complete 5 sales", bonus_points: 300 },
  { id: "referrer", name: "Networker", desc: "Refer 3 users", bonus_points: 500 },
  { id: "diversified", name: "Diversified", desc: "Own tokens from 5 different companies", bonus_points: 250 },
  { id: "diamond", name: "Diamond Hands", desc: "Reach Diamond tier", bonus_points: 1000 },
];

const TIER_ORDER = ["Bronze", "Silver", "Gold", "Platinum", "Diamond"];
const TIER_COLORS = { Bronze: "#CD7F32", Silver: "#C0C0C0", Gold: "#FFD700", Platinum: "#E5E4E2", Diamond: "#B9F2FF" };

function getActionIcon(action) {
  switch (action) {
    case "purchase": case "first_purchase": return "↓";
    case "successful_sale": return "↑";
    case "daily_login": return "◉";
    case "referral": return "★";
    case "achievement": return "🏆";
    case "list_shares": return "◈";
    case "listing_approved": return "✓";
    case "verify_ownership": return "⬡";
    default: return "•";
  }
}

export default function Rewards() {
  const navigate = useNavigate();
  const { wallet } = useWallet();
  const [activeTab, setActiveTab] = useState("overview");
  const [loyalty, setLoyalty] = useState(null);
  const [leaderboard, setLeaderboard] = useState([]);
  const [loading, setLoading] = useState(true);

  const walletAddress = wallet?.address || "bc1q_demo_buyer";

  useEffect(() => {
    if (!wallet) { navigate("/"); return; }

    setLoading(true);

    // Record daily login and fetch loyalty profile
    Promise.all([
      loyaltyLogin(walletAddress).catch(() => null),
      fetchLoyalty(walletAddress).catch(() => null),
      fetchLeaderboard().catch(() => null),
    ]).then(([loginResult, loyaltyData, lbData]) => {
      // Use loyalty data, fall back to login result
      if (loyaltyData) {
        setLoyalty(loyaltyData);
      } else if (loginResult) {
        // Minimal profile from login
        setLoyalty({
          total_points: loginResult.total_points || 0,
          tier: { name: loginResult.tier || "Bronze", color: TIER_COLORS[loginResult.tier] || "#CD7F32", fee_discount_pct: loginResult.fee_discount_pct || 0, perks: ["Base marketplace access"] },
          next_tier: { next_tier: "Silver", points_needed: 500 - (loginResult.total_points || 0), progress_pct: ((loginResult.total_points || 0) / 500) * 100 },
          streak: { days: loginResult.streak_days || 0, multiplier: loginResult.streak_multiplier || 1.0 },
          stats: { total_purchases: 0, total_sales: 0, total_volume_usd: 0, referral_count: 0 },
          achievements: [],
          recent_history: [],
        });
      } else {
        // Default empty
        setLoyalty({
          total_points: 0,
          tier: { name: "Bronze", color: "#CD7F32", fee_discount_pct: 0, perks: ["Base marketplace access"] },
          next_tier: { next_tier: "Silver", points_needed: 500, progress_pct: 0 },
          streak: { days: 0, multiplier: 1.0 },
          stats: { total_purchases: 0, total_sales: 0, total_volume_usd: 0, referral_count: 0 },
          achievements: [],
          recent_history: [],
        });
      }

      if (lbData?.leaderboard) {
        setLeaderboard(lbData.leaderboard);
      }
    }).finally(() => setLoading(false));
  }, [wallet]);

  if (!wallet) return null;
  if (loading || !loyalty) return <div className="app-shell"><Navbar /><main className="rewards"><p className="text-body">Loading rewards...</p></main></div>;

  const earnedIds = new Set((loyalty.achievements || []).map((a) => a.id));

  return (
    <div className="app-shell">
      <Navbar />
      <main className="rewards">
        <h1 className="heading-lg" style={{ marginBottom: "1.25rem" }}>Rewards</h1>

        {/* Tier card */}
        <div className="rewards__tier-card">
          <div className="rewards__tier-left">
            <div className="rewards__tier-badge" style={{ borderColor: loyalty.tier.color, color: loyalty.tier.color }}>
              {loyalty.tier.name}
            </div>
            <div className="rewards__points-display">
              <span className="rewards__points-num">{loyalty.total_points.toLocaleString()}</span>
              <span className="rewards__points-label">total points</span>
            </div>
          </div>
          <div className="rewards__tier-right">
            <div className="rewards__tier-perks">
              {(loyalty.tier.perks || []).map((perk, i) => (
                <span key={i} className="rewards__perk">{perk}</span>
              ))}
            </div>
          </div>
        </div>

        {/* Progress */}
        <div className="rewards__progress-section">
          <div className="rewards__progress-header">
            <span className="text-small">{loyalty.tier.name}</span>
            <span className="text-small">{(loyalty.next_tier?.points_needed || 0).toLocaleString()} pts to {loyalty.next_tier?.next_tier || "next"}</span>
          </div>
          <div className="rewards__progress-bar">
            <div className="rewards__progress-fill" style={{ width: `${loyalty.next_tier?.progress_pct || 0}%`, background: loyalty.tier.color }} />
          </div>
          <div className="rewards__tier-dots">
            {TIER_ORDER.map((t) => (
              <span key={t} className={`rewards__tier-dot ${TIER_ORDER.indexOf(t) <= TIER_ORDER.indexOf(loyalty.tier.name) ? "rewards__tier-dot--active" : ""}`}
                style={TIER_ORDER.indexOf(t) <= TIER_ORDER.indexOf(loyalty.tier.name) ? { background: TIER_COLORS[t] } : {}}>
                {t[0]}
              </span>
            ))}
          </div>
        </div>

        {/* Stats */}
        <div className="rewards__stats">
          <div className="summary-card">
            <div className="summary-card__label">Streak</div>
            <div className="summary-card__value">{loyalty.streak?.days || 0} days</div>
            <div className="rewards__multiplier">{loyalty.streak?.multiplier || 1.0}x multiplier</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Fee discount</div>
            <div className="summary-card__value summary-card__value--accent">{loyalty.tier.fee_discount_pct || 0}%</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Total volume</div>
            <div className="summary-card__value">${(loyalty.stats?.total_volume_usd || 0).toLocaleString()}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Referrals</div>
            <div className="summary-card__value">{loyalty.stats?.referral_count || 0}</div>
          </div>
        </div>

        {/* Tabs */}
        <div className="portfolio__tabs">
          {[{ id: "overview", label: "Points History" }, { id: "achievements", label: "Achievements" }, { id: "leaderboard", label: "Leaderboard" }].map((tab) => (
            <button key={tab.id} className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`} onClick={() => setActiveTab(tab.id)}>
              {tab.label}
            </button>
          ))}
        </div>

        {/* Points History */}
        {activeTab === "overview" && (
          <div className="fade-in">
            {(loyalty.recent_history || []).length === 0 ? (
              <div className="portfolio__empty"><p className="text-body">No points history yet. Make a purchase to start earning!</p></div>
            ) : (
              <div className="rewards__history">
                {loyalty.recent_history.map((entry, i) => (
                  <div key={i} className="rewards__history-item">
                    <div className="rewards__history-icon">{getActionIcon(entry.action)}</div>
                    <div className="rewards__history-info">
                      <span className="rewards__history-desc">{entry.description}</span>
                      <span className="rewards__history-time">{new Date(entry.timestamp).toLocaleDateString()} · {entry.tier_after}</span>
                    </div>
                    <div className="rewards__history-points">
                      <span className="rewards__history-amount">+{entry.final_points}</span>
                      {entry.multiplier > 1 && <span className="rewards__history-mult">{entry.multiplier}x</span>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Achievements */}
        {activeTab === "achievements" && (
          <div className="fade-in">
            <div className="rewards__achievements">
              {ALL_ACHIEVEMENTS.map((ach) => {
                const earned = earnedIds.has(ach.id);
                const earnedData = (loyalty.achievements || []).find((a) => a.id === ach.id);
                return (
                  <div key={ach.id} className={`rewards__achievement ${earned ? "rewards__achievement--earned" : ""}`}>
                    <div className="rewards__achievement-icon">{earned ? "🏆" : "🔒"}</div>
                    <div className="rewards__achievement-info">
                      <span className="rewards__achievement-name">{ach.name}</span>
                      <span className="rewards__achievement-desc">{ach.desc}</span>
                      {earned && earnedData && <span className="rewards__achievement-date">Earned {new Date(earnedData.earned_at).toLocaleDateString()}</span>}
                    </div>
                    <div className="rewards__achievement-bonus">+{ach.bonus_points} pts</div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Leaderboard */}
        {activeTab === "leaderboard" && (
          <div className="fade-in">
            {leaderboard.length === 0 ? (
              <div className="portfolio__empty"><p className="text-body">No leaderboard data yet.</p></div>
            ) : (
              <div className="portfolio__table">
                <div className="portfolio__table-header rewards__lb-row">
                  <span>Rank</span><span>Wallet</span><span>Points</span><span>Tier</span><span>Volume</span><span>Streak</span>
                </div>
                {leaderboard.map((user) => {
                  const isYou = user.wallet?.toLowerCase().includes(walletAddress.toLowerCase().slice(0, 10));
                  return (
                    <div key={user.rank} className={`portfolio__table-row rewards__lb-row ${isYou ? "rewards__lb-row--you" : ""}`}>
                      <span className="rewards__lb-rank">{user.rank <= 3 ? ["🥇", "🥈", "🥉"][user.rank - 1] : `#${user.rank}`}</span>
                      <span className="text-mono" style={{ fontSize: "0.75rem" }}>{user.wallet}{isYou && <span className="rewards__lb-you-tag">You</span>}</span>
                      <span style={{ fontWeight: 600 }}>{user.total_points.toLocaleString()}</span>
                      <span><span className="rewards__lb-tier" style={{ color: user.tier_color, borderColor: user.tier_color }}>{user.tier}</span></span>
                      <span>${(user.total_volume_usd || 0).toLocaleString()}</span>
                      <span>{user.streak_days || 0}d</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}