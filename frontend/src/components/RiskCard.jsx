import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';

const riskStyle = {
  CRITICAL: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  HIGH: 'bg-orange-500/20 text-orange-300 border-orange-500/40',
  MODERATE: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  LOW: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
};

export default function RiskCard({ result, label }) {
  if (!result) return null;

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          {label && (
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">
              {label}
            </div>
          )}
          <h3 className="text-base font-semibold text-white">
            {result.service} — <span className="font-mono text-cyan-300">{result.version}</span>
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Evidence Quality: <span className="text-slate-200">{result.evidence_quality}</span> · Memories Used:{' '}
            <span className="text-slate-200">{result.memories_used_count}</span>
          </p>
        </div>

        <div className="text-right">
          <span
            className={`inline-block px-2.5 py-1 rounded-full text-xs font-bold border ${
              riskStyle[result.risk_level] || riskStyle.LOW
            }`}
          >
            {result.risk_level} ({result.risk_score}/100)
          </span>
          <div className="text-[10px] text-slate-500 mt-1">Rule-based risk score</div>
        </div>
      </div>

      <p className="text-sm text-slate-200 leading-relaxed">{result.summary}</p>

      {result.historical_evidence?.length > 0 && (
        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5 text-orange-400" />
            Historical Evidence
          </div>
          {result.historical_evidence.map((ev, idx) => (
            <div
              key={idx}
              className="rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs flex items-center justify-between gap-2"
            >
              <div>
                <span className="font-mono font-semibold text-cyan-300">{ev.incident_id}</span>
                <span className="text-slate-400"> · {ev.similarity_reason}</span>
              </div>
              <span className="text-slate-300 shrink-0">{ev.previous_outcome}</span>
            </div>
          ))}
        </div>
      )}

      {result.failed_fix_warnings?.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200 space-y-1">
          <div className="font-semibold flex items-center gap-1.5 text-amber-300">
            <AlertTriangle className="w-3.5 h-3.5" />
            Avoid Previously Failed Fixes
          </div>
          {result.failed_fix_warnings.map((w, i) => (
            <div key={i}>• {w}</div>
          ))}
        </div>
      )}

      {result.recommendations?.length > 0 && (
        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
            Human-Approved Checks
          </div>
          <ul className="space-y-1 text-xs text-slate-300">
            {result.recommendations.map((rec, i) => (
              <li key={i} className="flex items-start gap-2">
                <span className="text-cyan-400">→</span>
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
