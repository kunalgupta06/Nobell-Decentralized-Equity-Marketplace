"""
Taproot Assets Service
Implements the full Taproot Asset lifecycle on Bitcoin:

1. MINTING — CEO creates tokens representing company shares
2. SPARSE-MERKLE TREE — All assets stored in a tree structure anchored on-chain
3. OWNERSHIP TRACKING — Who owns what, with cryptographic proofs
4. TRANSFERS — Move tokens between wallets with proof updates
5. PROOF GENERATION — Generate Merkle inclusion proofs for ownership verification

In production: these operations call tapd (Taproot Assets Daemon) via gRPC.
For hackathon: implements the actual data structures and cryptography locally.
"""

import hashlib
import time
import json
import secrets
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Dict, Optional


# ══════════════════════════════════════════════════════════════════════════════
# SPARSE-MERKLE TREE
# ══════════════════════════════════════════════════════════════════════════════

class SparseMerkleTree:
    """
    Sparse-Merkle Tree for Taproot Assets.
    Each leaf represents an asset ownership entry.
    The root is anchored in a Bitcoin transaction (Taproot output).

    Key property: you can prove any leaf exists (inclusion proof)
    or does NOT exist (non-inclusion proof) efficiently.
    """

    def __init__(self):
        self.leaves = {}  # leaf_key -> leaf_hash
        self.root = None
        self._rebuild()

    def _hash(self, data):
        """SHA-256 hash"""
        if isinstance(data, str):
            data = data.encode()
        return hashlib.sha256(data).hexdigest()

    def _hash_pair(self, left, right):
        """Hash two nodes together (sorted for consistency)"""
        combined = min(left, right) + max(left, right)
        return self._hash(combined)

    def _rebuild(self):
        """Rebuild the tree from all leaves"""
        if not self.leaves:
            self.root = self._hash("empty_tree")
            return

        # Get all leaf hashes sorted by key
        sorted_leaves = sorted(self.leaves.items())
        current_level = [h for _, h in sorted_leaves]

        # Build tree bottom-up
        self._tree_levels = [current_level[:]]

        while len(current_level) > 1:
            next_level = []
            for i in range(0, len(current_level), 2):
                if i + 1 < len(current_level):
                    parent = self._hash_pair(current_level[i], current_level[i + 1])
                else:
                    # Odd node — hash with itself
                    parent = self._hash_pair(current_level[i], current_level[i])
                next_level.append(parent)
            current_level = next_level
            self._tree_levels.append(current_level[:])

        self.root = current_level[0]

    def insert(self, key, data_hash):
        """Insert or update a leaf"""
        self.leaves[key] = data_hash
        self._rebuild()
        return self.root

    def remove(self, key):
        """Remove a leaf"""
        if key in self.leaves:
            del self.leaves[key]
            self._rebuild()
        return self.root

    def get_proof(self, key):
        """
        Generate a Merkle inclusion proof for a specific leaf.
        Returns the leaf hash, the sibling hashes at each level, and the root.
        """
        if key not in self.leaves:
            return None

        leaf_hash = self.leaves[key]
        sorted_keys = sorted(self.leaves.keys())
        leaf_index = sorted_keys.index(key)

        proof_path = []
        current_index = leaf_index

        for level in self._tree_levels[:-1]:  # Skip the root level
            if len(level) <= 1:
                break

            # Find sibling
            if current_index % 2 == 0:
                # Left node — sibling is right
                sibling_index = current_index + 1
                if sibling_index < len(level):
                    proof_path.append(level[sibling_index])
                else:
                    proof_path.append(level[current_index])  # Hash with self
            else:
                # Right node — sibling is left
                sibling_index = current_index - 1
                proof_path.append(level[sibling_index])

            current_index = current_index // 2

        return {
            "leaf_hash": leaf_hash,
            "proof_path": proof_path,
            "merkle_root": self.root,
            "tree_depth": len(proof_path),
        }

    def verify_proof(self, leaf_hash, proof_path, expected_root):
        """Verify a Merkle inclusion proof"""
        current = leaf_hash
        for sibling in proof_path:
            current = self._hash_pair(current, sibling)
        return current == expected_root


# ══════════════════════════════════════════════════════════════════════════════
# TAPROOT ASSET DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class TaprootAsset:
    """Represents a minted Taproot Asset (a tokenized stock/share)"""
    asset_id: str
    asset_name: str
    asset_type: str  # "company_stock" or "peer_token"
    issuer_address: str
    total_supply: int
    genesis_tx_hash: str  # The Bitcoin transaction that anchors this asset
    genesis_timestamp: str
    metadata: dict = field(default_factory=dict)


@dataclass
class AssetBalance:
    """Tracks who owns how many tokens of a specific asset"""
    asset_id: str
    owner_address: str
    quantity: int
    leaf_key: str  # Key in the Sparse-Merkle Tree
    leaf_hash: str  # Hash stored in the tree
    last_updated: str = ""


@dataclass
class TransferRecord:
    """Record of a token transfer"""
    transfer_id: str
    asset_id: str
    from_address: str
    to_address: str
    quantity: int
    taproot_tx_hash: str  # Bitcoin transaction anchoring this transfer
    transfer_proof: str
    asset_proof: str  # Updated Merkle proof for new owner
    timestamp: str


@dataclass
class OwnershipCertificate:
    """Certificate proving ownership — what the seller uploads to the inspector"""
    asset_id: str
    owner_address: str
    quantity: int
    certificate_hash: str
    issuer_signature: str
    issued_at: str
    merkle_proof: dict  # The actual Merkle inclusion proof
    genesis_tx_hash: str = ""
    expires_at: str = ""


# ══════════════════════════════════════════════════════════════════════════════
# TAPROOT ASSETS ENGINE
# ══════════════════════════════════════════════════════════════════════════════

class TaprootAssetsEngine:
    """
    The main engine that manages all Taproot Assets.

    In production: this would be a wrapper around tapd gRPC calls.
    For hackathon: implements everything locally with real cryptography.
    """

    def __init__(self):
        self.assets = {}          # asset_id -> TaprootAsset
        self.balances = {}        # (asset_id, owner) -> AssetBalance
        self.transfers = []       # List of all transfers
        self.merkle_tree = SparseMerkleTree()

    def _hash(self, data):
        if isinstance(data, str):
            data = data.encode()
        return hashlib.sha256(data).hexdigest()

    def _make_leaf_key(self, asset_id, owner_address):
        """Create a unique key for the Merkle tree leaf"""
        return f"{asset_id}:{owner_address}"

    def _make_leaf_hash(self, asset_id, owner_address, quantity):
        """Create the hash stored at the Merkle tree leaf"""
        data = f"{asset_id}:{owner_address}:{quantity}:{int(time.time())}"
        return self._hash(data)

    def _simulate_bitcoin_tx(self):
        """Simulate a Bitcoin transaction hash (in production: actual on-chain tx)"""
        return f"tap_{secrets.token_hex(32)}"

    # ── MINTING ──────────────────────────────────────────────────────────

    def mint_asset(self, asset_name, asset_type, issuer_address, total_supply, metadata=None):
        """
        Mint a new Taproot Asset.
        This is what the CEO does to tokenize company shares.

        In production: calls tapd MintAsset RPC, which creates an on-chain
        Bitcoin transaction with the asset metadata embedded in a Taproot output.
        """
        asset_id = f"ASSET_{secrets.token_hex(6).upper()}"
        genesis_tx = self._simulate_bitcoin_tx()

        asset = TaprootAsset(
            asset_id=asset_id,
            asset_name=asset_name,
            asset_type=asset_type,
            issuer_address=issuer_address,
            total_supply=total_supply,
            genesis_tx_hash=genesis_tx,
            genesis_timestamp=datetime.now(timezone.utc).isoformat(),
            metadata=metadata or {},
        )
        self.assets[asset_id] = asset

        # Create initial balance — all tokens go to the issuer
        leaf_key = self._make_leaf_key(asset_id, issuer_address)
        leaf_hash = self._make_leaf_hash(asset_id, issuer_address, total_supply)

        balance = AssetBalance(
            asset_id=asset_id,
            owner_address=issuer_address,
            quantity=total_supply,
            leaf_key=leaf_key,
            leaf_hash=leaf_hash,
            last_updated=datetime.now(timezone.utc).isoformat(),
        )
        self.balances[(asset_id, issuer_address)] = balance

        # Insert into Merkle tree
        self.merkle_tree.insert(leaf_key, leaf_hash)

        return {
            "asset_id": asset_id,
            "asset_name": asset_name,
            "asset_type": asset_type,
            "total_supply": total_supply,
            "issuer": issuer_address,
            "genesis_tx_hash": genesis_tx,
            "merkle_root": self.merkle_tree.root,
            "status": "minted",
            "message": f"Successfully minted {total_supply} tokens of {asset_name}",
        }

    # ── TRANSFER ─────────────────────────────────────────────────────────

    def transfer(self, asset_id, from_address, to_address, quantity):
        """
        Transfer tokens from one wallet to another.

        This updates the Merkle tree:
        - Reduces sender's leaf (or removes if zero)
        - Creates/updates receiver's leaf
        - Recomputes the Merkle root
        - Generates transfer proof

        In production: calls tapd SendAsset RPC, which creates an on-chain
        Bitcoin transaction anchoring the new tree state.
        """
        # Validate
        if asset_id not in self.assets:
            return {"status": "error", "message": f"Asset {asset_id} does not exist"}

        sender_key = (asset_id, from_address)
        if sender_key not in self.balances:
            return {"status": "error", "message": f"{from_address} does not own any {asset_id}"}

        sender_balance = self.balances[sender_key]
        if sender_balance.quantity < quantity:
            return {
                "status": "error",
                "message": f"Insufficient balance: {from_address} has {sender_balance.quantity} but tried to send {quantity}"
            }

        # Record old root for the transfer proof
        old_root = self.merkle_tree.root

        # Update sender
        sender_balance.quantity -= quantity
        if sender_balance.quantity == 0:
            # Remove from tree
            self.merkle_tree.remove(sender_balance.leaf_key)
            del self.balances[sender_key]
        else:
            # Update leaf
            new_hash = self._make_leaf_hash(asset_id, from_address, sender_balance.quantity)
            sender_balance.leaf_hash = new_hash
            sender_balance.last_updated = datetime.now(timezone.utc).isoformat()
            self.merkle_tree.insert(sender_balance.leaf_key, new_hash)

        # Update receiver
        receiver_key = (asset_id, to_address)
        if receiver_key in self.balances:
            receiver_balance = self.balances[receiver_key]
            receiver_balance.quantity += quantity
            new_hash = self._make_leaf_hash(asset_id, to_address, receiver_balance.quantity)
            receiver_balance.leaf_hash = new_hash
            receiver_balance.last_updated = datetime.now(timezone.utc).isoformat()
            self.merkle_tree.insert(receiver_balance.leaf_key, new_hash)
        else:
            leaf_key = self._make_leaf_key(asset_id, to_address)
            leaf_hash = self._make_leaf_hash(asset_id, to_address, quantity)
            receiver_balance = AssetBalance(
                asset_id=asset_id,
                owner_address=to_address,
                quantity=quantity,
                leaf_key=leaf_key,
                leaf_hash=leaf_hash,
                last_updated=datetime.now(timezone.utc).isoformat(),
            )
            self.balances[receiver_key] = receiver_balance
            self.merkle_tree.insert(leaf_key, leaf_hash)

        # Generate transfer record
        taproot_tx = self._simulate_bitcoin_tx()
        transfer_proof = self._hash(f"transfer:{old_root}:{self.merkle_tree.root}:{taproot_tx}")
        asset_proof = self._hash(f"asset:{asset_id}:{to_address}:{quantity}:{self.merkle_tree.root}")

        transfer_id = f"TXF_{secrets.token_hex(8).upper()}"
        record = TransferRecord(
            transfer_id=transfer_id,
            asset_id=asset_id,
            from_address=from_address,
            to_address=to_address,
            quantity=quantity,
            taproot_tx_hash=taproot_tx,
            transfer_proof=transfer_proof,
            asset_proof=asset_proof,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        self.transfers.append(record)

        # Get the new Merkle proof for the receiver
        receiver_proof = self.merkle_tree.get_proof(receiver_balance.leaf_key)

        return {
            "transfer_id": transfer_id,
            "asset_id": asset_id,
            "asset_name": self.assets[asset_id].asset_name,
            "from": from_address,
            "to": to_address,
            "quantity": quantity,
            "taproot_tx_hash": taproot_tx,
            "transfer_proof": transfer_proof,
            "asset_proof": asset_proof,
            "old_merkle_root": old_root,
            "new_merkle_root": self.merkle_tree.root,
            "receiver_merkle_proof": receiver_proof,
            "status": "completed",
            "message": f"Transferred {quantity} tokens of {self.assets[asset_id].asset_name} from {from_address[:20]}... to {to_address[:20]}...",
        }

    # ── OWNERSHIP PROOF & CERTIFICATE ────────────────────────────────────

    def get_ownership_proof(self, asset_id, owner_address):
        """
        Generate a complete ownership proof for the inspector.
        This is what the seller uploads when creating a listing.
        """
        key = (asset_id, owner_address)
        if key not in self.balances:
            return {"status": "error", "message": f"{owner_address} does not own any {asset_id}"}

        balance = self.balances[key]
        merkle_proof = self.merkle_tree.get_proof(balance.leaf_key)

        if not merkle_proof:
            return {"status": "error", "message": "Could not generate Merkle proof"}

        return {
            "asset_id": asset_id,
            "asset_name": self.assets[asset_id].asset_name,
            "owner_address": owner_address,
            "quantity": balance.quantity,
            "merkle_proof": merkle_proof,
            "merkle_root": self.merkle_tree.root,
            "genesis_tx_hash": self.assets[asset_id].genesis_tx_hash,
            "status": "verified",
        }

    def generate_certificate(self, asset_id, owner_address):
        """
        Generate an ownership certificate for the inspector.
        This includes both the certificate data and the Merkle proof.
        """
        key = (asset_id, owner_address)
        if key not in self.balances:
            return {"status": "error", "message": f"{owner_address} does not own any {asset_id}"}

        balance = self.balances[key]
        asset = self.assets[asset_id]
        merkle_proof = self.merkle_tree.get_proof(balance.leaf_key)
        issued_at = datetime.now(timezone.utc).isoformat()

        # Build certificate
        core_data = f"{asset_id}:{owner_address}:{balance.quantity}:{issued_at}"
        cert_hash = self._hash(core_data)
        issuer_sig = self._hash(f"signed_by_{asset.issuer_address}:{cert_hash}")

        certificate = {
            "asset_id": asset_id,
            "owner_address": owner_address,
            "quantity": balance.quantity,
            "issued_at": issued_at,
            "certificate_hash": cert_hash,
            "issuer_signature": issuer_sig,
        }

        return {
            "certificate": certificate,
            "merkle_proof": merkle_proof,
            "asset_info": {
                "asset_name": asset.asset_name,
                "asset_type": asset.asset_type,
                "total_supply": asset.total_supply,
                "genesis_tx_hash": asset.genesis_tx_hash,
                "issuer": asset.issuer_address,
            },
            "merkle_root": self.merkle_tree.root,
            "status": "generated",
        }

    # ── QUERIES ──────────────────────────────────────────────────────────

    def get_balance(self, asset_id, owner_address):
        """Check how many tokens an address owns"""
        key = (asset_id, owner_address)
        if key in self.balances:
            return {"asset_id": asset_id, "owner": owner_address, "quantity": self.balances[key].quantity}
        return {"asset_id": asset_id, "owner": owner_address, "quantity": 0}

    def get_asset_info(self, asset_id):
        """Get full info about a minted asset"""
        if asset_id not in self.assets:
            return {"status": "error", "message": f"Asset {asset_id} not found"}

        asset = self.assets[asset_id]
        holders = []
        for (aid, addr), bal in self.balances.items():
            if aid == asset_id:
                holders.append({"address": addr, "quantity": bal.quantity})

        return {
            "asset_id": asset.asset_id,
            "asset_name": asset.asset_name,
            "asset_type": asset.asset_type,
            "total_supply": asset.total_supply,
            "issuer": asset.issuer_address,
            "genesis_tx_hash": asset.genesis_tx_hash,
            "genesis_timestamp": asset.genesis_timestamp,
            "merkle_root": self.merkle_tree.root,
            "holders": holders,
            "total_holders": len(holders),
            "metadata": asset.metadata,
        }

    def get_all_assets(self):
        """List all minted assets"""
        result = []
        for asset in self.assets.values():
            holders = sum(1 for (aid, _) in self.balances if aid == asset.asset_id)
            result.append({
                "asset_id": asset.asset_id,
                "asset_name": asset.asset_name,
                "asset_type": asset.asset_type,
                "total_supply": asset.total_supply,
                "issuer": asset.issuer_address,
                "holders": holders,
                "genesis_tx_hash": asset.genesis_tx_hash,
            })
        return result

    def get_transfer_history(self, asset_id=None, address=None):
        """Get transfer history, optionally filtered"""
        records = self.transfers
        if asset_id:
            records = [r for r in records if r.asset_id == asset_id]
        if address:
            records = [r for r in records if r.from_address == address or r.to_address == address]

        return [{
            "transfer_id": r.transfer_id,
            "asset_id": r.asset_id,
            "from": r.from_address,
            "to": r.to_address,
            "quantity": r.quantity,
            "taproot_tx_hash": r.taproot_tx_hash,
            "timestamp": r.timestamp,
        } for r in records]

    def verify_ownership(self, asset_id, owner_address, claimed_quantity):
        """
        Verify that someone owns what they claim.
        Used by the inspector before approving a listing.
        """
        key = (asset_id, owner_address)
        if key not in self.balances:
            return {
                "verified": False,
                "message": f"{owner_address} does not own any tokens of {asset_id}",
            }

        actual = self.balances[key].quantity
        if actual < claimed_quantity:
            return {
                "verified": False,
                "message": f"{owner_address} owns {actual} tokens but claims {claimed_quantity}",
                "actual_quantity": actual,
                "claimed_quantity": claimed_quantity,
            }

        # Verify Merkle proof
        proof = self.merkle_tree.get_proof(self.balances[key].leaf_key)
        if not proof:
            return {"verified": False, "message": "Merkle proof generation failed"}

        proof_valid = self.merkle_tree.verify_proof(
            proof["leaf_hash"], proof["proof_path"], proof["merkle_root"]
        )

        return {
            "verified": proof_valid,
            "message": "Ownership verified" if proof_valid else "Merkle proof verification failed",
            "owner": owner_address,
            "asset_id": asset_id,
            "quantity": actual,
            "merkle_root": self.merkle_tree.root,
            "proof_depth": proof["tree_depth"],
        }


# ══════════════════════════════════════════════════════════════════════════════
# GLOBAL ENGINE INSTANCE
# ══════════════════════════════════════════════════════════════════════════════

engine = TaprootAssetsEngine()