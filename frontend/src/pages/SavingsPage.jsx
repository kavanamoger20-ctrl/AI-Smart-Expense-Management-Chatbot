import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calculator, PiggyBank, Plus, Sparkles, Trash2, X } from "lucide-react";
import { api } from "../lib/api";
import { formatINR, formatShortDate } from "../lib/format";
import { invalidateAllFinanceQueries } from "../lib/queryInvalidation";

const SIM_CATEGORIES = ["Shopping", "Entertainment", "Travel", "Food", "Education", "Health", "Other"];

export default function SavingsPage() {
  const queryClient = useQueryClient();
  const [errorMsg, setErrorMsg] = useState("");

  // Savings goal form
  const [goalName, setGoalName] = useState("");
  const [targetAmount, setTargetAmount] = useState("");
  const [savedAmount, setSavedAmount] = useState("");
  const [targetDate, setTargetDate] = useState("");
  const [contribAmount, setContribAmount] = useState({});

  // Purchase simulator form
  const [simItem, setSimItem] = useState("");
  const [simPrice, setSimPrice] = useState("");
  const [simCategory, setSimCategory] = useState("Shopping");
  const [simResult, setSimResult] = useState(null);

  const { data: goals = [], isLoading: goalsLoading } = useQuery({
    queryKey: ["savings-goals"],
    queryFn: () => api.finance.savingsGoals(),
  });

  const { data: suggestions } = useQuery({
    queryKey: ["savings-suggestions"],
    queryFn: () => api.finance.savingsSuggestions(),
  });

  const createGoalMutation = useMutation({
    mutationFn: (payload) => api.finance.createSavingsGoal(payload),
    onSuccess: () => {
      setErrorMsg("");
      setGoalName("");
      setTargetAmount("");
      setSavedAmount("");
      setTargetDate("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not create savings goal."),
  });

  const contribMutation = useMutation({
    mutationFn: ({ id, amount }) => api.finance.contributeSavingsGoal(id, amount),
    onSuccess: () => {
      setErrorMsg("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not update savings goal."),
  });

  const deleteGoalMutation = useMutation({
    mutationFn: (id) => api.finance.deleteSavingsGoal(id),
    onSuccess: () => {
      setErrorMsg("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not delete savings goal."),
  });

  const simMutation = useMutation({
    mutationFn: (payload) => api.finance.simulatePurchase(payload),
    onSuccess: (res) => {
      setErrorMsg("");
      setSimResult(res);
    },
    onError: (err) => setErrorMsg(err.message || "Could not simulate purchase."),
  });

  const handleCreateGoal = (e) => {
    e.preventDefault();
    if (!goalName.trim() || !targetAmount) return;
    createGoalMutation.mutate({
      name: goalName.trim(),
      target_amount: Number(targetAmount),
      saved_amount: Number(savedAmount || 0),
      target_date: targetDate || null,
    });
  };

  const handleSimulate = (e) => {
    e.preventDefault();
    if (!simItem.trim() || !simPrice) return;
    simMutation.mutate({
      item: simItem.trim(),
      price: Number(simPrice),
      category: simCategory,
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-charcoal">Savings Goals &amp; Purchase Simulator</h1>
        <p className="text-sm text-slate-500">
          Track savings milestones, test purchases safely without creating transactions, and cut discretionary spend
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
        {/* Purchase Simulator */}
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Calculator className="w-5 h-5 text-lavender-600" />
            <h2 className="font-semibold text-charcoal">What-If Purchase Simulator</h2>
          </div>
          <form onSubmit={handleSimulate} className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
            <input
              type="text"
              required
              value={simItem}
              onChange={(e) => setSimItem(e.target.value)}
              placeholder="Item (e.g. Headphones)"
              className="sm:col-span-2 px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
            <input
              type="number"
              required
              min="1"
              step="any"
              value={simPrice}
              onChange={(e) => setSimPrice(e.target.value)}
              placeholder="₹ Price"
              className="px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
            <select
              value={simCategory}
              onChange={(e) => setSimCategory(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
            >
              {SIM_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <button
              type="submit"
              disabled={simMutation.isPending}
              className="sm:col-span-4 px-4 py-2 rounded-xl bg-lavender-500 text-white text-sm font-semibold hover:bg-lavender-600 disabled:opacity-50"
            >
              {simMutation.isPending ? "Simulating..." : "Simulate Purchase"}
            </button>
          </form>

          {simResult && (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-sm text-charcoal">
                  {simResult.item} ({formatINR(simResult.price)})
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full font-semibold ${
                    simResult.impact_level === "Safe"
                      ? "bg-mint-100 text-mint-700"
                      : simResult.impact_level === "Caution"
                      ? "bg-amber-100 text-amber-800"
                      : "bg-rose-100 text-rose-700"
                  }`}
                >
                  {simResult.impact_level}
                </span>
              </div>
              <p className="text-slate-600">
                Balance: {formatINR(simResult.current_balance)} →{" "}
                <strong>{formatINR(simResult.balance_after_purchase)}</strong>
              </p>
              <p className="text-slate-600">{simResult.reason}</p>
            </div>
          )}
        </div>

        {/* AI Savings Suggestions */}
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-mint-600" />
              <h2 className="font-semibold text-charcoal">Smart Savings Opportunities</h2>
            </div>
            {suggestions?.estimated_achievable_savings > 0 && (
              <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-mint-50 text-mint-700">
                Save up to {formatINR(suggestions.estimated_achievable_savings)}
              </span>
            )}
          </div>
          {!suggestions?.suggestions?.length ? (
            <p className="text-sm text-slate-400 py-4">
              Record a few expenses so SpendSense can identify discretionary savings opportunities.
            </p>
          ) : (
            <ul className="space-y-2 text-xs">
              {suggestions.suggestions.map((s) => (
                <li key={s.category} className="p-3 rounded-xl bg-slate-50 flex justify-between gap-2">
                  <span className="text-slate-700">{s.tip}</span>
                  <strong className="text-mint-700 shrink-0">+{formatINR(s.suggested_savings)}</strong>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Create Savings Goal */}
      <form
        onSubmit={handleCreateGoal}
        className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 grid grid-cols-1 sm:grid-cols-5 gap-3 items-end"
      >
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Goal Name</label>
          <input
            type="text"
            required
            value={goalName}
            onChange={(e) => setGoalName(e.target.value)}
            placeholder="Emergency Fund"
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Target (₹)</label>
          <input
            type="number"
            required
            min="1"
            step="any"
            value={targetAmount}
            onChange={(e) => setTargetAmount(e.target.value)}
            placeholder="20000"
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Saved Already (₹)</label>
          <input
            type="number"
            min="0"
            step="any"
            value={savedAmount}
            onChange={(e) => setSavedAmount(e.target.value)}
            placeholder="0"
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Target Date</label>
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={createGoalMutation.isPending}
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-mint-500 text-white text-sm font-semibold hover:bg-mint-600 disabled:opacity-50 shadow-sm"
        >
          <Plus className="w-4 h-4" />
          {createGoalMutation.isPending ? "Adding..." : "Add Goal"}
        </button>
      </form>

      {/* Goals List */}
      {goalsLoading ? (
        <p className="text-sm text-slate-400">Loading savings goals...</p>
      ) : goals.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-10 text-center text-sm text-slate-400">
          No savings goals yet. Create one above or ask the AI Assistant!
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {goals.map((g) => (
            <div key={g.id} className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <PiggyBank className="w-4 h-4 text-mint-600" />
                  <h3 className="font-semibold text-charcoal">{g.name}</h3>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs px-2.5 py-0.5 rounded-full bg-mint-50 text-mint-700 font-semibold">
                    {g.progress_pct}%
                  </span>
                  <button
                    type="button"
                    onClick={() => deleteGoalMutation.mutate(g.id)}
                    className="p-1 text-slate-400 hover:text-rose-600"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div className="w-full h-2.5 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-mint-500"
                  style={{ width: `${Math.min(100, g.progress_pct)}%` }}
                />
              </div>

              <div className="flex justify-between text-xs text-slate-500">
                <span>Saved: <strong className="text-charcoal">{formatINR(g.saved_amount)}</strong></span>
                <span>Target: <strong className="text-charcoal">{formatINR(g.target_amount)}</strong></span>
              </div>

              {g.target_date && (
                <p className="text-xs text-slate-500">
                  Target: {formatShortDate(g.target_date)} • Need{" "}
                  <strong className="text-charcoal">{formatINR(g.required_monthly_savings)}/mo</strong>
                </p>
              )}

              <div className="flex gap-2 pt-1">
                <input
                  type="number"
                  min="1"
                  step="any"
                  value={contribAmount[g.id] || ""}
                  onChange={(e) => setContribAmount((prev) => ({ ...prev, [g.id]: e.target.value }))}
                  placeholder="Add ₹"
                  className="flex-1 px-3 py-1.5 rounded-xl border border-slate-200 text-xs"
                />
                <button
                  type="button"
                  disabled={contribMutation.isPending}
                  onClick={() => {
                    const amt = Number(contribAmount[g.id]);
                    if (!amt || amt <= 0) return;
                    contribMutation.mutate({ id: g.id, amount: amt });
                    setContribAmount((prev) => ({ ...prev, [g.id]: "" }));
                  }}
                  className="px-3 py-1.5 rounded-xl bg-mint-500 text-white text-xs font-semibold hover:bg-mint-600 disabled:opacity-50"
                >
                  Contribute
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
