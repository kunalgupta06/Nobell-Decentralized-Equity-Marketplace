// Each adapter exports an object with a connect() method
// that returns { address, type, raw }

const MetaMaskAdapter = {
  id: "metamask",
  name: "MetaMask",
  type: "evm",
  icon: "metamask",   // used by UI to pick the right icon
  available: () => typeof window !== "undefined" && Boolean(window.ethereum),

  connect: async () => {
    if (!window.ethereum) {
      throw new Error("MetaMask is not installed. Please install the MetaMask browser extension.");
    }

    const accounts = await window.ethereum.request({
      method: "eth_requestAccounts",
    });

    if (!accounts || accounts.length === 0) {
      throw new Error("No accounts found. Please unlock MetaMask and try again.");
    }

    return {
      address: accounts[0],
      type: "evm",
      raw: { provider: window.ethereum, chainId: await window.ethereum.request({ method: "eth_chainId" }) },
    };
  },
};

export default MetaMaskAdapter;
