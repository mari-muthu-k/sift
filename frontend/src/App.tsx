import { useState } from 'react';
import { NavLink, Outlet, Routes, Route } from 'react-router-dom';
import Queue from './pages/Queue';
import Decision from './pages/Decision';
import Analyst from './pages/Analyst';
import Healing from './pages/Healing';
import { IconSpeakerOn, IconSpeakerOff } from './components/icons';
import { isMuted, toggleMute } from './utils/sounds';

const navItems = [
  { label: 'queue', to: '/', end: true },
  { label: 'decision', to: '/decision', end: false },
  { label: 'analyst', to: '/analyst', end: false },
  { label: 'healing', to: '/healing', end: false },
] as const;

function Layout() {
  const [muted, setMuted] = useState(() => isMuted());

  function handleMuteToggle() {
    const next = toggleMute();
    setMuted(next);
  }

  return (
    <div className="h-screen flex flex-col bg-[#0a0a0b] text-[#ededee] overflow-hidden">
      <header className="shrink-0 h-14 border-b border-[#1f1f23] flex items-center px-6 gap-6">
        <div className="shrink-0">
          <p className="text-[15px] font-semibold leading-tight tracking-tight">Sift</p>
          <p className="text-[11px] text-[#5a5a60] leading-tight">AML alert triage</p>
        </div>

        <nav className="flex-1 flex justify-center gap-0.5">
          {navItems.map(({ label, to, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }: { isActive: boolean }) =>
                [
                  'px-4 py-1.5 rounded text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600',
                  isActive
                    ? 'text-[#ededee] bg-[#1f1f23]'
                    : 'text-[#5a5a60] hover:text-[#9a9aa0] hover:bg-[#111114]',
                ].join(' ')
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="shrink-0 flex items-center gap-3">
          <button
            onClick={handleMuteToggle}
            aria-label={muted ? 'unmute sounds' : 'mute sounds'}
            className="p-1.5 rounded text-[#5a5a60] hover:text-[#9a9aa0] hover:bg-[#111114] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600"
          >
            {muted ? <IconSpeakerOff /> : <IconSpeakerOn />}
          </button>
          <div className="flex items-center gap-1.5 text-[11px] text-[#5a5a60]">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-gentle-pulse" />
            agent online
          </div>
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
