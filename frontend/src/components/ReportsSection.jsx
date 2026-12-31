import React, { useState } from 'react';
import { Download, FileCheck2 } from 'lucide-react';
import { api } from '../services/api';

const fmt = (v) => `₹${Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

export default function ReportsSection({ policy, expenses, verification, simulationData, notify }) {
  const [downloading, setDownloading] = useState(false);

  const handleDownloadPdf = async () => {
    if (!verification) {
      notify('error', 'Please run Policy Verification first before generating a PDF report.');
      return;
    }
    setDownloading(true);
    try {
      const blob = await api.downloadPdfReport({
        policy,
        expenses,
        verification,
        scenarios: simulationData?.scenarios || null,
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `health-insurance-report-${Date.now()}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      notify('success', 'PDF report downloaded successfully.');
    } catch (err) {
      notify('error', err.message || 'Failed to download PDF report.');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-teal-50 text-teal-700">
            <FileCheck2 className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Verification &amp; Simulation PDF Report</h2>
            <p className="text-sm text-slate-600">
              Includes policy terms, expense breakdown, rule checks, Z3 status, scenarios, and disclaimer.
            </p>
          </div>
        </div>

        <button
          onClick={handleDownloadPdf}
          disabled={downloading || !verification}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-50 text-white text-sm font-semibold"
        >
          <Download className="w-4 h-4" />
          {downloading ? 'Generating PDF...' : 'Download PDF Report'}
        </button>
      </div>

      {!verification ? (
        <div className="p-6 rounded-lg bg-slate-50 border border-slate-200 text-sm text-slate-600">
          Run <strong>Policy Verification</strong> first to populate the report preview and enable PDF download.
        </div>
      ) : (
        <div className="border border-slate-200 rounded-xl p-5 bg-slate-50 space-y-4 text-sm">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <h3 className="font-semibold text-slate-900 mb-1">Policy Summary</h3>
              <p className="text-slate-700">
                {policy.insurer_name} — {policy.policy_name}
              </p>
              <p className="text-slate-600 text-xs">
                Sum Insured: {fmt(policy.sum_insured)} | Co-pay: {policy.co_payment_percent}% | Deductible:{' '}
                {fmt(policy.deductible_amount)}
              </p>
            </div>
            <div>
              <h3 className="font-semibold text-slate-900 mb-1">Verification &amp; Z3 Summary</h3>
              <p className="text-slate-700">
                Insurer Payable: <strong>{fmt(verification.calculation.estimated_insurer_payable)}</strong> |
                Patient OOP: <strong>{fmt(verification.calculation.estimated_patient_oop)}</strong>
              </p>
              <p className="text-emerald-700 text-xs font-semibold">
                Z3 Formal Solver: {verification.z3_verification.status}
              </p>
            </div>
          </div>
          <p className="text-xs text-slate-500 pt-3 border-t border-slate-200">
            {verification.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
