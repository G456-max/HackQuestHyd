import { useEffect, useState } from 'react';
import { BrainCircuit, Database, Search, Sparkles } from 'lucide-react';
import {
  fetchMemoryStats,
  recallMemory,
  reflectPatterns,
  seedHindsight,
} from '../services/api';

export default function Insights({ onUpdateInspector, onRefreshStats }) {
  const [stats, setStats] = useState(null);
  const [query, setQuery] = useState('Redis connection pool latency payment-service');
  const [recallResult, setRecallResult] = useState(null);
  const [reflectResult, setReflectResult] = useState(null);
  const [seedStatus, setSeedStatus] = useState('');
  const [loadingRecall, setLoadingRecall] = useState(false);
  const [loadingReflect, setLoadingReflect] = useState(false);
  const [loadingSeed, setLoadingSeed] = useState(false);

  const loadStats = () => {
    fetchMemoryStats()
      .then(setStats)
      .catch(() => {});
  };

  useEffect(() => {
    loadStats();
  }, []);

  const handleRecall = async (e) => {
    e.preventDefault();
    setLoadingRecall(true);
    try {
      const res = await recallMemory(query);
      setRecallResult(res);
      onUpdateInspector?.({
        title: `Memory Recall: "${query}"`,
        memoryEnabled: true,
        memoryAvailable: res.memory_available,
        memoriesUsedCount: res.count || 0,
        retrievedMemories: res.results || [],
        evidenceQuality: (res.count || 0) >= 2 ? 'Strong' : res.count ? 'Moderate' : 'Insufficient',
        failedFixWarnings: [],
        reasoningSource: 'hindsight-arecall',
      });
    } catch (err) {
      setRecallResult({
        memory_available: false,
        error: err?.response?.data?.detail || err?.message || 'Recall request failed',
      });
    } finally {
      setLoadingRecall(false);
    }
  };

  const handleReflect = async () => {
    setLoadingReflect(true);
    try {
      const res = await reflectPatterns();
      setReflectResult(res);
    } catch (err) {
      setReflectResult({
        memory_available: false,
        error: err?.response?.data?.detail || err?.message || 'Reflect request failed',
      });
    } finally {
      setLoadingReflect(false);
    }
  };

  const handleSeed = async () => {
    setLoadingSeed(true);
    setSeedStatus('');
    try {
      const res = await seedHindsight();
      if (res.hindsight_seeded) {
        setSeedStatus(`Seeded ${res.retained_count} verified historical incident(s) into Hindsight.`);
      } else {
        setSeedStatus(`Seed skipped: ${res.reason}`);
      }
      loadStats();
      onRefreshStats?.();
    } catch (err) {
      setSeedStatus(`Seed failed: ${err?.response?.data?.detail || err?.message || 'request error'}`);
    } finally {
      setLoadingSeed(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">Memory Center &amp; Pattern Intelligence</h2>
          <p className="text-sm text-slate-400 mt-1">
            Explore Hindsight `arecall()` records, sync verified lessons, and run on-demand `areflect()` synthesis.
          </p>
        </div>

        <button
          type="button"
          onClick={handleSeed}
          disabled={loadingSeed}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-cyan-500/40 bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-200 font-semibold text-xs cursor-pointer"
        >
          <Database className="w-4 h-4" />
          {loadingSeed ? 'Syncing...' : 'Sync Verified Incidents to Hindsight'}
        </button>
      </div>

      {seedStatus && (
        <div className="rounded-lg border border-slate-700 bg-slate-900 p-3 text-xs text-slate-200">
          {seedStatus}
        </div>
      )}

      {/* Real Memory Stats */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
            <div className="text-xs text-slate-400">Bank ID</div>
            <div className="font-mono text-sm font-bold text-cyan-300 mt-1">{stats.bank_id}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
            <div className="text-xs text-slate-400">Verified Incidents</div>
            <div className="text-xl font-bold text-white mt-1">{stats.verified_incidents}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
            <div className="text-xs text-slate-400">Retained in Hindsight</div>
            <div className="text-xl font-bold text-emerald-300 mt-1">{stats.retained_in_hindsight}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
            <div className="text-xs text-slate-400">Failed Fixes Cataloged</div>
            <div className="text-xl font-bold text-amber-300 mt-1">{stats.failed_fixes_cataloged}</div>
          </div>
        </div>
      )}

      {/* Recall Explorer */}
      <form
        onSubmit={handleRecall}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3"
      >
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Search className="w-4 h-4 text-cyan-400" />
          Live Memory Recall (`arecall`)
        </div>
        <div className="flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            required
          />
          <button
            type="submit"
            disabled={loadingRecall}
            className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs cursor-pointer"
          >
            {loadingRecall ? 'Recalling...' : 'Recall'}
          </button>
        </div>

        {recallResult && (
          <div className="space-y-2 pt-2">
            {!recallResult.memory_available ? (
              <div className="text-xs text-amber-300">
                Hindsight unavailable: {recallResult.error}
              </div>
            ) : recallResult.results?.length === 0 ? (
              <div className="text-xs text-slate-400">No matching memories returned.</div>
            ) : (
              recallResult.results.map((r, i) => (
                <div key={i} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
                  <div className="font-mono text-cyan-300 mb-1">
                    {r.document_id || r.metadata?.incident_id || `Result ${i + 1}`}
                  </div>
                  <div className="text-slate-200 whitespace-pre-line">{r.text}</div>
                </div>
              ))
            )}
          </div>
        )}
      </form>

      {/* On-Demand Reflect */}
      <div className="rounded-xl border border-indigo-500/30 bg-slate-900/70 p-4 space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <BrainCircuit className="w-4 h-4 text-indigo-400" />
            System Health &amp; Pattern Synthesis (On-Demand `areflect()`)
          </div>
          <button
            type="button"
            onClick={handleReflect}
            disabled={loadingReflect}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-indigo-500 hover:bg-indigo-400 disabled:opacity-50 text-white font-semibold text-xs cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {loadingReflect ? 'Synthesizing...' : 'Run Pattern Synthesis'}
          </button>
        </div>

        {reflectResult ? (
          reflectResult.memory_available ? (
            <div className="space-y-3">
              <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3.5 text-sm text-slate-200 whitespace-pre-line leading-relaxed">
                {reflectResult.analysis || 'No reflection output returned.'}
              </div>
              {reflectResult.based_on?.length > 0 && (
                <div className="text-xs text-slate-400 space-y-1">
                  <div className="font-semibold text-slate-300">
                    Supporting Provenance (`based_on` — {reflectResult.based_on.length}):
                  </div>
                  {reflectResult.based_on.map((src, idx) => (
                    <div key={idx} className="font-mono text-[11px] text-slate-400 truncate">
                      • {src}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="text-xs text-amber-300">
              Hindsight `areflect()` unavailable: {reflectResult.error}
            </div>
          )
        ) : (
          <p className="text-xs text-slate-400">
            Click &ldquo;Run Pattern Synthesis&rdquo; to analyze recurring causes, risky deployment patterns, and verified fixes across all stored memories.
          </p>
        )}
      </div>
    </div>
  );
}
