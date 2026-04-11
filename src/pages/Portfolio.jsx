import Navbar from "../components/Navbar";

function Portfolio() {
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <Navbar />
      <main className="mx-auto max-w-6xl px-8 py-16">
        <h2 className="text-4xl font-semibold">Portfolio</h2>
        <p className="mt-4 text-slate-300">
          View wallet-linked holdings and allocations.
        </p>
      </main>
    </div>
  );
}

export default Portfolio;
