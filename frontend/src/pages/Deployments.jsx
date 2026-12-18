import { useEffect, useState } from 'react';
import { CheckCircle2, Columns2, Play, Rocket, RotateCcw, Sparkles } from 'lucide-react';
import MemoryReplayTimeline from '../components/MemoryReplayTimeline';
import RiskCard from '../components/RiskCard';
import {
  analyzeDeployment,
  compareMemoryToggle,
  fetchDeployments,
  updateDeploymentOutcome,
} from '../services/api';

const PRESETS = [
  {
    label: 'Payment v2.4 (Redis Pool Risk)',
    service: 'payment-service',
    version: 'payment-v2.4',
    changes: 'Redis max_connections pool configuration, socket timeout tuning',
  },
  {
    label: 'Auth v3.6 (JWT Key Rotation)',
    service: 'auth-service',
    version: 'auth-v3.6',
    changes: 'Rotate JWT signing keys and update JWKS endpoint',
  },
  {
    label: 'Order v2.1 (Kafka Poll Tuning)',
    service: 'order-service',
    version: 'order-v2.1',
    changes: 'Increase Kafka consumer max.poll.records batch size',
  },
];

export default function Deployments({ memoryEnabled, onUpdateInspector }) {
  const [service, setService] = useState('payment-service');
  const [version, setVersion] = useState('payment-v2.4');
  const [changesText, setChangesText] = useState('Redis max_connections pool configuration');
  const [loading, setLoading] = useState(false);
  const [singleResult, setSingleResult] = useState(null);
  const [recordedOutcome, setRecordedOutcome] = useState('');
  const [comparison, setComparison] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState('');

  const loadHistory = () => {
    fetchDeployments()
      .then(setHistory)
      .catch(() => {});
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const parseChanges = () =>
    changesText
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

  const handleAnalyze = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setComparison(null);
    setRecordedOutcome('');
    try {
      const res = await analyzeDeployment({
        service,
        version,
        changes: parseChanges(),
        memory_enabled: memoryEnabled,
        save_record: true,
      });
      setSingleResult(res);
      onUpdateInspector?.({
        title: `Deployment: ${service} (${version})`,
        memoryEnabled: res.memory_enabled,
        memoryAvailable: res.memory_available,
        memoriesUsedCount: res.memories_used_count,
        retrievedMemories: res.memories_retrieved,
        evidenceQuality: res.evidence_quality,
        failedFixWarnings: res.failed_fix_warnings,
        reasoningSource: res.reasoning_source,
      });
      loadHistory();
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Deployment analysis failed');
    } finally {
      setLoading(false);
    }
  };

  const handleCompareToggle = async () => {
    setLoading(true);
    setError('');
    setSingleResult(null);
    setRecordedOutcome('');
    try {
      const res = await compareMemoryToggle({
        service,
        version,
        changes: parseChanges(),
        memory_enabled: true,
        save_record: false,
      });
      setComparison(res);
      const on = res.memory_on;
      onUpdateInspector?.({
        title: `Memory ON/OFF Compare: ${service} (${version})`,
        memoryEnabled: true,
        memoryAvailable: on.memory_available,
        memoriesUsedCount: on.memories_used_count,
        retrievedMemories: on.memories_retrieved,
        evidenceQuality: on.evidence_quality,
        failedFixWarnings: on.failed_fix_warnings,
        reasoningSource: on.reasoning_source,
      });
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Comparison failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRecordOutcome = async (deploymentId, outcome) => {
    setError('');
    try {
      await updateDeploymentOutcome(deploymentId, { outcome });
      if (singleResult?.deployment_id === deploymentId) {
        setRecordedOutcome(outcome);
      }
      loadHistory();
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to record deployment outcome');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white">Deployments &amp; Memory Replay</h2>
        <p className="text-sm text-slate-400 mt-1">
          Assess proposed deployments against Hindsight organizational history and compare Memory OFF vs. ON.
        </p>
      </div>

      {/* Form */}
      <form
        onSubmit={handleAnalyze}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-4"
      >
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setService(p.service);
                setVersion(p.version);
                setChangesText(p.changes);
              }}
              className="px-2.5 py-1 rounded-md border border-slate-700 bg-slate-950/70 hover:border-cyan-500/50 text-xs text-slate-300 cursor-pointer"
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Service</label>
            <select
              value={service}
              onChange={(e) => {
                const nextService = e.target.value;
                const isPresetValue = PRESETS.some(
                  (p) => p.version === version && p.changes === changesText,
                );
                setService(nextService);
                if (isPresetValue) {
                  const matched = PRESETS.find((p) => p.service === nextService);
                  if (matched) {
                    setVersion(matched.version);
                    setChangesText(matched.changes);
                  }
                }
              }}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="payment-service">payment-service</option>
              <option value="auth-service">auth-service</option>
              <option value="order-service">order-service</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Proposed Version</label>
            <input
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              required
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Proposed Changes (comma-separated)</label>
            <input
              value={changesText}
              onChange={(e) => setChangesText(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              required
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-slate-950 font-semibold text-xs cursor-pointer"
          >
            <Play className="w-4 h-4" />
            {loading ? 'Analyzing...' : `Analyze Deployment (Memory ${memoryEnabled ? 'ON' : 'OFF'})`}
          </button>

          <button
            type="button"
            disabled={loading}
            onClick={handleCompareToggle}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-cyan-500/40 bg-cyan-500/10 hover:bg-cyan-500/20 disabled:opacity-50 text-cyan-200 font-semibold text-xs cursor-pointer"
          >
            <Columns2 className="w-4 h-4" />
            Compare Memory OFF vs. ON Side-by-Side
          </button>
        </div>

        {error && <div className="text-xs text-rose-400">{error}</div>}
      </form>

      {/* Single Result + Memory Replay */}
      {singleResult && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-slate-300">
              <span className="font-semibold text-white">Human Approval Gate:</span>{' '}
              {recordedOutcome ? (
                <span className="text-emerald-300 font-semibold">
                  Outcome recorded as &quot;{recordedOutcome}&quot;
                </span>
              ) : (
                'Record post-deployment outcome to close the learning loop.'
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => handleRecordOutcome(singleResult.deployment_id, 'clean')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/40 text-emerald-300 text-xs font-semibold cursor-pointer"
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                Approve (Clean)
              </button>
              <button
                type="button"
                onClick={() => handleRecordOutcome(singleResult.deployment_id, 'rolled_back')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/40 text-rose-300 text-xs font-semibold cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Mark Rolled Back
              </button>
            </div>
          </div>
          <RiskCard result={singleResult} label={`Assessment (Memory ${singleResult.memory_enabled ? 'ON' : 'OFF'})`} />
          <MemoryReplayTimeline replay={singleResult.memory_replay} />
        </div>
      )}

      {/* Side-by-Side Memory OFF vs ON */}
      {comparison && (
        <div className="space-y-4">
          {(() => {
            const off = comparison.memory_off;
            const on = comparison.memory_on;
            const delta = on.risk_score - off.risk_score;
            const deltaSign = delta > 0 ? `+${delta}` : `${delta}`;
            return (
              <div className="rounded-xl border border-cyan-500/40 bg-cyan-950/20 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-cyan-200">
                  <Sparkles className="w-4 h-4 text-cyan-400" />
                  Hindsight Memory Impact Delta
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <span className="px-2.5 py-1 rounded-md bg-slate-900 border border-slate-700 text-slate-200">
                    Risk Score: <span className="font-mono text-slate-400">{off.risk_score}</span> →{' '}
                    <span className="font-mono font-bold text-cyan-300">{on.risk_score}</span>{' '}
                    <span className={delta > 0 ? 'text-amber-300 font-semibold' : 'text-emerald-300 font-semibold'}>
                      ({deltaSign})
                    </span>
                  </span>
                  <span className="px-2.5 py-1 rounded-md bg-slate-900 border border-slate-700 text-slate-200">
                    Evidence: <span className="text-slate-400">{off.evidence_quality}</span> →{' '}
                    <span className="font-semibold text-cyan-300">{on.evidence_quality}</span>
                  </span>
                  <span className="px-2.5 py-1 rounded-md bg-slate-900 border border-slate-700 text-slate-200">
                    Failed Fixes Flagged:{' '}
                    <span className="font-semibold text-amber-300">
                      {(on.failed_fix_warnings || []).length}
                    </span>
                  </span>
                </div>
              </div>
            );
          })()}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <RiskCard result={comparison.memory_off} label="Memory OFF — Generic Baseline" />
            <RiskCard result={comparison.memory_on} label="Memory ON — Hindsight Grounded" />
          </div>
          <MemoryReplayTimeline replay={comparison.memory_on.memory_replay} />
        </div>
      )}

      {/* Deployment History Table */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Rocket className="w-4 h-4 text-cyan-400" />
          Deployment History ({history.length})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 pr-3">ID</th>
                <th className="py-2 pr-3">Service</th>
                <th className="py-2 pr-3">Version</th>
                <th className="py-2 pr-3">Changes</th>
                <th className="py-2 pr-3">Risk</th>
                <th className="py-2">Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {history.map((dep) => (
                <tr key={dep.deployment_id} className="text-slate-300">
                  <td className="py-2.5 pr-3 font-mono text-cyan-300">{dep.deployment_id}</td>
                  <td className="py-2.5 pr-3">{dep.service}</td>
                  <td className="py-2.5 pr-3 font-mono">{dep.version}</td>
                  <td className="py-2.5 pr-3 max-w-xs truncate">{(dep.changes || []).join(', ')}</td>
                  <td className="py-2.5 pr-3 font-semibold">
                    {dep.risk_level} ({dep.risk_score})
                  </td>
                  <td className="py-2.5">
                    {dep.outcome === 'pending' ? (
                      <div className="flex items-center gap-1.5">
                        <span className="text-amber-300 mr-1">pending</span>
                        <button
                          type="button"
                          onClick={() => handleRecordOutcome(dep.deployment_id, 'clean')}
                          className="px-2 py-0.5 rounded bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-emerald-300 text-[11px] cursor-pointer"
                        >
                          Clean
                        </button>
                        <button
                          type="button"
                          onClick={() => handleRecordOutcome(dep.deployment_id, 'rolled_back')}
                          className="px-2 py-0.5 rounded bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/30 text-rose-300 text-[11px] cursor-pointer"
                        >
                          Rollback
                        </button>
                      </div>
                    ) : (
                      dep.outcome
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
