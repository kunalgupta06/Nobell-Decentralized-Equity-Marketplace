import Navbar from "../components/Navbar";

function Home() {
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <Navbar />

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

export default Home;
