// Placeholder adapter for Lightning / LND wallet connection.
// Implements the same interface as MetaMaskAdapter.
// Replace the connect() body once LND / WebLN integration is ready.

const LightningAdapter = {
  id: "lightning",
  name: "Lightning",
  type: "lightning",
  icon: "lightning",
  available: () => typeof window !== "undefined" && Boolean(window.webln),

  connect: async () => {
    // WebLN is the standard browser API for Lightning wallets
    // (Alby, Zeus, etc.) — similar to window.ethereum for EVM.
    if (!window.webln) {
      throw new Error(
        "No Lightning wallet detected. Install a WebLN-compatible wallet like Alby."
      );
    }

    await window.webln.enable();
    const info = await window.webln.getInfo();

    return {
      address: info.node.pubkey,
      type: "lightning",
      raw: { webln: window.webln, alias: info.node.alias || "" },
    };
  },
};

export default LightningAdapter;
