// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {IERC1155} from "@openzeppelin/contracts/token/ERC1155/IERC1155.sol";
import {ERC1155Holder} from "@openzeppelin/contracts/token/ERC1155/utils/ERC1155Holder.sol";

/// @title NoBell marketplace — escrowed ERC-1155 listings, inspector approval, servicer release after payment.
contract Marketplace is AccessControl, ReentrancyGuard, ERC1155Holder {
    bytes32 public constant INSPECTOR_ROLE = keccak256("INSPECTOR_ROLE");
    bytes32 public constant SERVICER_ROLE = keccak256("SERVICER_ROLE");

    enum ListingType {
        Primary,
        Secondary
    }

    enum ListingStatus {
        PendingInspector,
        Active,
        Rejected,
        Sold,
        Cancelled
    }

    struct Listing {
        uint256 tokenId;
        address seller;
        uint256 amount;
        uint256 pricePerShareSats;
        ListingType listingType;
        ListingStatus status;
    }

    IERC1155 public immutable shareToken;

    uint256 private _nextListingId = 1;
    mapping(uint256 listingId => Listing) private _listings;

    event ListingCreated(
        uint256 indexed listingId,
        uint256 indexed tokenId,
        address indexed seller,
        uint256 amount,
        uint256 pricePerShareSats,
        ListingType listingType
    );
    event ListingApproved(uint256 indexed listingId);
    event ListingRejected(uint256 indexed listingId);
    event SharesReleased(uint256 indexed listingId, address indexed buyer, uint256 amount);
    event ListingCancelled(uint256 indexed listingId);

    error Marketplace__BadStatus(uint256 listingId, ListingStatus have);
    error Marketplace__NotAuthorized(uint256 listingId, address caller);

    constructor(address shareToken_, address admin) {
        shareToken = IERC1155(shareToken_);
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(INSPECTOR_ROLE, admin);
        _grantRole(SERVICER_ROLE, admin);
    }

    function nextListingId() external view returns (uint256) {
        return _nextListingId;
    }

    function getListing(uint256 listingId) external view returns (Listing memory) {
        return _listings[listingId];
    }

    /// @notice Pulls `amount` of `tokenId` from `msg.sender` into this contract (escrow).
    function createListing(
        uint256 tokenId,
        uint256 amount,
        uint256 pricePerShareSats,
        ListingType listingType
    ) external nonReentrant returns (uint256 listingId) {
        listingId = _nextListingId++;
        _listings[listingId] = Listing({
            tokenId: tokenId,
            seller: msg.sender,
            amount: amount,
            pricePerShareSats: pricePerShareSats,
            listingType: listingType,
            status: ListingStatus.PendingInspector
        });
        shareToken.safeTransferFrom(msg.sender, address(this), tokenId, amount, "");
        emit ListingCreated(listingId, tokenId, msg.sender, amount, pricePerShareSats, listingType);
    }

    function approveListing(uint256 listingId) external onlyRole(INSPECTOR_ROLE) {
        Listing storage li = _listings[listingId];
        if (li.status != ListingStatus.PendingInspector) revert Marketplace__BadStatus(listingId, li.status);
        li.status = ListingStatus.Active;
        emit ListingApproved(listingId);
    }

    function rejectListing(uint256 listingId) external onlyRole(INSPECTOR_ROLE) nonReentrant {
        Listing storage li = _listings[listingId];
        if (li.status != ListingStatus.PendingInspector) revert Marketplace__BadStatus(listingId, li.status);
        li.status = ListingStatus.Rejected;
        shareToken.safeTransferFrom(address(this), li.seller, li.tokenId, li.amount, "");
        emit ListingRejected(listingId);
    }

    /// @notice After Lightning settlement, servicer releases escrowed shares to the buyer.
    function releaseShares(uint256 listingId, address buyer) external onlyRole(SERVICER_ROLE) nonReentrant {
        Listing storage li = _listings[listingId];
        if (li.status != ListingStatus.Active) revert Marketplace__BadStatus(listingId, li.status);
        uint256 amt = li.amount;
        li.status = ListingStatus.Sold;
        shareToken.safeTransferFrom(address(this), buyer, li.tokenId, amt, "");
        emit SharesReleased(listingId, buyer, amt);
    }

    /// @notice Pending: seller may cancel. Active: servicer may cancel (returns shares to seller).
    function cancelListing(uint256 listingId) external nonReentrant {
        Listing storage li = _listings[listingId];
        if (li.seller == address(0)) revert Marketplace__NotAuthorized(listingId, msg.sender);
        if (
            li.status == ListingStatus.Sold || li.status == ListingStatus.Rejected
                || li.status == ListingStatus.Cancelled
        ) {
            revert Marketplace__BadStatus(listingId, li.status);
        }
        if (li.status == ListingStatus.PendingInspector) {
            if (msg.sender != li.seller) revert Marketplace__NotAuthorized(listingId, msg.sender);
        } else if (li.status == ListingStatus.Active) {
            if (!hasRole(SERVICER_ROLE, msg.sender)) revert Marketplace__NotAuthorized(listingId, msg.sender);
        }
        li.status = ListingStatus.Cancelled;
        shareToken.safeTransferFrom(address(this), li.seller, li.tokenId, li.amount, "");
        emit ListingCancelled(listingId);
    }

    function supportsInterface(bytes4 interfaceId) public view virtual override(ERC1155Holder, AccessControl) returns (bool) {
        return super.supportsInterface(interfaceId);
    }
}
