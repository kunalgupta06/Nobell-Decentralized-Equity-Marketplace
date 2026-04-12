import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWallet } from "../context/WalletContext";
import Navbar from "../components/Navbar";

// Mock loyalty data — replace with GET /loyalty/:wallet from backend
const MOCK_LOYALTY = {
  total_points: 2750,
  tier: {
    name: "Gold",
    color: "#FFD700",
    fee_discount_pct: 10,
    perks: ["10% fee discount", "Priority inspector review", "Gold badge"],
  },
  next_tier: {
    next_tier: "Platinum",
    points_needed: 2250,
    progress_pct: 55,
  },
  streak: {
    days: 8,
    multiplier: 2.0,
  },
  stats: {
    total_purchases: 7,
    total_sales: 2,
    total_volume_usd: 4850.00,
    referral_count: 3,
  },
  achievements: [
    { id: "first_blood", name: "First Blood", description: "Make your first purchase", bonus_points: 100, earned_at: "2026-04-05T10:00:00Z" },
    { id: "streak_7", name: "Week Warrior", description: "7-day login streak", bonus_points: 200, earned_at: "2026-04-10T08:00:00Z" },
    { id: "referrer", name: "Networker", description: "Refer 3 users", bonus_points: 500, earned_at: "2026-04-11T14:00:00Z" },
  ],
  recent_history: [
    { action: "purchase", final_points: 98, multiplier: 2.0, description: "Earned 98 pts for purchase", total_after: 2750, tier_after: "Gold", timestamp: "2026-04-11T15:30:00Z" },
    { action: "daily_login", final_points: 20, multiplier: 2.0, description: "Day 8 streak login", total_after: 2652, tier_after: "Gold", timestamp: "2026-04-11T08:00:00Z" },
    { action: "achievement", final_points: 500, multiplier: 1.0, description: "Achievement unlocked: Networker — Refer 3 users", total_after: 2632, tier_after: "Gold", timestamp: "2026-04-11T14:00:00Z" },
    { action: "referral", final_points: 600, multiplier: 2.0, description: "Earned 600 pts for referral", total_after: 2132, tier_after: "Gold", timestamp: "2026-04-10T16:00:00Z" },
    { action: "daily_login", final_points: 20, multiplier: 2.0, description: "Day 7 streak login", total_after: 1532, tier_after: "Silver", timestamp: "2026-04-10T08:00:00Z" },
    { action: "successful_sale", final_points: 224, multiplier: 2.0, description: "Earned 224 pts for successful sale", total_after: 1512, tier_after: "Silver", timestamp: "2026-04-09T13:45:00Z" },
    { action: "listing_approved", final_points: 300, multiplier: 2.0, description: "Earned 300 pts for listing approved", total_after: 1288, tier_after: "Silver", timestamp: "2026-04-09T12:00:00Z" },
    { action: "list_shares", final_points: 400, multiplier: 2.0, description: "Earned 400 pts for list shares", total_after: 988, tier_after: "Silver", timestamp: "2026-04-09T11:30:00Z" },
  ],
};

const MOCK_LEADERBOARD = [
  { rank: 1, wallet: "0xA3f1a2b3...8c2D9f", total_points: 12400, tier: "Diamond", tier_color: "#B9F2FF", total_purchases: 24, total_volume_usd: 28500, streak_days: 31 },
  { rank: 2, wallet: "0x7B2e4c5d...1fA93e", total_points: 8900, tier: "Platinum", tier_color: "#E5E4E2", total_purchases: 18, total_volume_usd: 19200, streak_days: 15 },
  { rank: 3, wallet: "0xDEMO71a2...90ab", total_points: 2750, tier: "Gold", tier_color: "#FFD700", total_purchases: 7, total_volume_usd: 4850, streak_days: 8 },
  { rank: 4, wallet: "0xC9d43e7B...5a2F1c", total_points: 1850, tier: "Silver", tier_color: "#C0C0C0", total_purchases: 5, total_volume_usd: 3200, streak_days: 4 },
  { rank: 5, wallet: "0x5Fc29aB1...7dE834", total_points: 920, tier: "Silver", tier_color: "#C0C0C0", total_purchases: 3, total_volume_usd: 1500, streak_days: 2 },
  { rank: 6, wallet: "0xE1a86d0F...3bC912", total_points: 450, tier: "Bronze", tier_color: "#CD7F32", total_purchases: 2, total_volume_usd: 800, streak_days: 1 },
  { rank: 7, wallet: "0x3Dd74cE8...9fA201", total_points: 210, tier: "Bronze", tier_color: "#CD7F32", total_purchases: 1, total_volume_usd: 350, streak_days: 0 },
];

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

  if (!wallet) {
    navigate("/");
    return null;
  }

  const loyalty = MOCK_LOYALTY;
  const earnedIds = new Set(loyalty.achievements.map((a) => a.id));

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
              {loyalty.tier.perks.map((perk, i) => (
                <span key={i} className="rewards__perk">{perk}</span>
              ))}
            </div>
          </div>
        </div>

        {/* Progress to next tier */}
        <div className="rewards__progress-section">
          <div className="rewards__progress-header">
            <span className="text-small">{loyalty.tier.name}</span>
            <span className="text-small">{loyalty.next_tier.points_needed.toLocaleString()} pts to {loyalty.next_tier.next_tier}</span>
          </div>
          <div className="rewards__progress-bar">
            <div className="rewards__progress-fill" style={{ width: `${loyalty.next_tier.progress_pct}%`, background: loyalty.tier.color }} />
          </div>
          <div className="rewards__tier-dots">
            {TIER_ORDER.map((t) => (
              <span
                key={t}
                className={`rewards__tier-dot ${TIER_ORDER.indexOf(t) <= TIER_ORDER.indexOf(loyalty.tier.name) ? "rewards__tier-dot--active" : ""}`}
                style={TIER_ORDER.indexOf(t) <= TIER_ORDER.indexOf(loyalty.tier.name) ? { background: TIER_COLORS[t] } : {}}
              >
                {t[0]}
              </span>
            ))}
          </div>
        </div>

        {/* Stats row */}
        <div className="rewards__stats">
          <div className="summary-card">
            <div className="summary-card__label">Streak</div>
            <div className="summary-card__value">{loyalty.streak.days} days</div>
            <div className="rewards__multiplier">{loyalty.streak.multiplier}x multiplier</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Fee discount</div>
            <div className="summary-card__value summary-card__value--accent">{loyalty.tier.fee_discount_pct}%</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Total volume</div>
            <div className="summary-card__value">${loyalty.stats.total_volume_usd.toLocaleString()}</div>
          </div>
          <div className="summary-card">
            <div className="summary-card__label">Referrals</div>
            <div className="summary-card__value">{loyalty.stats.referral_count}</div>
          </div>
        </div>

        {/* Tabs */}
        <div className="portfolio__tabs">
          {[
            { id: "overview", label: "Points History" },
            { id: "achievements", label: "Achievements" },
            { id: "leaderboard", label: "Leaderboard" },
          ].map((tab) => (
            <button
              key={tab.id}
              className={`portfolio__tab ${activeTab === tab.id ? "portfolio__tab--active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Points History */}
        {activeTab === "overview" && (
          <div className="fade-in">
            <div className="rewards__history">
              {loyalty.recent_history.map((entry, i) => (
                <div key={i} className="rewards__history-item">
                  <div className="rewards__history-icon">{getActionIcon(entry.action)}</div>
                  <div className="rewards__history-info">
                    <span className="rewards__history-desc">{entry.description}</span>
                    <span className="rewards__history-time">
                      {new Date(entry.timestamp).toLocaleDateString()} · {entry.tier_after}
                    </span>
                  </div>
                  <div className="rewards__history-points">
                    <span className="rewards__history-amount">+{entry.final_points}</span>
                    {entry.multiplier > 1 && (
                      <span className="rewards__history-mult">{entry.multiplier}x</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Achievements */}
        {activeTab === "achievements" && (
          <div className="fade-in">
            <div className="rewards__achievements">
              {ALL_ACHIEVEMENTS.map((ach) => {
                const earned = earnedIds.has(ach.id);
                const earnedData = loyalty.achievements.find((a) => a.id === ach.id);
                return (
                  <div key={ach.id} className={`rewards__achievement ${earned ? "rewards__achievement--earned" : ""}`}>
                    <div className="rewards__achievement-icon">{earned ? "🏆" : "🔒"}</div>
                    <div className="rewards__achievement-info">
                      <span className="rewards__achievement-name">{ach.name}</span>
                      <span className="rewards__achievement-desc">{ach.desc}</span>
                      {earned && earnedData && (
                        <span className="rewards__achievement-date">
                          Earned {new Date(earnedData.earned_at).toLocaleDateString()}
                        </span>
                      )}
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
            <div className="portfolio__table">
              <div className="portfolio__table-header rewards__lb-row">
                <span>Rank</span>
                <span>Wallet</span>
                <span>Points</span>
                <span>Tier</span>
                <span>Volume</span>
                <span>Streak</span>
              </div>
              {MOCK_LEADERBOARD.map((user) => {
                const isYou = user.wallet.includes("DEMO");
                return (
                  <div
                    key={user.rank}
                    className={`portfolio__table-row rewards__lb-row ${isYou ? "rewards__lb-row--you" : ""}`}
                  >
                    <span className="rewards__lb-rank">
                      {user.rank <= 3 ? ["🥇", "🥈", "🥉"][user.rank - 1] : `#${user.rank}`}
                    </span>
                    <span className="text-mono" style={{ fontSize: "0.75rem" }}>
                      {user.wallet}
                      {isYou && <span className="rewards__lb-you-tag">You</span>}
                    </span>
                    <span style={{ fontWeight: 600 }}>{user.total_points.toLocaleString()}</span>
                    <span>
                      <span className="rewards__lb-tier" style={{ color: user.tier_color, borderColor: user.tier_color }}>
                        {user.tier}
                      </span>
                    </span>
                    <span>${user.total_volume_usd.toLocaleString()}</span>
                    <span>{user.streak_days}d</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
