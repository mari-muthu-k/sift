import { NavLink, Outlet, Routes, Route } from 'react-router-dom';
import Queue from './pages/Queue';
import Decision from './pages/Decision';
import Analyst from './pages/Analyst';
import Healing from './pages/Healing';

const navItems = [
  { label: 'queue', to: '/', end: true },
  { label: 'decision', to: '/decision', end: false },
  { label: 'analyst', to: '/analyst', end: false },
  { label: 'healing', to: '/healing', end: false },
] as const;

function Layout() {
  return (
    <div className="h-screen flex flex-col bg-[#0b0d10] text-zinc-100 overflow-hidden">
      <header className="shrink-0 h-14 border-b border-zinc-800 flex items-center px-6 gap-6">
        <div className="shrink-0">
          <p className="text-[15px] font-semibold leading-tight tracking-tight">Sift</p>
          <p className="text-[11px] text-zinc-500 leading-tight">AML alert triage</p>
        </div>

        <nav className="flex-1 flex justify-center gap-0.5">
          {navItems.map(({ label, to, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }: { isActive: boolean }) =>
                [
                  'px-4 py-1.5 rounded text-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600',
                  isActive
                    ? 'text-zinc-100 bg-zinc-800'
                    : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800/50',
                ].join(' ')
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="shrink-0 flex items-center gap-2 text-xs text-zinc-500">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
          agent online
        </div>
      </header>

      <main className="flex-1 min-h-0 w-full max-w-[1400px] mx-auto flex flex-col">
        <Outlet />
      </main>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Queue />} />
        <Route path="decision" element={<Decision />} />
        <Route path="decision/:alertId" element={<Decision />} />
        <Route path="analyst" element={<Analyst />} />
        <Route path="healing" element={<Healing />} />
      </Route>
    </Routes>
  );
}
