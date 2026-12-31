import React from 'react';
import {
  Activity,
  BarChart3,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Scale,
  ShieldAlert,
  Stethoscope,
  Users,
} from 'lucide-react';

export const ADMIN_NAV_ITEMS = [
  { id: 'admin-dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'admin-users', label: 'User Management', icon: Users },
  { id: 'admin-treatments', label: 'Treatment & Cost Management', icon: Stethoscope },
  { id: 'admin-rules', label: 'Policy Rules Management', icon: Scale },
  { id: 'admin-monitoring', label: 'Verification Monitoring', icon: Activity },
  { id: 'admin-analytics', label: 'Reports & Analytics', icon: BarChart3 },
];

export default function AdminNavbar({ activeTab, setActiveTab, user, onLogout }) {
  return (
    <aside className="w-full lg:w-72 bg-slate-950 text-slate-100 flex flex-col shrink-0 lg:min-h-screen">
      <div className="p-5 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-amber-500 text-slate-950">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold text-base leading-tight">HealthGuard Admin</h1>
            <p className="text-xs text-amber-300">System Control &amp; Analytics</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 p-3 flex lg:flex-col gap-1 overflow-x-auto">
        {ADMIN_NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition whitespace-nowrap ${
                active
                  ? 'bg-amber-500 text-slate-950 font-semibold shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800 text-xs space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="font-semibold text-white truncate">{user.full_name}</p>
            <p className="text-[11px] text-amber-300 uppercase tracking-wider font-semibold">Administrator</p>
          </div>
          <button
            onClick={onLogout}
            title="Logout"
            className="p-2 rounded-lg bg-slate-800 hover:bg-rose-600 text-slate-300 hover:text-white transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  );
}
