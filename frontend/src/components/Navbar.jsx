import React from 'react';
import {
  Activity,
  BarChart3,
  Calculator,
  CheckCircle2,
  FileCheck2,
  FileText,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  UploadCloud,
  UserCircle2,
} from 'lucide-react';

export const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Upload Policy', icon: UploadCloud },
  { id: 'policy', label: 'Policy Details', icon: FileText },
  { id: 'estimation', label: 'Cost Estimation', icon: Calculator },
  { id: 'expenses', label: 'Manual Expenses', icon: Activity },
  { id: 'verification', label: 'Policy Verification', icon: ShieldCheck },
  { id: 'simulation', label: 'Scenario Simulation', icon: BarChart3 },
  { id: 'reports', label: 'Reports', icon: FileCheck2 },
  { id: 'account', label: 'My Account & History', icon: UserCircle2 },
];

export default function Navbar({ activeTab, setActiveTab, backendOnline, z3Status, user, onLogout }) {
  return (
    <aside className="w-full lg:w-64 bg-slate-900 text-slate-100 flex flex-col shrink-0 lg:min-h-screen">
      <div className="p-5 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-teal-600 text-white">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold text-base leading-tight">HealthGuard Verify</h1>
            <p className="text-xs text-slate-400">Policy &amp; Z3 Risk Engine</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 p-3 flex lg:flex-col gap-1 overflow-x-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition whitespace-nowrap ${
                active
                  ? 'bg-teal-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800 text-xs space-y-2.5">
        {user && (
          <div className="flex items-center justify-between gap-2 pb-2 border-b border-slate-800">
            <div className="min-w-0">
              <p className="font-semibold text-slate-100 truncate">{user.full_name}</p>
              <p className="text-[11px] text-slate-400 truncate">{user.email}</p>
            </div>
            <button
              onClick={onLogout}
              title="Logout"
              className="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-600 text-slate-300 hover:text-white transition"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        )}
        <div className="hidden lg:flex items-center justify-between">
          <span className="text-slate-400">FastAPI Backend</span>
          <span
            className={`inline-flex items-center gap-1 font-medium ${
              backendOnline ? 'text-emerald-400' : 'text-amber-400'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${backendOnline ? 'bg-emerald-400' : 'bg-amber-400'}`} />
            {backendOnline ? 'Connected' : 'Checking...'}
          </span>
        </div>
        <div className="hidden lg:flex items-center justify-between">
          <span className="text-slate-400">Z3 Solver</span>
          <span className="inline-flex items-center gap-1 font-medium text-teal-300">
            <CheckCircle2 className="w-3.5 h-3.5" />
            {z3Status || 'Ready'}
          </span>
        </div>
      </div>
    </aside>
  );
}
