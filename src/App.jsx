function App() {
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <nav className="flex items-center justify-between border-b border-white/10 px-8 py-5">
        <h1 className="text-2xl font-semibold">NoBell</h1>
        <button className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium hover:bg-indigo-500">
          Connect Wallet
        </button>
      </nav>

      <main className="mx-auto max-w-6xl px-8 py-16">
        <div className="max-w-3xl">
          <p className="mb-4 text-sm uppercase tracking-[0.2em] text-indigo-400">
            Tokenization
          </p>
          <h2 className="text-5xl font-semibold leading-tight">
            Access private markets through a cleaner onchain interface.
          </h2>
        </div>
      </main>
    </div>
  );
}

export default App;
