import { useState,useEffect } from 'react';
import { NavLink, Outlet, Routes, Route } from 'react-router-dom';
import Queue from './pages/Queue';
import Decision from './pages/Decision';
import Analyst from './pages/Analyst';
import Healing from './pages/Healing';
import Dashboard from './pages/Dashboard';
import {
  IconSpeakerOn,
  IconSpeakerOff,
  IconQueue,
  IconDecision,
  IconAnalyst,
  IconHealing,
  IconPanelLeft,
  IconPanelRight,
  IconDashboard,
} from './components/icons';
import { isMuted, toggleMute } from './utils/sounds';
import logoSVG from "./assets/logo.svg";


const NAV_ITEMS = [
  { label: 'dashboard', to: '/dashboard', end: false, Icon: IconDashboard },
  { label: 'queue', to: '/', end: true, Icon: IconQueue },
  { label: 'decision', to: '/decision', end: false, Icon: IconDecision },
  { label: 'analyst', to: '/analyst', end: false, Icon: IconAnalyst },
  { label: 'healing', to: '/healing', end: false, Icon: IconHealing },
] as const;

function Sidebar({
  collapsed,
  onToggle,
  muted,
  onMuteToggle,
}: {
  collapsed: boolean;
  onToggle: () => void;
  muted: boolean;
  onMuteToggle: () => void;
}) {
  return (
    <aside
      className="shrink-0 flex flex-col border-r border-[#1f1f23] bg-[#0a0a0b] overflow-hidden transition-[width] duration-200 ease-out"
      style={{ width: collapsed ? 52 : 180 }}
    >
      {/* Logo */}
      <div
        className={`shrink-0 h-14 border-b border-[#1f1f23] flex items-center ${
          collapsed ? 'justify-center' : 'px-4'
        }`}
      >
        {collapsed ? (
            <img src={logoSVG} alt="Sift logo" className="w-6 h-6 mb-1" />
        ) : (
          <div>
            <img src={logoSVG} alt="Sift logo" className="w-8 h-8 mb-1" />
          </div>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 py-2 px-2 space-y-0.5">
        {NAV_ITEMS.map(({ label, to, end, Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            title={collapsed ? label : undefined}
            className={({ isActive }: { isActive: boolean }) =>
              [
                'flex items-center gap-2.5 rounded px-2 py-2 text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600',
                collapsed ? 'justify-center' : '',
                isActive
                  ? 'text-[#ededee] bg-[#1f1f23]'
                  : 'text-[#5a5a60] hover:text-[#9a9aa0] hover:bg-[#111114]',
              ]
                .filter(Boolean)
                .join(' ')
            }
          >
            <Icon className="shrink-0" />
            {!collapsed && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Bottom */}
      <div className="shrink-0 px-2 pb-2 pt-1 border-t border-[#1f1f23] space-y-0.5">
        {/* Mute */}
        <button
          onClick={onMuteToggle}
          title={collapsed ? (muted ? 'unmute' : 'mute') : undefined}
          aria-label={muted ? 'unmute sounds' : 'mute sounds'}
          className={`flex items-center gap-2.5 w-full rounded px-2 py-2 text-[#5a5a60] hover:text-[#9a9aa0] hover:bg-[#111114] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600 ${
            collapsed ? 'justify-center' : ''
          }`}
        >
          {muted ? <IconSpeakerOff className="shrink-0" /> : <IconSpeakerOn className="shrink-0" />}
          {!collapsed && <span className="text-[13px] truncate">{muted ? 'unmute' : 'mute'}</span>}
        </button>

        {/* Agent status */}
        <div
          className={`flex items-center gap-1.5 px-2 py-1.5 text-[11px] text-[#5a5a60] ${
            collapsed ? 'justify-center' : ''
          }`}
          title={collapsed ? 'agent online' : undefined}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-gentle-pulse shrink-0" />
          {!collapsed && <span className="truncate">agent online</span>}
        </div>

        {/* Collapse toggle */}
        <button
          onClick={onToggle}
          title={collapsed ? 'expand sidebar' : undefined}
          aria-label={collapsed ? 'expand sidebar' : 'collapse sidebar'}
          className={`flex items-center gap-2.5 w-full rounded px-2 py-2 text-[#5a5a60] hover:text-[#9a9aa0] hover:bg-[#111114] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600 ${
            collapsed ? 'justify-center' : ''
          }`}
        >
          {collapsed ? (
            <IconPanelRight className="shrink-0" />
          ) : (
            <IconPanelLeft className="shrink-0" />
          )}
          {!collapsed && <span className="text-[13px] truncate">collapse</span>}
        </button>
      </div>
    </aside>
  );
}

function Layout() {
  const [muted, setMuted] = useState(() => isMuted());
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem('sift-sidebar-collapsed') === 'true',
  );

  function handleMuteToggle() {
    const next = toggleMute();
    setMuted(next);
  }

  function handleCollapseToggle() {
    const next = !collapsed;
    setCollapsed(next);
    localStorage.setItem('sift-sidebar-collapsed', String(next));
  }

  useEffect(() => {
    var ele = '<link rel="icon" href="' + logoSVG + '" sizes="any" type="image/svg+xml">';
    document.head.insertAdjacentHTML("beforeend", ele);
  },[]);

  return (
    <div className="h-screen flex bg-[#0a0a0b] text-[#ededee] overflow-hidden">
      <Sidebar
        collapsed={collapsed}
        onToggle={handleCollapseToggle}
        muted={muted}
        onMuteToggle={handleMuteToggle}
      />
      <main className="flex-1 min-w-0 min-h-0 flex flex-col">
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
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="decision" element={<Decision />} />
        <Route path="decision/:alertId" element={<Decision />} />
        <Route path="analyst" element={<Analyst />} />
        <Route path="healing" element={<Healing />} />
      </Route>
    </Routes>
  );
}
