function Navbar() {
  return (
    <nav className="flex items-center justify-between border-b border-white/10 px-8 py-5">
      <h1 className="text-2xl font-semibold">NoBell</h1>
      <button className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium hover:bg-indigo-500">
        Connect Wallet
      </button>
    </nav>
  );
}

export default Navbar;
