import { CheckCircle2, Database, Sparkles, TriangleAlert } from 'lucide-react';

export default function MemoryInspector({ inspectorData, savedToast }) {
  const {
    title = 'Idle — Run an analysis or triage',
    memoryEnabled = true,
    memoryAvailable = false,
    memoriesUsedCount = 0,
    retrievedMemories = [],
    evidenceQuality = 'Insufficient',
    failedFixWarnings = [],
    reasoningSource = 'rule-fallback',
  } = inspectorData || {};

  return (
    <aside className="w-80 xl:w-96 shrink-0 border-l border-slate-800 bg-slate-900/60 p-4 flex flex-col gap-4 overflow-y-auto">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-cyan-400" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            Live Memory Inspector
          </h2>
        </div>
        <span
          className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
            memoryEnabled
              ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
              : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
          }`}
        >
          {memoryEnabled ? 'MEMORY ON' : 'MEMORY OFF'}
        </span>
      </div>

      <div className="text-xs text-slate-400 bg-slate-950/70 border border-slate-800 rounded-lg p-2.5">
        <div className="text-slate-200 font-medium truncate">{title}</div>
        <div className="mt-1 flex items-center justify-between text-[11px]">
          <span>Engine: {reasoningSource}</span>
          <span>Evidence: {evidenceQuality}</span>
        </div>
      </div>

      {savedToast && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-200 flex items-start gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold">What Just Got Saved</div>
            <p className="text-emerald-300/90 mt-0.5">{savedToast}</p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2.5">
        <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3">
          <div className="text-2xl font-bold text-cyan-300">
            {String(memoriesUsedCount).padStart(2, '0')}
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">Memories Retrieved</div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3">
          <div className="text-sm font-bold text-slate-100 mt-1">
            {memoryEnabled ? (memoryAvailable ? 'Connected' : 'Unavailable') : 'Bypassed'}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">Hindsight Status</div>
        </div>
      </div>

      {failedFixWarnings.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 space-y-1.5">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-300">
            <TriangleAlert className="w-3.5 h-3.5" />
            Previously Failed Fixes Flagged
          </div>
          {failedFixWarnings.map((warn, i) => (
            <p key={i} className="text-xs text-amber-200/90 leading-snug">
              • {warn}
            </p>
          ))}
        </div>
      )}

      <div className="space-y-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-300">
          <Database className="w-3.5 h-3.5 text-cyan-400" />
          Retrieved Records &amp; Provenance
        </div>
        {retrievedMemories.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-800 p-4 text-xs text-slate-500 text-center">
            {memoryEnabled
              ? 'No retrieved memories for the current operation yet.'
              : 'Memory is toggled OFF — Hindsight recall skipped.'}
          </div>
        ) : (
          <div className="space-y-2">
            {retrievedMemories.map((mem, idx) => {
              const docId = mem.document_id || mem.metadata?.incident_id || `MEM-${idx + 1}`;
              const service = mem.metadata?.service || 'org-memory';
              return (
                <div
                  key={mem.id || idx}
                  className="rounded-lg border border-slate-800 bg-slate-950/80 p-2.5 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-cyan-300">{docId}</span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px]">
                      {service}
                    </span>
                  </div>
                  <p className="text-slate-300 whitespace-pre-line line-clamp-4 leading-relaxed">
                    {mem.text}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </aside>
  );
}
