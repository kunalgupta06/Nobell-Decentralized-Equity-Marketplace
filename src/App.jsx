import { BrowserRouter, Routes, Route } from "react-router-dom";
import { WalletProvider } from "./context/WalletContext";
import ConnectWallet from "./pages/ConnectWallet";
import SelectRole from "./pages/SelectRole";
import Marketplace from "./pages/Marketplace";

export default function App() {
  return (
    <WalletProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<ConnectWallet />} />
          <Route path="/select-role" element={<SelectRole />} />
          <Route path="/marketplace" element={<Marketplace />} />
        </Routes>
      </BrowserRouter>
    </WalletProvider>
  );
}
