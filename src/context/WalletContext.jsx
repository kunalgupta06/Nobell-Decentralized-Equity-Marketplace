import { createContext, useContext, useState, useCallback } from "react";

const WalletContext = createContext(null);

export function WalletProvider({ children }) {
  const [wallet, setWallet] = useState(null);
  const [role, setRole] = useState(null);
  const [profile, setProfile] = useState({});
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState("");

  const connect = useCallback(async (adapter) => {
    setConnecting(true);
    setError("");
    try {
      const result = await adapter.connect();
      setWallet(result);
      return result;
    } catch (err) {
      setError(err.message || "Wallet connection failed.");
      return null;
    } finally {
      setConnecting(false);
    }
  }, []);

  const disconnect = useCallback(() => {
    setWallet(null);
    setRole(null);
    setProfile({});
    setError("");
  }, []);

  const completeOnboarding = useCallback((selectedRole, profileData = {}) => {
    setRole(selectedRole);
    setProfile(profileData);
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
        setWallet,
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
