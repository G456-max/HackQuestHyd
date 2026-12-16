import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Clock } from 'lucide-react';

const sevStyle = {
  critical: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  high: 'bg-orange-500/20 text-orange-300 border-orange-500/40',
  medium: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  low: 'bg-slate-700 text-slate-300 border-slate-600',
};

export default function IncidentCard({ incident }) {
  return (
    <Link
      to={`/incidents/${incident.incident_id}`}
      className="block rounded-xl border border-slate-800 bg-slate-900/70 hover:border-cyan-500/40 p-4 transition-colors"
    >
      <div className="flex items-center justify-between gap-3 mb-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs font-bold text-cyan-300">{incident.incident_id}</span>
          <span className="text-xs text-slate-400">· {incident.service}</span>
          {incident.deployment && (
            <span className="text-[11px] font-mono text-slate-500">({incident.deployment})</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase border ${
              sevStyle[incident.severity] || sevStyle.medium
            }`}
          >
            {incident.severity}
          </span>
          {incident.status === 'resolved' ? (
            <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
              <CheckCircle2 className="w-3.5 h-3.5" /> Resolved
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs text-amber-300">
              <Clock className="w-3.5 h-3.5" /> Investigating
            </span>
          )}
        </div>
      </div>

      <p className="text-sm text-slate-200 line-clamp-2">{incident.symptom}</p>

      <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
        <span>
          {incident.verified ? 'Verified outcome' : 'Unverified hypothesis'}
          {incident.retained_in_memory ? ' · Saved in Hindsight' : ''}
        </span>
        <span className="inline-flex items-center gap-1 text-cyan-400 font-medium">
          Inspect <ArrowRight className="w-3.5 h-3.5" />
        </span>
      </div>
    </Link>
  );
}
