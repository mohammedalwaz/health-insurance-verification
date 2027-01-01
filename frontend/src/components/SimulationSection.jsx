import React from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { BarChart3, Play } from 'lucide-react';

const fmt = (v) => `₹${Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;

export default function SimulationSection({
  treatments,
  selectedTreatmentId,
  setSelectedTreatmentId,
  simulationData,
  onRunSimulation,
  loading,
}) {
  const chartData = simulationData?.scenarios
    ? simulationData.scenarios.map((s) => ({
        name: s.scenario_name,
        'Insurer Payable': s.estimated_insurer_payable,
        'Patient Out-of-Pocket': s.estimated_patient_oop,
        'Total Expense': s.total_expense,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div className="flex-1">
            <h2 className="text-lg font-semibold text-slate-900">Hospitalization Cost Scenario Simulation</h2>
            <p className="text-sm text-slate-600 mt-1">
              Compare Low, Average, and High illustrative hospitalization costs against your active policy
              and verify each scenario with the Z3 Solver.
            </p>
            <div className="mt-4">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Treatment Scenario</label>
              <select
                value={selectedTreatmentId || ''}
                onChange={(e) => setSelectedTreatmentId(e.target.value)}
                className="w-full md:w-96 rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {treatments.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.category})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            onClick={onRunSimulation}
            disabled={loading || !selectedTreatmentId}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-50 text-white text-sm font-semibold shrink-0"
          >
            <Play className="w-4 h-4" />
            {loading ? 'Simulating...' : 'Run 3-Scenario Simulation'}
          </button>
        </div>
      </div>

      {simulationData && (
        <>
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
            <h3 className="text-base font-semibold text-slate-900 mb-4 flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-teal-600" />
              {simulationData.treatment_name} — Coverage vs. Out-of-Pocket
            </h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis dataKey="name" />
                  <YAxis tickFormatter={(v) => `₹${Math.round(v / 1000)}k`} />
                  <Tooltip formatter={(val) => fmt(val)} />
                  <Legend />
                  <Bar dataKey="Insurer Payable" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Patient Out-of-Pocket" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                  <th className="py-3 px-4">Scenario</th>
                  <th className="py-3 px-4 text-right">Total Expense</th>
                  <th className="py-3 px-4 text-right">Eligible Amount</th>
                  <th className="py-3 px-4 text-right">Insurer Coverage</th>
                  <th className="py-3 px-4 text-right">Patient OOP</th>
                  <th className="py-3 px-4 text-right">Total Deductions</th>
                  <th className="py-3 px-4 text-center">Z3 Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {simulationData.scenarios.map((s) => (
                  <tr key={s.scenario_name} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-semibold text-slate-900">{s.scenario_name} Cost</td>
                    <td className="py-3 px-4 text-right">{fmt(s.total_expense)}</td>
                    <td className="py-3 px-4 text-right">{fmt(s.eligible_expense)}</td>
                    <td className="py-3 px-4 text-right font-semibold text-teal-700">
                      {fmt(s.estimated_insurer_payable)}
                    </td>
                    <td className="py-3 px-4 text-right font-semibold text-rose-700">
                      {fmt(s.estimated_patient_oop)}
                    </td>
                    <td className="py-3 px-4 text-right text-slate-600">{fmt(s.total_deductions)}</td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-semibold ${
                          s.z3_status === 'SAT'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-rose-100 text-rose-800'
                        }`}
                      >
                        {s.z3_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {simulationData.scenarios.map((s) => s.calculation && (
            <details key={s.scenario_name} className="rounded-xl border bg-white p-4 text-sm">
              <summary className="cursor-pointer font-semibold">{s.scenario_name} deduction breakdown</summary>
              {s.calculation.steps.map((step) => (
                <p key={step.step_number} className="mt-2">
                  <strong>{step.title}</strong> · {fmt(step.deduction)} · {step.description}
                </p>
              ))}
            </details>
          ))}
        </>
      )}
    </div>
  );
}
