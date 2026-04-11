import Navbar from "../components/Navbar";

function Marketplace() {
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <Navbar />
      <main className="mx-auto max-w-6xl px-8 py-16">
        <h2 className="text-4xl font-semibold">Marketplace</h2>
        <p className="mt-4 text-slate-300">
          Browse tokenized private market opportunities.
        </p>
      </main>
    </div>
  );
}

export default Marketplace;
