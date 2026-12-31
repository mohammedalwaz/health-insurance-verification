import React, { useState } from 'react';
import { FileText, Loader2, Sparkles, UploadCloud } from 'lucide-react';
import { api } from '../services/api';
import { extractPdfTextWithPdfJs } from '../services/pdfExtractor';

const SAMPLE_POLICY_TEXT = `HEALTH INSURANCE POLICY SCHEDULE
Insurer: Star Health and Allied Insurance
Policy Name: Family Health Optima Insurance Plan
Policyholder Name: Aarav Sharma
Policy Number: P/161114/01/2026/004512
Sum Insured: Rs. 5,00,000
Room Rent Limit: Rs. 5,000 per day
ICU Limit: Rs. 10,000 per day
Initial Waiting Period: 30 days
Pre-Existing Disease Waiting Period: 24 months
Co-payment: 10%
Deductible: Rs. 5,000
Pre-hospitalization: 60 days
Post-hospitalization: 90 days
Sub-limits: Cataract surgery up to Rs. 40,000 per eye.
Exclusions: Cosmetic or aesthetic surgery, non-accidental dental treatment, infertility and IVF treatment, self-inflicted injury.`;

export default function UploadPolicySection({ onPolicyExtracted, notify }) {
  const [loading, setLoading] = useState(false);
  const [rawText, setRawText] = useState('');
  const [fileName, setFileName] = useState('');
  const [pageCount, setPageCount] = useState(null);

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      notify('error', 'Please select a valid PDF file.');
      return;
    }
    setLoading(true);
    setFileName(file.name);
    setRawText('');
    setPageCount(null);
    try {
      const { text, numPages } = await extractPdfTextWithPdfJs(file);
      setPageCount(numPages);
      if (text && text.length >= 10) {
        setRawText(text);
        const result = await api.extractPolicyText(text, file.name);
        onPolicyExtracted(result, file.name);
        notify('success', `Extracted text from ${numPages} page(s) using PDF.js.`);
      } else {
        // Fallback to backend pypdf extraction
        const result = await api.extractPolicyPdfFallback(file);
        onPolicyExtracted(result, file.name);
        notify('success', 'Extracted policy details via backend PDF processor.');
      }
    } catch (err) {
      notify('error', err.message || 'Failed to extract PDF text.');
    } finally {
      setLoading(false);
    }
  };

  const handleParseText = async (textToParse, label = 'pasted-policy.txt') => {
    if (!textToParse || textToParse.trim().length < 10) {
      notify('error', 'Please provide at least 10 characters of policy text.');
      return;
    }
    setLoading(true);
    try {
      const result = await api.extractPolicyText(textToParse, label);
      onPolicyExtracted(result, label);
      notify('success', 'Policy fields extracted. Review and edit any unavailable fields.');
    } catch (err) {
      notify('error', err.message || 'Extraction failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">Upload Health Insurance Policy PDF</h2>
        <p className="text-sm text-slate-600 mt-1">
          Uses <strong>PDF.js</strong> in your browser to extract text locally, then identifies coverage
          terms, limits, waiting periods, co-payments, and exclusions. Missing fields are marked as
          unavailable for manual entry.
        </p>

        <label className="mt-5 flex flex-col items-center justify-center border-2 border-dashed border-slate-300 hover:border-teal-500 rounded-xl p-8 cursor-pointer bg-slate-50 hover:bg-teal-50/30 transition">
          {loading ? (
            <Loader2 className="w-10 h-10 text-teal-600 animate-spin" />
          ) : (
            <UploadCloud className="w-10 h-10 text-teal-600" />
          )}
          <span className="mt-3 text-sm font-medium text-slate-800">
            {loading ? 'Extracting policy PDF...' : 'Click to choose a health insurance policy PDF'}
          </span>
          <span className="mt-1 text-xs text-slate-500">
            {fileName ? `Selected: ${fileName}${pageCount ? ` (${pageCount} pages)` : ''}` : 'PDF documents up to 20 MB'}
          </span>
          <input type="file" accept=".pdf,application/pdf" className="hidden" onChange={handleFileChange} disabled={loading} />
        </label>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 pt-5 border-t border-slate-100">
          <div className="text-xs text-slate-500">
            No PDF handy for demonstration? Load a realistic Indian policy schedule sample:
          </div>
          <button
            type="button"
            onClick={() => {
              setRawText(SAMPLE_POLICY_TEXT);
              handleParseText(SAMPLE_POLICY_TEXT, 'sample-star-health-policy.pdf');
            }}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Load Sample Policy (Star Health)
          </button>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <FileText className="w-4 h-4 text-teal-600" />
            Extracted / Editable Raw Policy Text
          </h3>
          <button
            type="button"
            onClick={() => handleParseText(rawText, fileName || 'manual-text.txt')}
            disabled={loading || !rawText.trim()}
            className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-50 text-white text-xs font-medium"
          >
            Re-run Field Extraction
          </button>
        </div>
        <textarea
          rows={8}
          value={rawText}
          onChange={(e) => setRawText(e.target.value)}
          placeholder="Extracted PDF text appears here. You can also paste policy wording text directly..."
          className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono text-slate-700 focus:outline-none focus:ring-2 focus:ring-teal-500"
        />
      </div>
    </div>
  );
}
