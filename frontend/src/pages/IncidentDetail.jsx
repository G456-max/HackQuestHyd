import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, ShieldCheck } from 'lucide-react';
import { fetchIncidentDetail, resolveIncident } from '../services/api';

export default function IncidentDetail({ onSavedToast }) {
  const { id } = useParams();
  const [incident, setIncident] = useState(null);
  const [rootCause, setRootCause] = useState('');
  const [resolution, setResolution] = useState('');
  const [verification, setVerification] = useState('');
  const [outcome, setOutcome] = useState('success');
  const [failedText, setFailedText] = useState('');
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  const [error, setError] = useState('');

  const load = () => {
    fetchIncidentDetail(id)
      .then((data) => {
        setIncident(data);
        setRootCause(data.root_cause || '');
        setResolution(data.resolution || '');
        setVerification(data.verification || '');
        setOutcome(data.outcome === 'failed_fix' ? 'failed_fix' : 'success');
        setFailedText((data.failed_attempts || []).join('\n'));
      })
      .catch((err) => setError(err?.response?.data?.detail || err?.message || 'Failed to load incident'));
  };

  useEffect(() => {
    load();
  }, [id]);

  const handleResolve = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatusMessage('');
    setError('');
    try {
      const failedAttempts = failedText
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await resolveIncident(id, {
        root_cause: rootCause,
        resolution,
        outcome,
        verification,
        verified: true,
        failed_attempts: failedAttempts,
      });
      if (res.retained_in_memory) {
        onSavedToast?.(`${id} verified resolution retained in Hindsight organizational memory.`);
        setStatusMessage('Confirmed in SQLite and retained in Hindsight.');
      } else {
        setStatusMessage(
          `Confirmed in SQLite. Hindsight retain skipped/offline: ${
            res.memory_retain_result?.error || 'unavailable'
          }`
        );
      }
      load();
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to save resolution');
    } finally {
      setSaving(false);
    }
  };

  if (!incident) {
    return <div className="text-sm text-slate-400">Loading incident {id}...</div>;
  }

  return (
    <div className="space-y-6">
      <Link
        to="/incidents"
        className="inline-flex items-center gap-1.5 text-xs text-cyan-400 hover:text-cyan-300"
      >
        <ArrowLeft className="w-3.5 h-3.5" />
        Back to Incidents
      </Link>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2.5">
            <span className="font-mono text-base font-bold text-cyan-300">{incident.incident_id}</span>
            <span className="text-sm text-slate-300">· {incident.service}</span>
            {incident.deployment && (
              <span className="px-2 py-0.5 rounded bg-slate-800 font-mono text-xs text-slate-300">
                {incident.deployment}
              </span>
            )}
          </div>
          <span className="px-2.5 py-1 rounded-full text-xs font-semibold uppercase bg-slate-800 text-slate-200">
            {incident.status} · {incident.severity}
          </span>
        </div>

        <p className="text-base text-white font-medium">{incident.symptom}</p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs pt-2">
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
            <div className="text-slate-400 font-semibold mb-1">Root Cause</div>
            <div className="text-slate-200">{incident.root_cause || 'Pending human confirmation'}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
            <div className="text-slate-400 font-semibold mb-1">Verified Resolution</div>
            <div className="text-slate-200">{incident.resolution || 'Not yet resolved'}</div>
          </div>
        </div>
      </div>

      {/* Human-Approved Resolution & Retain Form */}
      <form
        onSubmit={handleResolve}
        className="rounded-xl border border-emerald-500/30 bg-slate-900/70 p-5 space-y-4"
      >
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          Confirm Verified Resolution &amp; Learn (`aretain`)
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Verified Root Cause</label>
            <input
              value={rootCause}
              onChange={(e) => setRootCause(e.target.value)}
              placeholder="e.g., Redis max_connections capped at 20"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              required
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Outcome</label>
            <select
              value={outcome}
              onChange={(e) => setOutcome(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="success">success (verified working fix)</option>
              <option value="failed_fix">failed_fix (remediation failed)</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Resolution Applied</label>
          <input
            value={resolution}
            onChange={(e) => setResolution(e.target.value)}
            placeholder="e.g., Restored Redis max_connections=100 and set socket_timeout=2s"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            required
          />
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Verification Evidence</label>
          <input
            value={verification}
            onChange={(e) => setVerification(e.target.value)}
            placeholder="e.g., P99 latency dropped from 4.1s to 95ms for 30 minutes"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            required
          />
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">
            Failed Attempts to Warn Against (one per line, optional)
          </label>
          <textarea
            rows={2}
            value={failedText}
            onChange={(e) => setFailedText(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-semibold text-xs cursor-pointer"
        >
          <CheckCircle2 className="w-4 h-4" />
          {saving ? 'Saving & Retaining...' : 'Confirm Verified Outcome & Retain in Hindsight'}
        </button>

        {statusMessage && <div className="text-xs text-emerald-300">{statusMessage}</div>}
        {error && <div className="text-xs text-rose-400">{error}</div>}
      </form>
    </div>
  );
}
