import { AlertOctagon, CheckCircle2, History, ShieldCheck } from 'lucide-react';

const statusBadge = {
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
  warning: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  resolved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  memory: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
  action: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/40',
  approval: 'bg-slate-700/60 text-slate-200 border-slate-600',
};

export default function MemoryReplayTimeline({ replay }) {
  if (!replay || !replay.available) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-4 text-xs text-slate-400">
        Deployment Memory Replay appears when Hindsight recalls a matching prior deployment-incident chain.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-cyan-500/30 bg-slate-900/70 p-4 space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-cyan-400" />
          <h3 className="text-sm font-semibold text-white">
            Deployment Memory Replay
          </h3>
        </div>
        <div className="text-xs text-slate-300">
          Anchored on <span className="font-mono text-cyan-300">{replay.matched_incident_id}</span>
          {replay.matched_deployment ? ` (${replay.matched_deployment})` : ''}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-lg border border-rose-500/25 bg-slate-950/80 p-3.5 space-y-2.5">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-rose-300">
            <AlertOctagon className="w-4 h-4" />
            Previous Deployment (Failed)
          </div>
          <ol className="space-y-2">
            {(replay.previous_timeline || []).map((item, idx) => (
              <li key={idx} className="border-l-2 border-slate-700 pl-3 py-0.5">
                <span
                  className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold border mb-1 ${
                    statusBadge[item.status] || statusBadge.warning
                  }`}
                >
                  {item.step}
                </span>
                <p className="text-xs text-slate-300 leading-snug">{item.detail}</p>
              </li>
            ))}
          </ol>
        </div>

        <div className="rounded-lg border border-emerald-500/25 bg-slate-950/80 p-3.5 space-y-2.5">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-emerald-300">
            <ShieldCheck className="w-4 h-4" />
            New Deployment (Preventive Checks)
          </div>
          <ol className="space-y-2">
            {(replay.current_timeline || []).map((item, idx) => (
              <li key={idx} className="border-l-2 border-cyan-700/70 pl-3 py-0.5">
                <span
                  className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold border mb-1 ${
                    statusBadge[item.status] || statusBadge.memory
                  }`}
                >
                  {item.step}
                </span>
                <p className="text-xs text-slate-300 leading-snug">{item.detail}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>

      {replay.learned_lesson && (
        <div className="flex items-start gap-2 rounded-lg bg-emerald-500/10 border border-emerald-500/30 p-3 text-xs text-emerald-200">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Applied Organizational Lesson: </span>
            {replay.learned_lesson}
          </div>
        </div>
      )}
    </div>
  );
}
