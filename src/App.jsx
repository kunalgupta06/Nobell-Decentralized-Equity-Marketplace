import { BrowserRouter, Routes, Route } from "react-router-dom";
import { WalletProvider } from "./context/WalletContext";
import ConnectWallet from "./pages/ConnectWallet";
import SelectRole from "./pages/SelectRole";
import Marketplace from "./pages/Marketplace";
import CreateListing from "./pages/CreateListing";
import BuyFlow from "./pages/BuyFlow";
import Portfolio from "./pages/Portfolio";
import AdminPanel from "./pages/AdminPanel";
import Rewards from "./pages/Rewards";

export default function App() {
  return (
    <WalletProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<ConnectWallet />} />
          <Route path="/select-role" element={<SelectRole />} />
          <Route path="/marketplace" element={<Marketplace />} />
          <Route path="/create-listing" element={<CreateListing />} />
          <Route path="/order/:orderId" element={<BuyFlow />} />
          <Route path="/portfolio" element={<Portfolio />} />
          <Route path="/admin" element={<AdminPanel />} />
          <Route path="/rewards" element={<Rewards />} />
        </Routes>
      </BrowserRouter>
    </WalletProvider>
  );
}
