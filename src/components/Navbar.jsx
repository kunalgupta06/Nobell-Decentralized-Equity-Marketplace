import { Link } from "react-router";

function Navbar() {
  return (
    <nav className="flex items-center justify-between border-b border-white/10 px-8 py-5">
      <div className="flex items-center gap-8">
        <Link to="/" className="text-2xl font-semibold">
          NoBell
        </Link>

        <div className="flex gap-6 text-sm text-slate-300">
          <Link to="/" className="hover:text-white">
            Home
          </Link>
          <Link to="/marketplace" className="hover:text-white">
            Marketplace
          </Link>
          <Link to="/portfolio" className="hover:text-white">
            Portfolio
          </Link>
        </div>
      </div>

      <button className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium hover:bg-indigo-500">
        Connect Wallet
      </button>
    </nav>
  );
}

export default Navbar;
