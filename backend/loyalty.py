"""
Loyalty Points Service for NoBell
Every user action earns points. Points determine tier. Tiers unlock perks.

POINTS TABLE:
  Action                    | Points
  --------------------------+--------
  Sign up                   | 100
  Complete first purchase   | 500
  Every purchase            | 50 + (amount_usd * 0.1)
  List shares for sale      | 200
  Successful sale           | 100 + (amount_usd * 0.05)
  Refer a user              | 300
  Get listing approved      | 150
  Daily login               | 10
  Complete profile          | 50
  First Lightning payment   | 250
  Verify ownership (Merkle) | 100

TIERS:
  Bronze   | 0 - 499 pts     | Base perks
  Silver   | 500 - 1999 pts  | 5% fee discount
  Gold     | 2000 - 4999 pts | 10% fee discount + priority inspector
  Platinum | 5000 - 9999 pts | 15% fee discount + early access
  Diamond  | 10000+ pts      | 20% fee discount + VIP support

STREAK BONUS: consecutive daily logins multiply points
  3-day streak  = 1.5x
  7-day streak  = 2x
  30-day streak = 3x
"""

from datetime import datetime, timezone, timedelta
from typing import Optional


# ── Tier definitions ─────────────────────────────────────────────────────────

TIERS = [
    {"name": "Bronze", "min_points": 0, "fee_discount_pct": 0, "color": "#CD7F32", "perks": ["Base marketplace access"]},
    {"name": "Silver", "min_points": 500, "fee_discount_pct": 5, "color": "#C0C0C0", "perks": ["5% fee discount", "Silver badge"]},
    {"name": "Gold", "min_points": 2000, "fee_discount_pct": 10, "color": "#FFD700", "perks": ["10% fee discount", "Priority inspector review", "Gold badge"]},
    {"name": "Platinum", "min_points": 5000, "fee_discount_pct": 15, "color": "#E5E4E2", "perks": ["15% fee discount", "Early access to listings", "Platinum badge"]},
    {"name": "Diamond", "min_points": 10000, "fee_discount_pct": 20, "color": "#B9F2FF", "perks": ["20% fee discount", "VIP support", "Diamond badge", "Exclusive drops"]},
]

# ── Point values per action ──────────────────────────────────────────────────

POINT_VALUES = {
    "signup": 100,
    "first_purchase": 500,
    "purchase": 50,          # + amount_usd * 0.1
    "list_shares": 200,
    "successful_sale": 100,  # + amount_usd * 0.05
    "referral": 300,
    "listing_approved": 150,
    "daily_login": 10,
    "complete_profile": 50,
    "first_lightning": 250,
    "verify_ownership": 100,
}

# ── Streak multipliers ───────────────────────────────────────────────────────

STREAK_MULTIPLIERS = [
    (30, 3.0),
    (7, 2.0),
    (3, 1.5),
    (1, 1.0),
]


# ── In-memory storage (use MongoDB in production) ────────────────────────────

_user_points = {}      # wallet -> {total_points, tier, history, streak, last_login, achievements}


def _get_user_data(wallet):
    wallet = wallet.lower()
    if wallet not in _user_points:
        _user_points[wallet] = {
            "wallet": wallet,
            "total_points": 0,
            "tier": TIERS[0],
            "tier_name": "Bronze",
            "history": [],
            "streak_days": 0,
            "last_login_date": None,
            "achievements": [],
            "total_purchases": 0,
            "total_sales": 0,
            "total_volume_usd": 0,
            "referral_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    return _user_points[wallet]


def _calculate_tier(total_points):
    """Determine tier based on total points"""
    current_tier = TIERS[0]
    for tier in TIERS:
        if total_points >= tier["min_points"]:
            current_tier = tier
    return current_tier


def _get_streak_multiplier(streak_days):
    """Get point multiplier based on login streak"""
    for min_days, multiplier in STREAK_MULTIPLIERS:
        if streak_days >= min_days:
            return multiplier
    return 1.0


def _next_tier_info(total_points):
    """How far to the next tier"""
    for tier in TIERS:
        if total_points < tier["min_points"]:
            return {
                "next_tier": tier["name"],
                "points_needed": tier["min_points"] - total_points,
                "progress_pct": round((total_points / tier["min_points"]) * 100, 1),
            }
    return {"next_tier": "Max tier reached", "points_needed": 0, "progress_pct": 100}


# ── Core functions ───────────────────────────────────────────────────────────

def award_points(wallet, action, amount_usd=0, description=None):
    """
    Award points for an action.
    Returns the points awarded and updated user data.
    """
    user = _get_user_data(wallet)

    # Calculate base points
    base_points = POINT_VALUES.get(action, 0)

    # Add amount-based bonus for purchases and sales
    if action == "purchase" and amount_usd > 0:
        base_points += int(amount_usd * 0.1)
    elif action == "successful_sale" and amount_usd > 0:
        base_points += int(amount_usd * 0.05)

    # Apply streak multiplier
    multiplier = _get_streak_multiplier(user["streak_days"])
    final_points = int(base_points * multiplier)

    # Update totals
    user["total_points"] += final_points
    user["tier"] = _calculate_tier(user["total_points"])
    user["tier_name"] = user["tier"]["name"]

    # Track volume
    if action in ("purchase", "first_purchase"):
        user["total_purchases"] += 1
        user["total_volume_usd"] += amount_usd
    elif action == "successful_sale":
        user["total_sales"] += 1
        user["total_volume_usd"] += amount_usd
    elif action == "referral":
        user["referral_count"] += 1

    # Add to history
    record = {
        "action": action,
        "base_points": base_points,
        "multiplier": multiplier,
        "final_points": final_points,
        "description": description or f"Earned {final_points} pts for {action.replace('_', ' ')}",
        "amount_usd": amount_usd,
        "total_after": user["total_points"],
        "tier_after": user["tier_name"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    user["history"].append(record)

    # Check for achievements
    _check_achievements(user, action)

    return {
        "points_awarded": final_points,
        "base_points": base_points,
        "multiplier": multiplier,
        "total_points": user["total_points"],
        "tier": user["tier_name"],
        "tier_color": user["tier"]["color"],
        "fee_discount_pct": user["tier"]["fee_discount_pct"],
        "streak_days": user["streak_days"],
    }


def record_daily_login(wallet):
    """Track daily login and update streak"""
    user = _get_user_data(wallet)
    today = datetime.now(timezone.utc).date()

    if user["last_login_date"]:
        last_login = datetime.fromisoformat(user["last_login_date"]).date()
        diff = (today - last_login).days

        if diff == 1:
            user["streak_days"] += 1
        elif diff > 1:
            user["streak_days"] = 1
        # diff == 0 means already logged in today, no change
    else:
        user["streak_days"] = 1

    user["last_login_date"] = today.isoformat()

    # Award daily login points
    result = award_points(wallet, "daily_login", description=f"Day {user['streak_days']} streak login")
    result["streak_days"] = user["streak_days"]
    result["streak_multiplier"] = _get_streak_multiplier(user["streak_days"])

    return result


def get_user_loyalty(wallet):
    """Get complete loyalty profile for a user"""
    user = _get_user_data(wallet)
    tier = user["tier"]
    next_tier = _next_tier_info(user["total_points"])

    return {
        "wallet": user["wallet"],
        "total_points": user["total_points"],
        "tier": {
            "name": tier["name"],
            "color": tier["color"],
            "fee_discount_pct": tier["fee_discount_pct"],
            "perks": tier["perks"],
        },
        "next_tier": next_tier,
        "streak": {
            "days": user["streak_days"],
            "multiplier": _get_streak_multiplier(user["streak_days"]),
        },
        "stats": {
            "total_purchases": user["total_purchases"],
            "total_sales": user["total_sales"],
            "total_volume_usd": round(user["total_volume_usd"], 2),
            "referral_count": user["referral_count"],
        },
        "achievements": user["achievements"],
        "recent_history": user["history"][-10:],  # Last 10 actions
        "member_since": user["created_at"],
    }


def get_points_history(wallet, limit=50):
    """Get points history for a user"""
    user = _get_user_data(wallet)
    return {
        "wallet": user["wallet"],
        "total_points": user["total_points"],
        "tier": user["tier_name"],
        "history": user["history"][-limit:],
    }


def get_leaderboard(limit=20):
    """Get top users by points"""
    sorted_users = sorted(
        _user_points.values(),
        key=lambda u: u["total_points"],
        reverse=True,
    )[:limit]

    return {
        "leaderboard": [
            {
                "rank": i + 1,
                "wallet": u["wallet"][:12] + "..." + u["wallet"][-6:] if len(u["wallet"]) > 20 else u["wallet"],
                "total_points": u["total_points"],
                "tier": u["tier_name"],
                "tier_color": u["tier"]["color"],
                "total_purchases": u["total_purchases"],
                "total_volume_usd": round(u["total_volume_usd"], 2),
                "streak_days": u["streak_days"],
            }
            for i, u in enumerate(sorted_users)
        ],
        "total_users": len(_user_points),
    }


def get_fee_discount(wallet):
    """Get the fee discount for a user based on their tier"""
    user = _get_user_data(wallet)
    return {
        "wallet": user["wallet"],
        "tier": user["tier_name"],
        "fee_discount_pct": user["tier"]["fee_discount_pct"],
        "total_points": user["total_points"],
    }


# ── Achievements ─────────────────────────────────────────────────────────────

ACHIEVEMENTS = [
    {"id": "first_blood", "name": "First Blood", "desc": "Make your first purchase", "condition": lambda u: u["total_purchases"] >= 1, "bonus_points": 100},
    {"id": "whale", "name": "Whale", "desc": "Total volume exceeds $10,000", "condition": lambda u: u["total_volume_usd"] >= 10000, "bonus_points": 500},
    {"id": "streak_7", "name": "Week Warrior", "desc": "7-day login streak", "condition": lambda u: u["streak_days"] >= 7, "bonus_points": 200},
    {"id": "streak_30", "name": "Dedicated", "desc": "30-day login streak", "condition": lambda u: u["streak_days"] >= 30, "bonus_points": 1000},
    {"id": "seller_5", "name": "Active Seller", "desc": "Complete 5 sales", "condition": lambda u: u["total_sales"] >= 5, "bonus_points": 300},
    {"id": "referrer", "name": "Networker", "desc": "Refer 3 users", "condition": lambda u: u["referral_count"] >= 3, "bonus_points": 500},
    {"id": "diversified", "name": "Diversified", "desc": "Own tokens from 5 different companies", "condition": lambda u: u["total_purchases"] >= 5, "bonus_points": 250},
    {"id": "diamond", "name": "Diamond Hands", "desc": "Reach Diamond tier", "condition": lambda u: u["total_points"] >= 10000, "bonus_points": 1000},
]


def _check_achievements(user, action):
    """Check and award any new achievements"""
    earned_ids = {a["id"] for a in user["achievements"]}
    for ach in ACHIEVEMENTS:
        if ach["id"] not in earned_ids and ach["condition"](user):
            user["achievements"].append({
                "id": ach["id"],
                "name": ach["name"],
                "description": ach["desc"],
                "bonus_points": ach["bonus_points"],
                "earned_at": datetime.now(timezone.utc).isoformat(),
            })
            # Award bonus points for achievement
            user["total_points"] += ach["bonus_points"]
            user["tier"] = _calculate_tier(user["total_points"])
            user["tier_name"] = user["tier"]["name"]
            user["history"].append({
                "action": "achievement",
                "base_points": ach["bonus_points"],
                "multiplier": 1.0,
                "final_points": ach["bonus_points"],
                "description": f"Achievement unlocked: {ach['name']} — {ach['desc']}",
                "amount_usd": 0,
                "total_after": user["total_points"],
                "tier_after": user["tier_name"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })