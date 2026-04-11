import { createContext, useContext, useState, useCallback } from "react";

// ---------- Generic wallet interface ----------
// Every wallet adapter must return this shape:
// {
//   address: string,        — display address (hex, Lightning pubkey, etc.)
//   type: "evm" | "lightning" | string,
//   raw: any,               — adapter-specific data the backend might need
// }

const WalletContext = createContext(null);

export function WalletProvider({ children }) {
  const [wallet, setWallet] = useState(null);       // { address, type, raw }
  const [role, setRole] = useState(null);            // "investor" | "startup"
  const [profile, setProfile] = useState({});        // { companyName, ticker, ... }
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState("");

  // --- Connect using any adapter ---
  const connect = useCallback(async (adapter) => {
    setConnecting(true);
    setError("");
    try {
      const result = await adapter.connect();
      // result must be { address, type, raw }
      setWallet(result);
      return result;
    } catch (err) {
      setError(err.message || "Wallet connection failed.");
      return null;
    } finally {
      setConnecting(false);
    }
  }, []);

  // --- Disconnect ---
  const disconnect = useCallback(() => {
    setWallet(null);
    setRole(null);
    setProfile({});
    setError("");
  }, []);

  // --- Complete onboarding ---
  const completeOnboarding = useCallback((selectedRole, profileData = {}) => {
    setRole(selectedRole);
    setProfile(profileData);

    // TODO: POST to backend
    // {
    //   walletAddress: wallet.address,
    //   walletType: wallet.type,
    //   role: selectedRole,
    //   ...profileData,
    // }
  }, [wallet]);

  return (
    <WalletContext.Provider
      value={{
        wallet,
        role,
        profile,
        connecting,
        error,
        connect,
        disconnect,
        completeOnboarding,
        setError,
      }}
    >
      {children}
    </WalletContext.Provider>
  );
}

export function useWallet() {
  const ctx = useContext(WalletContext);
  if (!ctx) throw new Error("useWallet must be used inside <WalletProvider>");
  return ctx;
}
