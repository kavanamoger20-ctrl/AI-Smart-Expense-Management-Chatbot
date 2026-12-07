import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Plus, ShieldAlert, Trash2, X } from "lucide-react";
import { api } from "../lib/api";
import { formatINR, formatShortDate } from "../lib/format";
import { invalidateAllFinanceQueries } from "../lib/queryInvalidation";

export default function SurvivalPage() {
  const queryClient = useQueryClient();
  const [balance, setBalance] = useState("");
  const [nextIncomeDate, setNextIncomeDate] = useState("");
  const [essentialDaily, setEssentialDaily] = useState("150");
  const [reserve, setReserve] = useState("0");
  const [upcoming, setUpcoming] = useState([]);
  const [billTitle, setBillTitle] = useState("");
  const [billAmount, setBillAmount] = useState("");
  const [hydratedPlanId, setHydratedPlanId] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["survival"],
    queryFn: () => api.finance.survival(),
  });

  const plan = data?.plan;

  useEffect(() => {
    if (plan && plan.id && hydratedPlanId !== plan.id) {
      setBalance(String(plan.current_balance ?? ""));
      setNextIncomeDate(String(plan.next_income_date || "").slice(0, 10));
      setEssentialDaily(String(plan.essential_daily_expenses ?? 0));
      setReserve(String(plan.emergency_reserve ?? 0));
      setUpcoming(Array.isArray(plan.upcoming_expenses) ? plan.upcoming_expenses : []);
      setHydratedPlanId(plan.id);
    }
  }, [plan, hydratedPlanId]);

  const calcMutation = useMutation({
    mutationFn: (payload) => api.finance.calculateSurvival(payload),
    onSuccess: (saved) => {
      setErrorMsg("");
      if (saved?.id) setHydratedPlanId(saved.id);
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not calculate survival plan."),
  });

  const addBill = () => {
    const amt = Number(billAmount);
    if (!billTitle.trim() || !amt || amt <= 0) return;
    setUpcoming((prev) => [...prev, { title: billTitle.trim(), amount: amt }]);
    setBillTitle("");
    setBillAmount("");
  };

  const handleCalculate = (e) => {
    e.preventDefault();
    setErrorMsg("");
    if (balance === "" || !nextIncomeDate) return;
    calcMutation.mutate({
      balance: Number(balance),
      next_income_date: nextIncomeDate,
      upcoming_expenses: upcoming,
      essential_daily_expenses: Number(essentialDaily || 0),
      emergency_reserve: Number(reserve || 0),
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-charcoal">Money Survival Mode</h1>
        <p className="text-sm text-slate-500">
          Stretch your remaining balance safely until your next income date — auto-recalculates after every expense
        </p>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center justify-between">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg("")}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Calculator Form */}
        <form
          onSubmit={handleCalculate}
          className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4"
        >
          <h2 className="font-semibold text-charcoal">Configure Survival Plan</h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Current Balance (₹)</label>
              <input
                type="number"
                required
                min="0"
                step="any"
                value={balance}
                onChange={(e) => setBalance(e.target.value)}
                placeholder="3000"
                className="w-full px-3 py-2 rounded-xl border border-slate-200"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Next Income Date</label>
              <input
                type="date"
                required
                value={nextIncomeDate}
                onChange={(e) => setNextIncomeDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Essential Daily Spend (₹)</label>
              <input
                type="number"
                min="0"
                step="any"
                value={essentialDaily}
                onChange={(e) => setEssentialDaily(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Emergency Reserve (₹)</label>
              <input
                type="number"
                min="0"
                step="any"
                value={reserve}
                onChange={(e) => setReserve(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200"
              />
            </div>
          </div>

          <div className="space-y-2 pt-2 border-t border-slate-100">
            <label className="block text-xs font-medium text-slate-600">Upcoming Fixed Bills (optional)</label>
            <div className="flex gap-2">
              <input
                type="text"
                value={billTitle}
                onChange={(e) => setBillTitle(e.target.value)}
                placeholder="e.g. WiFi bill"
                className="flex-1 px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
              <input
                type="number"
                min="1"
                step="any"
                value={billAmount}
                onChange={(e) => setBillAmount(e.target.value)}
                placeholder="₹ Amount"
                className="w-28 px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
              <button
                type="button"
                onClick={addBill}
                className="px-3 py-2 rounded-xl bg-slate-100 text-charcoal hover:bg-slate-200 text-xs font-medium"
              >
                <Plus className="w-4 h-4" />
              </button>
            </div>
            {upcoming.map((u, idx) => (
              <div key={idx} className="flex items-center justify-between text-xs px-3 py-1.5 rounded-lg bg-slate-50">
                <span>{u.title} — {formatINR(u.amount)}</span>
                <button
                  type="button"
                  onClick={() => setUpcoming((prev) => prev.filter((_, i) => i !== idx))}
                  className="text-rose-500"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>

          <button
            type="submit"
            disabled={calcMutation.isPending}
            className="w-full py-2.5 rounded-xl bg-mint-500 text-white text-sm font-semibold hover:bg-mint-600 disabled:opacity-50 shadow-sm"
          >
            {calcMutation.isPending ? "Calculating..." : "Activate / Update Survival Plan"}
          </button>
        </form>

        {/* Active Plan Display */}
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-lavender-600" />
            <h2 className="font-semibold text-charcoal">Active Survival Plan</h2>
          </div>

          {isLoading ? (
            <p className="text-sm text-slate-400">Loading active plan...</p>
          ) : !plan ? (
            <p className="text-sm text-slate-400 py-10 text-center">
              No active survival plan yet. Configure one on the left or tell the AI Assistant:{" "}
              <em>&ldquo;I have ₹3,000 left for the next 15 days.&rdquo;</em>
            </p>
          ) : (
            <>
              <div className="p-5 rounded-2xl bg-gradient-to-br from-mint-50 to-lavender-50 flex items-center justify-between">
                <div>
                  <p className="text-xs font-medium text-slate-600">Safe Daily Limit</p>
                  <p className="text-3xl font-bold text-mint-700 mt-1">{formatINR(plan.daily_limit)}/day</p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-500">Weekly Limit</p>
                  <p className="text-lg font-bold text-charcoal">{formatINR(plan.weekly_limit)}/wk</p>
                  <p className="text-xs text-lavender-600 font-medium mt-1">
                    {plan.remaining_days} days left
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-50">
                  <p className="text-slate-500">Current Balance</p>
                  <p className="font-bold text-charcoal text-sm mt-0.5">{formatINR(plan.current_balance)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50">
                  <p className="text-slate-500">Next Income Date</p>
                  <p className="font-bold text-charcoal text-sm mt-0.5">{formatShortDate(plan.next_income_date)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50">
                  <p className="text-slate-500">Upcoming Bills Subtracted</p>
                  <p className="font-bold text-charcoal text-sm mt-0.5">{formatINR(plan.upcoming_expenses_total)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50">
                  <p className="text-slate-500">Emergency Reserve</p>
                  <p className="font-bold text-charcoal text-sm mt-0.5">{formatINR(plan.emergency_reserve)}</p>
                </div>
              </div>

              {plan.shortage_warning && (
                <div className="flex items-start gap-2 p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    Shortage Warning: your spendable pool is short by{" "}
                    <strong>{formatINR(plan.shortage_amount)}</strong> relative to your essential daily needs.
                  </span>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
