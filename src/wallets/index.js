import MetaMaskAdapter from "./MetaMaskAdapter";
import LightningAdapter from "./LightningAdapter";

// Add new wallet adapters here — the Connect page will pick them up automatically.
// Order determines display order on the connect screen.
const walletRegistry = [MetaMaskAdapter, LightningAdapter];

export default walletRegistry;
