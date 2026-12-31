import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, X } from 'lucide-react';
import Navbar from './components/Navbar';
import DashboardSection from './components/DashboardSection';
import UploadPolicySection from './components/UploadPolicySection';
import PolicyDetailsSection from './components/PolicyDetailsSection';
import CostEstimationSection from './components/CostEstimationSection';
import ManualExpenseSection from './components/ManualExpenseSection';
import VerificationSection from './components/VerificationSection';
import SimulationSection from './components/SimulationSection';
import ReportsSection from './components/ReportsSection';
import AccountSection from './components/AccountSection';
import WelcomeAuthPage from './components/WelcomeAuthPage';
import AdminNavbar from './components/admin/AdminNavbar';
import AdminDashboardSection from './components/admin/AdminDashboardSection';
import AdminUsersSection from './components/admin/AdminUsersSection';
import AdminTreatmentsSection from './components/admin/AdminTreatmentsSection';
import AdminRulesSection from './components/admin/AdminRulesSection';
import AdminMonitoringSection from './components/admin/AdminMonitoringSection';
import AdminAnalyticsSection from './components/admin/AdminAnalyticsSection';
import { api } from './services/api';
import { supabase } from './services/supabaseClient';

const DEFAULT_POLICY = {
  policyholder_name: '',
  policy_name: 'Family Health Optima',
  insurer_name: 'Star Health',
  policy_number: '',
  sum_insured: 500000,
  room_rent_limit_per_day: 5000,
  room_rent_limit_percent: null,
  icu_limit_per_day: 10000,
  waiting_period_days: 30,
  ped_waiting_period_months: 24,
  co_payment_percent: 10,
  deductible_amount: 5000,
  pre_hospitalization_days: 60,
  post_hospitalization_days: 90,
  exclusions: ['Cosmetic / Aesthetic Surgery', 'Dental Treatment (Non-Accidental)'],
  sub_limits: { Cataract: 40000 },
};

const DEFAULT_EXPENSES = {
  treatment_name: 'Appendectomy (Laparoscopic)',
  treatment_id: null,
  hospitalization_days: 3,
  icu_days: 0,
  room_category: 'Single Private',
  policy_tenure_days: 400,
  is_pre_existing_condition: false,
  room_charges: 18000,
  icu_charges: 0,
  surgery_charges: 40000,
  medicines: 12000,
  tests: 8000,
  doctor_fees: 8000,
  nursing_charges: 5000,
  other_expenses: 3000,
};

export default function App() {
  const [authLoading, setAuthLoading] = useState(true);
  const [currentUser, setCurrentUser] = useState(null);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [adminTab, setAdminTab] = useState('admin-dashboard');
  const [backendOnline, setBackendOnline] = useState(false);
  const [policy, setPolicy] = useState(DEFAULT_POLICY);
  const [policyId, setPolicyId] = useState(null);
  const [unavailableFields, setUnavailableFields] = useState([]);
  const [confidenceNotes, setConfidenceNotes] = useState({});
  const [treatments, setTreatments] = useState([]);
  const [selectedTreatmentId, setSelectedTreatmentId] = useState('');
  const [expenses, setExpenses] = useState(DEFAULT_EXPENSES);
  const [verification, setVerification] = useState(null);
  const [simulationData, setSimulationData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);

  const notify = (type, message) => {
    setToast({ type, message });
    setTimeout(() => setToast(null), 5000);
  };

  const loadTreatments = () => {
    api
      .listTreatments()
      .then((res) => {
        const list = res.treatments || [];
        setTreatments(list);
        if (list.length > 0 && !selectedTreatmentId) {
          setSelectedTreatmentId(list[0].id);
        }
      })
      .catch(() => {});
  };

  const syncAuthenticatedUser = async () => {
    try {
      const { data } = await supabase.auth.getSession();
      if (!data?.session) {
        setCurrentUser(null);
        return;
      }
      const me = await api.getMe();
      setCurrentUser(me);
      if (me.role === 'admin') {
        setAdminTab('admin-dashboard');
      } else {
        setActiveTab('dashboard');
      }
    } catch (err) {
      await supabase.auth.signOut();
      setCurrentUser(null);
      notify('error', err.message || 'Session verification failed.');
    } finally {
      setAuthLoading(false);
    }
  };

  useEffect(() => {
    api
      .health()
      .then((res) => setBackendOnline(res.status === 'ok'))
      .catch(() => setBackendOnline(false));

    loadTreatments();
    syncAuthenticatedUser();

    const { data: authListener } = supabase.auth.onAuthStateChange((event) => {
      if (event === 'SIGNED_OUT') {
        setCurrentUser(null);
        setVerification(null);
        setSimulationData(null);
        setPolicyId(null);
      }
    });
    return () => authListener?.subscription?.unsubscribe();
  }, []);

  const handleLogout = async () => {
    await supabase.auth.signOut();
    setCurrentUser(null);
    setVerification(null);
    setSimulationData(null);
    setPolicyId(null);
    notify('success', 'Logged out successfully.');
  };

  const handlePolicyExtracted = (result, filename) => {
    const ext = result.extracted || {};
    setPolicy((prev) => ({
      ...prev,
      policyholder_name: ext.policyholder_name ?? '',
      policy_name: ext.policy_name ?? prev.policy_name,
      insurer_name: ext.insurer_name ?? prev.insurer_name,
      policy_number: ext.policy_number ?? '',
      sum_insured: ext.sum_insured ?? '',
      room_rent_limit_per_day: ext.room_rent_limit_per_day ?? null,
      room_rent_limit_percent: ext.room_rent_limit_percent ?? null,
      icu_limit_per_day: ext.icu_limit_per_day ?? null,
      waiting_period_days: ext.waiting_period_days ?? 30,
      ped_waiting_period_months: ext.ped_waiting_period_months ?? 24,
      co_payment_percent: ext.co_payment_percent ?? 0,
      deductible_amount: ext.deductible_amount ?? 0,
      pre_hospitalization_days: ext.pre_hospitalization_days ?? 30,
      post_hospitalization_days: ext.post_hospitalization_days ?? 60,
      exclusions: ext.exclusions ?? [],
      sub_limits: ext.sub_limits ?? {},
      raw_extracted_fields: ext,
      source_filename: filename,
    }));
    setUnavailableFields(result.unavailable_fields || []);
    setConfidenceNotes(result.confidence_notes || {});
    setPolicyId(null);
    setActiveTab('policy');
  };

  const handleApplyEstimate = (estimatedExpenses) => {
    setExpenses((prev) => ({ ...prev, ...estimatedExpenses }));
    notify('success', `Applied illustrative estimates for ${estimatedExpenses.treatment_name}.`);
    setActiveTab('expenses');
  };

  const buildSanitizedPolicy = () => ({
    ...policy,
    sum_insured: Number(policy.sum_insured || 0),
    room_rent_limit_per_day:
      policy.room_rent_limit_per_day === '' || policy.room_rent_limit_per_day === null
        ? null
        : Number(policy.room_rent_limit_per_day),
    icu_limit_per_day:
      policy.icu_limit_per_day === '' || policy.icu_limit_per_day === null
        ? null
        : Number(policy.icu_limit_per_day),
  });

  const handleRunVerification = async () => {
    setLoading(true);
    try {
      const res = await api.verifyClaim({
        policy: buildSanitizedPolicy(),
        policy_id: policyId,
        expenses,
        save_simulation: true,
      });
      setVerification(res);
      setActiveTab('verification');
      notify('success', `Verification complete — Z3 Solver: ${res.z3_verification.status}`);
    } catch (err) {
      notify('error', err.message || 'Verification failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRunSimulation = async () => {
    if (!selectedTreatmentId) return;
    setLoading(true);
    try {
      const res = await api.simulateScenarios({
        policy: buildSanitizedPolicy(),
        treatment_id: selectedTreatmentId,
        room_category: expenses.room_category,
        policy_tenure_days: expenses.policy_tenure_days,
        is_pre_existing_condition: expenses.is_pre_existing_condition,
      });
      setSimulationData(res);
      notify('success', `Simulated Low, Average & High scenarios for ${res.treatment_name}.`);
    } catch (err) {
      notify('error', err.message || 'Scenario simulation failed.');
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-900 text-slate-200 text-sm">
        Verifying secure session...
      </div>
    );
  }

  if (!currentUser) {
    return <WelcomeAuthPage onAuthSuccess={syncAuthenticatedUser} />;
  }

  const toastBanner = toast && (
    <div
      className={`fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-xl shadow-lg text-sm font-medium border ${
        toast.type === 'error'
          ? 'bg-rose-50 border-rose-200 text-rose-900'
          : 'bg-emerald-50 border-emerald-200 text-emerald-900'
      }`}
    >
      {toast.type === 'error' ? (
        <AlertCircle className="w-4 h-4 text-rose-600" />
      ) : (
        <CheckCircle2 className="w-4 h-4 text-emerald-600" />
      )}
      <span>{toast.message}</span>
      <button onClick={() => setToast(null)} className="ml-2 text-slate-400 hover:text-slate-600">
        <X className="w-4 h-4" />
      </button>
    </div>
  );

  // Strict Role-Based Dashboard Routing: Admin vs Normal User
  if (currentUser.role === 'admin') {
    return (
      <div className="min-h-screen flex flex-col lg:flex-row bg-slate-50">
        <AdminNavbar
          activeTab={adminTab}
          setActiveTab={setAdminTab}
          user={currentUser}
          onLogout={handleLogout}
        />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
          {toastBanner}
          {adminTab === 'admin-dashboard' && <AdminDashboardSection notify={notify} />}
          {adminTab === 'admin-users' && (
            <AdminUsersSection currentAdminId={currentUser.id} notify={notify} />
          )}
          {adminTab === 'admin-treatments' && (
            <AdminTreatmentsSection notify={notify} onDataChanged={loadTreatments} />
          )}
          {adminTab === 'admin-rules' && <AdminRulesSection notify={notify} />}
          {adminTab === 'admin-monitoring' && <AdminMonitoringSection notify={notify} />}
          {adminTab === 'admin-analytics' && <AdminAnalyticsSection notify={notify} />}
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-slate-50">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        backendOnline={backendOnline}
        z3Status={verification?.z3_verification?.status}
        user={currentUser}
        onLogout={handleLogout}
      />

      <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        {toastBanner}

        {activeTab === 'dashboard' && (
          <DashboardSection
            policy={policy}
            expenses={expenses}
            verification={verification}
            simulationData={simulationData}
            onNavigate={setActiveTab}
          />
        )}

        {activeTab === 'upload' && (
          <UploadPolicySection onPolicyExtracted={handlePolicyExtracted} notify={notify} />
        )}

        {activeTab === 'policy' && (
          <PolicyDetailsSection
            policy={policy}
            setPolicy={setPolicy}
            unavailableFields={unavailableFields}
            confidenceNotes={confidenceNotes}
            policyId={policyId}
            setPolicyId={setPolicyId}
            notify={notify}
            onNext={() => setActiveTab('estimation')}
          />
        )}

        {activeTab === 'estimation' && (
          <CostEstimationSection
            treatments={treatments}
            selectedTreatmentId={selectedTreatmentId}
            setSelectedTreatmentId={setSelectedTreatmentId}
            onApplyEstimate={handleApplyEstimate}
            notify={notify}
          />
        )}

        {activeTab === 'expenses' && (
          <ManualExpenseSection
            expenses={expenses}
            setExpenses={setExpenses}
            onRunVerification={handleRunVerification}
            loading={loading}
          />
        )}

        {activeTab === 'verification' && (
          <VerificationSection
            verification={verification}
            onRunVerification={handleRunVerification}
            loading={loading}
          />
        )}

        {activeTab === 'simulation' && (
          <SimulationSection
            treatments={treatments}
            selectedTreatmentId={selectedTreatmentId}
            setSelectedTreatmentId={setSelectedTreatmentId}
            simulationData={simulationData}
            onRunSimulation={handleRunSimulation}
            loading={loading}
          />
        )}

        {activeTab === 'reports' && (
          <ReportsSection
            policy={policy}
            expenses={expenses}
            verification={verification}
            simulationData={simulationData}
            notify={notify}
          />
        )}

        {activeTab === 'account' && (
          <AccountSection
            user={currentUser}
            onProfileUpdated={(updated) => setCurrentUser((u) => ({ ...u, full_name: updated.full_name }))}
            onLoadPolicy={(p) => {
              setPolicy(p);
              setPolicyId(p.id);
              setActiveTab('policy');
              notify('success', `Loaded policy '${p.policy_name}'.`);
            }}
            onLogout={handleLogout}
            notify={notify}
          />
        )}
      </main>
    </div>
  );
}
