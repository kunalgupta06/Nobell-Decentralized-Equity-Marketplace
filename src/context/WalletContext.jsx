import { createContext, useContext, useState, useCallback, useEffect } from "react";
import {
  getToken,
  clearToken,
  getStoredUser,
  setStoredUser,
  fetchMe,
  fetchNonce,
  login as apiLogin,
  demoLogin as apiDemoLogin,
  registerRole as apiRegisterRole,
} from "../services/api";

const WalletContext = createContext(null);

export function WalletProvider({ children }) {
  const [wallet, setWallet] = useState(null);
  const [user, setUser] = useState(null);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState("");

  const role = user?.role ?? null;
  const isDemo = user?.demo ?? false;

  useEffect(() => {
    const token = getToken();
    const stored = getStoredUser();
    if (token && stored) {
      setUser(stored);
      setWallet({
        address: stored.wallet_address,
        type: stored.demo ? "demo" : "evm",
      });
      fetchMe()
        .then((res) => {
          setUser(res.user);
          setStoredUser(res.user);
        })
        .catch(() => {
          /* token expired or backend down — keep local state */
        });
    }
  }, []);

  const connectMetaMask = useCallback(async () => {
    setConnecting(true);
    setError("");
    try {
      if (!window.ethereum) throw new Error("MetaMask is not installed.");
      const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
      if (!accounts?.length) throw new Error("No accounts found.");
      const address = accounts[0].toLowerCase();

      const { nonce, message } = await fetchNonce(address);
      const signature = await window.ethereum.request({
        method: "personal_sign",
        params: [message, address],
      });

      const data = await apiLogin(message, signature);
      setUser(data.user);
      setWallet({ address: data.user.wallet_address, type: "evm" });
      return data.user;
    } catch (err) {
      setError(err.message || "Wallet connection failed.");
      return null;
    } finally {
      setConnecting(false);
    }
  }, []);

  const connectDemo = useCallback(async (demoRole) => {
    setConnecting(true);
    setError("");
    try {
      const data = await apiDemoLogin(demoRole || "individual");
      setUser(data.user);
      setWallet({ address: data.user.wallet_address, type: "demo" });
      return data.user;
    } catch (err) {
      setError(err.message || "Demo login failed.");
      return null;
    } finally {
      setConnecting(false);
    }
  }, []);

  const register = useCallback(async (selectedRole, displayName) => {
    try {
      const data = await apiRegisterRole(selectedRole, displayName);
      setUser(data.user);
      setStoredUser(data.user);
      return data.user;
    } catch (err) {
      setError(err.message || "Registration failed.");
      return null;
    }
  }, []);

  const disconnect = useCallback(() => {
    clearToken();
    setWallet(null);
    setUser(null);
    setError("");
  }, []);

  return (
    <WalletContext.Provider
      value={{
        wallet,
        user,
        role,
        isDemo,
        connecting,
        error,
        connectMetaMask,
        connectDemo,
        register,
        disconnect,
        setError,
        setWallet,
        setUser,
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
