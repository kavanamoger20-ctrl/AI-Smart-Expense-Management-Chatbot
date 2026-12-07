import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Plus, Target, Trash2, X } from "lucide-react";
import { api } from "../lib/api";
import { formatINR } from "../lib/format";
import { invalidateAllFinanceQueries } from "../lib/queryInvalidation";

const DEFAULT_EXPENSE_CATEGORIES = [
  "Food",
  "Groceries",
  "Travel",
  "Shopping",
  "Bills",
  "Rent",
  "Health",
  "Education",
  "Entertainment",
  "Subscriptions",
  "Other",
];

export default function BudgetsPage() {
  const queryClient = useQueryClient();
  const [category, setCategory] = useState("Food");
  const [amountLimit, setAmountLimit] = useState("");
  const [alertPct, setAlertPct] = useState("80");
  const [errorMsg, setErrorMsg] = useState("");

  const { data: rawCategories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: () => api.finance.categories(),
    staleTime: 60_000,
  });

  const expenseCategories = useMemo(() => {
    const exp = rawCategories.filter((c) => c.type === "expense").map((c) => c.name);
    return exp.length > 0 ? exp : DEFAULT_EXPENSE_CATEGORIES;
  }, [rawCategories]);

  const { data: budgets = [], isLoading } = useQuery({
    queryKey: ["budgets"],
    queryFn: () => api.finance.budgets(),
  });

  const upsertMutation = useMutation({
    mutationFn: (payload) => api.finance.upsertBudget(payload),
    onSuccess: () => {
      setErrorMsg("");
      setAmountLimit("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not save budget."),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => api.finance.deleteBudget(id),
    onSuccess: () => {
      setErrorMsg("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not delete budget."),
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    const num = Number(amountLimit);
    if (!num || num <= 0) return;
    upsertMutation.mutate({
      category,
      amount_limit: num,
      alert_threshold_pct: Number(alertPct) || 80,
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-charcoal">Monthly Budgets</h1>
        <p className="text-sm text-slate-500">Set category spending caps and get automatic alerts</p>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center justify-between">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg("")}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end"
      >
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Category</label>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            {expenseCategories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Monthly Limit (₹)</label>
          <input
            type="number"
            required
            min="1"
            value={amountLimit}
            onChange={(e) => setAmountLimit(e.target.value)}
            placeholder="5000"
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Alert At (%)</label>
          <input
            type="number"
            min="10"
            max="100"
            value={alertPct}
            onChange={(e) => setAlertPct(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={upsertMutation.isPending}
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-mint-500 text-white text-sm font-semibold hover:bg-mint-600 disabled:opacity-50 shadow-sm"
        >
          <Plus className="w-4 h-4" />
          {upsertMutation.isPending ? "Saving..." : "Save Budget"}
        </button>
      </form>

      {isLoading ? (
        <p className="text-sm text-slate-400">Loading budgets...</p>
      ) : budgets.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-10 text-center text-sm text-slate-400">
          No budgets set for this month. Add one above or ask the AI Assistant!
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {budgets.map((b) => (
            <div key={b.id} className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Target className="w-4 h-4 text-mint-600" />
                  <h3 className="font-semibold text-charcoal">{b.category}</h3>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setCategory(b.category);
                      setAmountLimit(String(b.budget_limit));
                    }}
                    className="text-xs text-mint-600 hover:underline font-medium"
                  >
                    Edit
                  </button>
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                    {b.percent_used}%
                  </span>
                  <button
                    type="button"
                    onClick={() => deleteMutation.mutate(b.id)}
                    className="p-1 text-slate-400 hover:text-rose-600"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div className="w-full h-2.5 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    b.status === "exceeded"
                      ? "bg-rose-500"
                      : b.status === "warning"
                      ? "bg-amber-500"
                      : "bg-mint-500"
                  }`}
                  style={{ width: `${Math.min(100, b.percent_used)}%` }}
                />
              </div>

              <div className="flex justify-between text-xs text-slate-500">
                <span>Spent: <strong className="text-charcoal">{formatINR(b.spent)}</strong></span>
                <span>Remaining: <strong className="text-charcoal">{formatINR(b.remaining)}</strong></span>
                <span>Limit: <strong className="text-charcoal">{formatINR(b.budget_limit)}</strong></span>
              </div>

              {b.alert && (
                <div className="flex items-start gap-2 p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{b.alert}</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
