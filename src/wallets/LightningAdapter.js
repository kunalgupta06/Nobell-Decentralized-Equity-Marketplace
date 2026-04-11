const LightningAdapter = {
  id: "lightning",
  name: "Lightning",
  type: "lightning",
  icon: "lightning",
  available: () => typeof window !== "undefined" && Boolean(window.webln),

  connect: async () => {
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
