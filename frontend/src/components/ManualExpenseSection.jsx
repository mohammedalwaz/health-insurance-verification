import React from 'react';
import { ShieldCheck } from 'lucide-react';

const EXPENSE_FIELDS = [
  { key: 'room_charges', label: 'Room Charges (INR)' },
  { key: 'icu_charges', label: 'ICU Charges (INR)' },
  { key: 'surgery_charges', label: 'Surgery / Procedure Charges (INR)' },
  { key: 'medicines', label: 'Medicines & Consumables (INR)' },
  { key: 'tests', label: 'Diagnostic Tests (INR)' },
  { key: 'doctor_fees', label: 'Doctor Consultation Fees (INR)' },
  { key: 'nursing_charges', label: 'Nursing Charges (INR)' },
  { key: 'other_expenses', label: 'Other Expenses (INR)' },
];

export default function ManualExpenseSection({ expenses, setExpenses, onRunVerification, loading }) {
  const updateNum = (field, raw) => {
    const val = raw === '' ? 0 : Math.max(0, Number(raw));
    setExpenses((prev) => ({ ...prev, [field]: Number.isNaN(val) ? 0 : val }));
  };

  const total =
    Number(expenses.room_charges || 0) +
    Number(expenses.icu_charges || 0) +
    Number(expenses.surgery_charges || 0) +
    Number(expenses.medicines || 0) +
    Number(expenses.tests || 0) +
    Number(expenses.doctor_fees || 0) +
    Number(expenses.nursing_charges || 0) +
    Number(expenses.other_expenses || 0) +
    Object.values(expenses.additional_expenses || {}).reduce((sum, value) => sum + Number(value || 0), 0);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onRunVerification();
      }}
      className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Manual Hospitalization Expense Entry</h2>
          <p className="text-sm text-slate-600">
            Enter or edit your hospitalization details. Negative values are blocked automatically.
          </p>
        </div>
        <div className="bg-slate-900 text-white px-4 py-2 rounded-lg text-sm font-semibold">
          Total: ₹{total.toLocaleString('en-IN')}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Treatment Name *</label>
          <input
            type="text"
            required
            value={expenses.treatment_name}
            onChange={(e) => setExpenses((p) => ({ ...p, treatment_name: e.target.value, treatment_id: null }))}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Hospitalization Duration (Days) *</label>
          <input
            type="number"
            min="1"
            max="365"
            required
            value={expenses.hospitalization_days}
            onChange={(e) =>
              setExpenses((p) => ({ ...p, hospitalization_days: Math.max(1, Number(e.target.value) || 1) }))
            }
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Room Category</label>
          <select
            value={expenses.room_category}
            onChange={(e) => setExpenses((p) => ({ ...p, room_category: e.target.value }))}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="General Ward">General Ward</option>
            <option value="Twin Sharing">Twin Sharing</option>
            <option value="Single Private">Single Private</option>
            <option value="Deluxe / Suite">Deluxe / Suite</option>
            <option value="ICU">ICU</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">ICU Days</label>
          <input
            type="number"
            min="0"
            max="365"
            value={expenses.icu_days}
            onChange={(e) => updateNum('icu_days', e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Policy Tenure at Admission (Days)</label>
          <input
            type="number"
            min="0"
            value={expenses.policy_tenure_days}
            onChange={(e) => updateNum('policy_tenure_days', e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="flex items-center pt-5">
          <label className="inline-flex items-center gap-2 text-sm text-slate-800 cursor-pointer">
            <input
              type="checkbox"
              checked={Boolean(expenses.is_pre_existing_condition)}
              onChange={(e) => setExpenses((p) => ({ ...p, is_pre_existing_condition: e.target.checked }))}
              className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
            />
            Pre-Existing Disease (PED) related
          </label>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-4 border-t border-slate-100">
        {EXPENSE_FIELDS.map((f) => (
          <div key={f.key}>
            <label className="block text-xs font-semibold text-slate-700 mb-1">{f.label}</label>
            <input
              type="number"
              min="0"
              step="0.01"
              value={expenses[f.key] ?? 0}
              onChange={(e) => updateNum(f.key, e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />
          </div>
        ))}
      </div>

      {Object.entries(expenses.additional_expenses || {}).map(([code, amount]) => (
        <label key={code} className="block text-sm font-medium">
          {code.replaceAll('_', ' ')} (INR)
          <input type="number" min="0" value={amount}
            onChange={(e) => setExpenses((p) => ({ ...p, additional_expenses: {
              ...p.additional_expenses, [code]: Math.max(0, Number(e.target.value) || 0),
            } }))}
            className="ml-3 rounded border border-slate-300 px-2 py-1" />
        </label>
      ))}
      <div className="flex justify-end pt-2">
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-50 text-white text-sm font-semibold shadow-sm"
        >
          <ShieldCheck className="w-4 h-4" />
          {loading ? 'Running Verification & Z3 Solver...' : 'Verify Policy & Run Z3 Solver'}
        </button>
      </div>
    </form>
  );
}
