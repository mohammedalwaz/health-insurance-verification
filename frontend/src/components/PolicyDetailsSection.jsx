import React, { useState } from 'react';
import { AlertCircle, Check, Plus, Save, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import PolicyValueChoices from './PolicyValueChoices';

export default function PolicyDetailsSection({
  policy,
  setPolicy,
  unavailableFields,
  confidenceNotes,
  fieldSources = {},
  conflicts = {},
  policyId,
  setPolicyId,
  notify,
  onNext,
}) {
  const [saving, setSaving] = useState(false);
  const [newExclusion, setNewExclusion] = useState('');
  const [newSubName, setNewSubName] = useState('');
  const [newSubLimit, setNewSubLimit] = useState('');
  const [diseaseName, setDiseaseName] = useState('');
  const [diseaseMonths, setDiseaseMonths] = useState('');

  const updateField = (field, value) => {
    setPolicy((prev) => ({ ...prev, [field]: value,
      field_sources: { ...prev.field_sources, [field]: { status: 'Manually Entered' } },
    }));
  };

  const isUnavailable = (field) => unavailableFields.includes(field) && (policy[field] === null || policy[field] === '' || policy[field] === undefined);

  const handleSaveToSupabase = async (e) => {
    e.preventDefault();
    if (!policy.policy_name?.trim() || !policy.insurer_name?.trim()) {
      notify('error', 'Policy Name and Insurer Name are required.');
      return;
    }
    if (policy.sum_insured === null || policy.sum_insured === '' || Number(policy.sum_insured) < 0) {
      notify('error', 'Please enter a valid non-negative Sum Insured.');
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...policy,
        sum_insured: Number(policy.sum_insured),
        room_rent_limit_per_day:
          policy.room_rent_limit_per_day === '' || policy.room_rent_limit_per_day === null
            ? null
            : Number(policy.room_rent_limit_per_day),
        icu_limit_per_day:
          policy.icu_limit_per_day === '' || policy.icu_limit_per_day === null
            ? null
            : Number(policy.icu_limit_per_day),
        ...Object.fromEntries(['waiting_period_days', 'ped_waiting_period_months', 'co_payment_percent',
          'deductible_amount', 'pre_hospitalization_days', 'post_hospitalization_days'].map((key) =>
          [key, policy[key] === '' || policy[key] == null ? null : Number(policy[key])])),
      };
      const saved = policyId
        ? await api.updatePolicy(policyId, payload)
        : await api.savePolicy(payload);
      setPolicyId(saved.id);
      notify('success', 'Policy & normalized rules saved to Supabase.');
    } catch (err) {
      notify('error', err.message || 'Failed to save policy.');
    } finally {
      setSaving(false);
    }
  };

  const addExclusion = () => {
    if (!newExclusion.trim()) return;
    updateField('exclusions', [...(policy.exclusions || []), newExclusion.trim()]);
    setNewExclusion('');
  };

  const addSubLimit = () => {
    if (!newSubName.trim() || Number(newSubLimit) <= 0) return;
    updateField('sub_limits', { ...(policy.sub_limits || {}), [newSubName.trim()]: Number(newSubLimit) });
    setNewSubName('');
    setNewSubLimit('');
  };

  const fieldBadge = (field) => {
    if (conflicts?.[field]) {
      return (
        <span className="ml-2 inline-flex items-center gap-1 text-[11px] font-medium text-rose-700 bg-rose-100 px-1.5 py-0.5 rounded">
          <AlertCircle className="w-3 h-3" /> Conflict — Review ({conflicts[field]})
        </span>
      );
    }
    if (isUnavailable(field)) {
      return (
        <span className="ml-2 inline-flex items-center gap-1 text-[11px] font-medium text-amber-700 bg-amber-100 px-1.5 py-0.5 rounded">
          <AlertCircle className="w-3 h-3" /> Unavailable — Enter Manually
        </span>
      );
    }
    const src = policy.field_sources?.[field] || fieldSources?.[field];
    if (['direct', 'inferred', 'Extracted from Policy', 'Manually Entered', 'Average Estimated'].includes(src?.status)) {
      return (
        <span className="ml-2 inline-flex items-center gap-1 text-[11px] font-medium text-teal-800 bg-teal-50 px-1.5 py-0.5 rounded">
          {src.status === 'direct' ? 'Extracted' : src.status}{src.page ? ' · Page ' + src.page : ''}
        </span>
      );
    }
    return null;
  };

  return (
    <form onSubmit={handleSaveToSupabase} className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Policy Details &amp; Coverage Conditions</h2>
            <p className="text-sm text-slate-600">
              Review extracted fields, fill in any unavailable values, and save to Supabase.
            </p>
          </div>
          {policyId && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-medium">
              <Check className="w-3.5 h-3.5" /> Saved in Supabase
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Policyholder Name {fieldBadge('policyholder_name')}
            </label>
            <input
              type="text"
              value={policy.policyholder_name || ''}
              onChange={(e) => updateField('policyholder_name', e.target.value)}
              placeholder="Unavailable — enter name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Insurer Name * {fieldBadge('insurer_name')}
            </label>
            <input
              type="text"
              required
              value={policy.insurer_name || ''}
              onChange={(e) => updateField('insurer_name', e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Policy / Plan Name * {fieldBadge('policy_name')}
            </label>
            <input
              type="text"
              required
              value={policy.policy_name || ''}
              onChange={(e) => updateField('policy_name', e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Sum Insured (INR) * {fieldBadge('sum_insured')}
            </label>
            <input
              type="number"
              min="0"
              required
              value={policy.sum_insured ?? ''}
              onChange={(e) => updateField('sum_insured', e.target.value === '' ? '' : Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Room Rent Limit / Day (INR) {fieldBadge('room_rent_limit_per_day')}
            </label>
            <input
              type="number"
              min="0"
              value={policy.room_rent_limit_per_day ?? ''}
              onChange={(e) =>
                updateField('room_rent_limit_per_day', e.target.value === '' ? null : Number(e.target.value))
              }
              placeholder="Leave blank if No Cap / At Actuals"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              ICU Limit / Day (INR) {fieldBadge('icu_limit_per_day')}
            </label>
            <input
              type="number"
              min="0"
              value={policy.icu_limit_per_day ?? ''}
              onChange={(e) =>
                updateField('icu_limit_per_day', e.target.value === '' ? null : Number(e.target.value))
              }
              placeholder="Leave blank if No Cap / At Actuals"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Initial Waiting Period (Days) {fieldBadge('waiting_period_days')}
            </label>
            <input
              type="number"
              min="0"
              value={policy.waiting_period_days ?? ''}
              onChange={(e) => updateField('waiting_period_days', e.target.value === '' ? null : Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              PED Waiting Period (Months) {fieldBadge('ped_waiting_period_months')}
            </label>
            <input
              type="number"
              min="0"
              value={policy.ped_waiting_period_months ?? ''}
              onChange={(e) => updateField('ped_waiting_period_months', e.target.value === '' ? null : Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Co-payment (%) {fieldBadge('co_payment_percent')}
            </label>
            <input
              type="number"
              min="0"
              max="100"
              step="0.5"
              value={policy.co_payment_percent ?? ''}
              onChange={(e) => updateField('co_payment_percent', e.target.value === '' ? null : Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Deductible (INR) {fieldBadge('deductible_amount')}
            </label>
            <input
              type="number"
              min="0"
              value={policy.deductible_amount ?? ''}
              onChange={(e) => updateField('deductible_amount', e.target.value === '' ? null : Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Exclusions & Sub-limits */}
        <div className="mt-6 grid grid-cols-1 md:grid-cols-2 gap-6 pt-5 border-t border-slate-100">
          <div>
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Policy Exclusions</h3>
            <div className="flex gap-2 mb-2">
              <input
                type="text"
                value={newExclusion}
                onChange={(e) => setNewExclusion(e.target.value)}
                placeholder="Add exclusion (e.g., Cosmetic Surgery)"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={addExclusion}
                className="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs font-medium inline-flex items-center gap-1"
              >
                <Plus className="w-3.5 h-3.5" /> Add
              </button>
            </div>
            <ul className="space-y-1.5">
              {(policy.exclusions || []).map((ex, idx) => (
                <li
                  key={idx}
                  className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs"
                >
                  <span>{ex}</span>
                  <button
                    type="button"
                    onClick={() =>
                      updateField(
                        'exclusions',
                        policy.exclusions.filter((_, i) => i !== idx)
                      )
                    }
                    className="text-rose-600 hover:text-rose-800"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-slate-800 mb-2">Treatment Sub-limits (INR)</h3>
            <div className="flex gap-2 mb-2">
              <input
                type="text"
                value={newSubName}
                onChange={(e) => setNewSubName(e.target.value)}
                placeholder="Treatment (e.g., Cataract)"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
              <input
                type="number"
                min="0"
                value={newSubLimit}
                onChange={(e) => setNewSubLimit(e.target.value)}
                placeholder="Cap (INR)"
                className="w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={addSubLimit}
                className="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs font-medium inline-flex items-center gap-1"
              >
                <Plus className="w-3.5 h-3.5" /> Add
              </button>
            </div>
            <ul className="space-y-1.5">
              {Object.entries(policy.sub_limits || {}).map(([name, val]) => (
                <li
                  key={name}
                  className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs"
                >
                  <span>
                    <strong>{name}:</strong> INR {Number(val).toLocaleString('en-IN')}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      const next = { ...policy.sub_limits };
                      delete next[name];
                      updateField('sub_limits', next);
                    }}
                    className="text-rose-600 hover:text-rose-800"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="mt-5 space-y-2">
          <h3 className="text-sm font-semibold">Disease-specific waiting periods</h3>
          <div className="flex flex-wrap gap-2">
            <input value={diseaseName} onChange={(e) => setDiseaseName(e.target.value)}
              placeholder="Condition name" className="rounded border px-2 py-1" />
            <input type="number" min="0" value={diseaseMonths} onChange={(e) => setDiseaseMonths(e.target.value)}
              placeholder="Months" className="w-24 rounded border px-2 py-1" />
            <button type="button" className="rounded bg-slate-800 px-3 text-white"
              onClick={() => {
                if (!diseaseName.trim() || diseaseMonths === '' || Number(diseaseMonths) < 0) return;
                updateField('disease_waiting_periods', { ...policy.disease_waiting_periods,
                  [diseaseName.trim()]: Number(diseaseMonths) });
                setDiseaseName(''); setDiseaseMonths('');
              }}>Add</button>
          </div>
          {Object.entries(policy.disease_waiting_periods || {}).map(([name, months]) => (
            <p key={name} className="text-sm">{name} · {months} months
              <button type="button" className="ml-3 text-rose-700 underline" onClick={() => {
                const next = { ...policy.disease_waiting_periods }; delete next[name];
                updateField('disease_waiting_periods', next);
              }}>Remove</button>
            </p>
          ))}
        </div>
        {Object.keys(confidenceNotes || {}).length > 0 && (
          <div className="mt-5 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-600">
            <strong>Extraction Notes:</strong>{' '}
            {Object.entries(confidenceNotes)
              .slice(0, 4)
              .map(([k, v]) => `${k}: ${v}`)
              .join(' | ')}
          </div>
        )}

        <div className="mt-6">
          <PolicyValueChoices policy={policy} setPolicy={setPolicy} />
        </div>
        <div className="mt-6 flex flex-wrap items-center justify-end gap-3">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Policy to Supabase'}
          </button>
          <button
            type="button"
            onClick={onNext}
            className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium"
          >
            Next: Cost Estimation →
          </button>
        </div>
      </div>
    </form>
  );
}
