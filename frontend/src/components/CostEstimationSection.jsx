import React, { useEffect, useState } from 'react';
import { AlertCircle, ArrowRight, Info } from 'lucide-react';
import { api } from '../services/api';

const fmt = (v) => `₹${Number(v || 0).toLocaleString('en-IN')}`;

export default function CostEstimationSection({
  treatments,
  selectedTreatmentId,
  setSelectedTreatmentId,
  onApplyEstimate,
  notify,
}) {
  const [costData, setCostData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [selectedTier, setSelectedTier] = useState(null);

  useEffect(() => {
    if (!selectedTreatmentId) return;
    let current = true;
    setCostData(null);
    setSelectedTier(null);
    setLoading(true);
    api
      .getTreatmentCosts(selectedTreatmentId)
      .then((data) => { if (current) setCostData(data); })
      .catch((err) => { if (current) notify('error', err.message || 'Failed to load cost estimates'); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [selectedTreatmentId]);

  const applyTier = (tierKey) => {
    if (!costData) return;
    const byCode = {};
    costData.categories.forEach((c) => {
      byCode[c.category_code] = c[tierKey];
    });
    const t = costData.treatment;
      const additional = Object.fromEntries(Object.entries(byCode).filter(([code]) =>
        !['room_charges', 'icu_charges', 'doctor_consultation', 'surgery', 'medicines',
          'diagnostic_tests', 'nursing_charges', 'other_expenses'].includes(code)));
      onApplyEstimate({
      treatment_name: t.name,
      treatment_id: t.id,
      hospitalization_days: t.typical_stay_days || 3,
      icu_days: t.typical_icu_days || 0,
      room_charges: byCode.room_charges || 0,
      icu_charges: byCode.icu_charges || 0,
      doctor_fees: byCode.doctor_consultation || 0,
      surgery_charges: byCode.surgery || 0,
      medicines: byCode.medicines || 0,
      tests: byCode.diagnostic_tests || 0,
      nursing_charges: byCode.nursing_charges || 0,
      other_expenses: byCode.other_expenses || 0,
      additional_expenses: additional,
    });
  };

  return (
    <div className="space-y-6">
      <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 flex items-start gap-3">
        <Info className="w-5 h-5 text-blue-600 shrink-0 mt-0.5" />
        <p className="text-sm text-blue-900">
          <strong>Illustrative Estimates Only:</strong> These Indian healthcare cost ranges are stored in
          Supabase for educational simulation and do not represent guaranteed hospital tariffs.
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-6">
          <div className="flex-1">
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Select Treatment / Procedure
            </label>
            <select
              value={selectedTreatmentId || ''}
              onChange={(e) => setSelectedTreatmentId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white focus:ring-2 focus:ring-teal-500 focus:outline-none"
            >
              {treatments.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.category} • ~{t.typical_stay_days} days)
                </option>
              ))}
            </select>
          </div>

          {costData && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setSelectedTier('low')}
                className="px-3 py-2 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-semibold"
              >
                Use Low Estimate
              </button>
              <button
                type="button"
                onClick={() => setSelectedTier('average')}
                className="px-3 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold inline-flex items-center gap-1"
              >
                Use Average Estimate <ArrowRight className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setSelectedTier('high')}
                className="px-3 py-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 text-xs font-semibold"
              >
                Use High Estimate
              </button>
            </div>
          )}
        </div>

        {costData && selectedTier && (
          <div className="mb-4 rounded-lg bg-teal-50 p-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm font-semibold text-teal-900">
              Selected {selectedTier} estimate · {fmt(costData.totals[selectedTier])}
            </p>
            <button type="button" onClick={() => applyTier(selectedTier + '_estimate')}
              className="rounded-lg bg-teal-700 px-4 py-2 text-sm text-white">
              Transfer to Manual Expenses
            </button>
          </div>
        )}
        {loading && <p className="text-sm text-slate-500 py-8 text-center">Loading Supabase cost data...</p>}

        {!loading && costData && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                  <th className="py-3 px-4">Expense Category</th>
                  <th className="py-3 px-4 text-right">Low Estimate</th>
                  <th className="py-3 px-4 text-right">Average Estimate</th>
                  <th className="py-3 px-4 text-right">High Estimate</th>
                  <th className="py-3 px-4">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {costData.categories.map((cat) => (
                  <tr key={cat.category_code} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-medium text-slate-900">{cat.category_name}</td>
                    <td className="py-3 px-4 text-right text-emerald-700">{fmt(cat.low_estimate)}</td>
                    <td className="py-3 px-4 text-right font-semibold text-slate-900">{fmt(cat.average_estimate)}</td>
                    <td className="py-3 px-4 text-right text-rose-700">{fmt(cat.high_estimate)}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">{cat.notes}</td>
                  </tr>
                ))}
                <tr className="bg-slate-900 text-white font-semibold">
                  <td className="py-3 px-4">Total Illustrative Cost</td>
                  <td className="py-3 px-4 text-right">{fmt(costData.totals.low)}</td>
                  <td className="py-3 px-4 text-right">{fmt(costData.totals.average)}</td>
                  <td className="py-3 px-4 text-right">{fmt(costData.totals.high)}</td>
                  <td className="py-3 px-4 text-xs font-normal text-slate-300">
                    Typical stay: {costData.treatment.typical_stay_days} day(s)
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        )}

        {!loading && !costData && (
          <div className="py-8 text-center text-sm text-slate-500 flex items-center justify-center gap-2">
            <AlertCircle className="w-4 h-4" /> Select a treatment above to view cost estimates.
          </div>
        )}
      </div>
    </div>
  );
}
