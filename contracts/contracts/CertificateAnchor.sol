// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// @notice Anchors certificate Merkle roots on-chain; verification uses SHA-256 + sorted pairs (matches `backend/services/merkle.py`).
contract CertificateAnchor is AccessControl {
    bytes32 public constant ANCHOR_ROLE = keccak256("ANCHOR_ROLE");

    mapping(bytes32 merkleRoot => uint256 timestamp) public anchoredRoots;

    event BatchAnchored(bytes32 indexed merkleRoot, uint256 timestamp);

    error CertificateAnchor__RootAlreadyAnchored(bytes32 merkleRoot);

    constructor(address admin) {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(ANCHOR_ROLE, admin);
    }

    /// @dev Records a batch root at `block.timestamp` (once per root).
    function anchorBatch(bytes32 merkleRoot) external onlyRole(ANCHOR_ROLE) {
        if (anchoredRoots[merkleRoot] != 0) revert CertificateAnchor__RootAlreadyAnchored(merkleRoot);
        anchoredRoots[merkleRoot] = block.timestamp;
        emit BatchAnchored(merkleRoot, block.timestamp);
    }

    /// @dev Same walk as Python `verify_proof`: repeatedly `SHA256(sorted(computed, sibling)))`.
    function verifyCertificate(bytes32 leaf, bytes32 root, bytes32[] calldata proof) external view returns (bool) {
        bytes32 computed = leaf;
        for (uint256 i = 0; i < proof.length; ++i) {
            computed = _hashPairSha256(computed, proof[i]);
        }
        return computed == root;
    }

    /// @notice Ethereum precompile 0x02 — SHA-256 over `abi.encodePacked` of sorted pair (lexicographic `bytes32`).
    function _hashPairSha256(bytes32 a, bytes32 b) private view returns (bytes32 hash) {
        bytes memory data;
        if (uint256(a) <= uint256(b)) {
            data = abi.encodePacked(a, b);
        } else {
            data = abi.encodePacked(b, a);
        }
        assembly ("memory-safe") {
            if iszero(staticcall(gas(), 2, add(data, 32), mload(data), 0x00, 32)) {
                revert(0, 0)
            }
            hash := mload(0x00)
        }
    }
}
