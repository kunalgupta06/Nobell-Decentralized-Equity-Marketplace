const { expect } = require("chai");
const { ethers } = require("hardhat");
const crypto = require("crypto");

/** Same as `hash_pair` in backend/services/merkle.py */
function hashPairBytes32(a32, b32) {
  const a = Buffer.from(a32.replace(/^0x/, ""), "hex");
  const b = Buffer.from(b32.replace(/^0x/, ""), "hex");
  const pair = Buffer.compare(a, b) <= 0 ? Buffer.concat([a, b]) : Buffer.concat([b, a]);
  return "0x" + crypto.createHash("sha256").update(pair).digest("hex");
}

describe("CertificateAnchor", function () {
  it("empty proof: root must equal leaf", async function () {
    const [a] = await ethers.getSigners();
    const C = await ethers.getContractFactory("CertificateAnchor");
    const c = await C.deploy(await a.getAddress());
    await c.waitForDeployment();
    const leaf = ethers.hexlify(ethers.randomBytes(32));
    expect(await c.verifyCertificate(leaf, leaf, [])).to.equal(true);
  });

  it("single sibling step matches Python sorted SHA-256", async function () {
    const [a] = await ethers.getSigners();
    const C = await ethers.getContractFactory("CertificateAnchor");
    const c = await C.deploy(await a.getAddress());
    await c.waitForDeployment();

    const leaf = ethers.hexlify(ethers.randomBytes(32));
    const sib = ethers.hexlify(ethers.randomBytes(32));
    const root = hashPairBytes32(leaf, sib);
    expect(await c.verifyCertificate(leaf, root, [sib])).to.equal(true);
  });
});
