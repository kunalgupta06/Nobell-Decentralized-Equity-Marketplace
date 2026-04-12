/**
 * Deploy ShareToken → CertificateAnchor → Marketplace(shareToken).
 * Constructor on each contract grants the deployer the roles needed for hackathon setup.
 */
async function main() {
  const [deployer] = await ethers.getSigners();
  const deployerAddress = await deployer.getAddress();
  console.log("Deployer:", deployerAddress);

  const ShareToken = await ethers.getContractFactory("ShareToken");
  const shareToken = await ShareToken.deploy(deployerAddress);
  await shareToken.waitForDeployment();
  const shareTokenAddress = await shareToken.getAddress();
  console.log("ShareToken:", shareTokenAddress);

  const CertificateAnchor = await ethers.getContractFactory("CertificateAnchor");
  const certificateAnchor = await CertificateAnchor.deploy(deployerAddress);
  await certificateAnchor.waitForDeployment();
  const certificateAnchorAddress = await certificateAnchor.getAddress();
  console.log("CertificateAnchor:", certificateAnchorAddress);

  const Marketplace = await ethers.getContractFactory("Marketplace");
  const marketplace = await Marketplace.deploy(shareTokenAddress, deployerAddress);
  await marketplace.waitForDeployment();
  const marketplaceAddress = await marketplace.getAddress();
  console.log("Marketplace:", marketplaceAddress);

  console.log("\nDone. Set backend .env:");
  console.log(`SHARE_TOKEN_ADDRESS=${shareTokenAddress}`);
  console.log(`MARKETPLACE_ADDRESS=${marketplaceAddress}`);
  console.log(`CERTIFICATE_ANCHOR_ADDRESS=${certificateAnchorAddress}`);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
