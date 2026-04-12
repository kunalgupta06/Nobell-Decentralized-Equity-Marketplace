// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ERC1155} from "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// @title NoBell share token — one ERC-1155 `tokenId` per company.
contract ShareToken is ERC1155, AccessControl {
    bytes32 public constant STARTUP_ROLE = keccak256("STARTUP_ROLE");

    mapping(uint256 tokenId => address) public companyOwner;
    mapping(uint256 tokenId => string) private _tokenURIs;

    error ShareToken__TokenAlreadyExists(uint256 tokenId);

    constructor(address defaultAdmin) ERC1155("") {
        _grantRole(DEFAULT_ADMIN_ROLE, defaultAdmin);
        _grantRole(STARTUP_ROLE, defaultAdmin);
    }

    function mintNewCompany(
        uint256 tokenId,
        address owner,
        uint256 supply,
        string memory tokenURI_
    ) external onlyRole(STARTUP_ROLE) {
        if (companyOwner[tokenId] != address(0)) revert ShareToken__TokenAlreadyExists(tokenId);
        companyOwner[tokenId] = owner;
        _tokenURIs[tokenId] = tokenURI_;
        _mint(owner, tokenId, supply, "");
    }

    function uri(uint256 tokenId) public view override returns (string memory) {
        return _tokenURIs[tokenId];
    }

    function supportsInterface(bytes4 interfaceId) public view virtual override(ERC1155, AccessControl) returns (bool) {
        return super.supportsInterface(interfaceId);
    }
}
