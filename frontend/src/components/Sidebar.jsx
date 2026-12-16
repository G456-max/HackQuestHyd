import { NavLink } from 'react-router-dom';
import {
  Activity,
  BrainCircuit,
  Rocket,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';

const navItems = [
  { to: '/', label: 'Overview', icon: Activity },
  { to: '/deployments', label: 'Deployments & Replay', icon: Rocket },
  { to: '/incidents', label: 'Incidents & Triage', icon: ShieldAlert },
  { to: '/insights', label: 'Memory & Insights', icon: BrainCircuit },
];

export default function Sidebar() {
  return (
    <aside className="w-64 shrink-0 border-r border-slate-800 bg-slate-900/70 flex flex-col justify-between p-4">
      <div>
        <div className="flex items-center gap-3 px-2 py-3 mb-6">
          <div className="p-2 rounded-xl bg-cyan-500/15 border border-cyan-500/30 text-cyan-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h1 className="font-bold text-base tracking-tight text-white">SentinelGuard AI</h1>
            <p className="text-[11px] text-slate-400">Memory-Powered SRE</p>
          </div>
        </div>

        <nav className="space-y-1.5">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-400 space-y-1.5">
        <div className="font-semibold text-slate-200">Human-Approved Gate</div>
        <p className="leading-relaxed">
          Recommends and explains evidence-backed actions only. Simulated deployment &amp; incident events.
        </p>
      </div>
    </aside>
  );
}
