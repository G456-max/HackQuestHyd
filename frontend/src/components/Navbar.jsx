import { Brain, Cpu, Database } from 'lucide-react';

export default function Navbar({ memoryStats, memoryEnabled, onToggleMemory }) {
  const hindsightOk = memoryStats?.hindsight_configured;
  const groqOk = memoryStats?.groq_configured;
  const geminiOk = memoryStats?.gemini_configured;
  const llmLabel = geminiOk
    ? `Gemini: ${memoryStats?.gemini_model || 'gemini-2.5-flash'}`
    : groqOk
      ? `Groq: ${memoryStats?.groq_model || 'openai/gpt-oss-120b'}`
      : 'LLM: Fallback Mode';
  const llmActive = groqOk || geminiOk;

  return (
    <header className="h-16 border-b border-slate-800 bg-slate-900/50 px-6 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 flex-wrap">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/10 text-amber-300 border border-amber-500/30">
          Simulated Environment
        </span>
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
            hindsightOk
              ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
              : 'bg-slate-800 text-slate-400 border-slate-700'
          }`}
        >
          <Database className="w-3.5 h-3.5" />
          Hindsight: {hindsightOk ? 'Configured' : 'Key Pending'}
        </span>
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
            llmActive
              ? 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30'
              : 'bg-slate-800 text-slate-400 border-slate-700'
          }`}
        >
          <Cpu className="w-3.5 h-3.5" />
          {llmLabel}
        </span>
      </div>

      <button
        type="button"
        onClick={() => onToggleMemory(!memoryEnabled)}
        className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold border transition-all cursor-pointer ${
          memoryEnabled
            ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/50 shadow-sm shadow-cyan-500/20'
            : 'bg-rose-500/15 text-rose-300 border-rose-500/40'
        }`}
      >
        <Brain className="w-4 h-4" />
        Hindsight Memory: {memoryEnabled ? 'ON' : 'OFF'}
      </button>
    </header>
  );
}
