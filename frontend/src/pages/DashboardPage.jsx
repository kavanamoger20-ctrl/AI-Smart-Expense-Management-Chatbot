import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  Bot,
  PiggyBank,
  ShieldAlert,
  TrendingDown,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../lib/api";
import { formatINR, formatShortDate } from "../lib/format";

const COLORS = ["#10B981", "#8B5CF6", "#3B82F6", "#F59E0B", "#EC4899", "#64748B"];

export default function DashboardPage() {
  const {
    data: balance,
    isLoading: balLoading,
    error: balError,
  } = useQuery({
    queryKey: ["balance"],
    queryFn: () => api.finance.balance(),
  });
  const { data: summary } = useQuery({
    queryKey: ["summary", "month"],
    queryFn: () => api.finance.summary("month"),
  });
  const { data: insights } = useQuery({
    queryKey: ["insights"],
    queryFn: () => api.finance.insights(),
  });
  const { data: transactions = [] } = useQuery({
    queryKey: ["transactions", "recent"],
    queryFn: () => api.finance.transactions({ limit: 6 }),
  });
  const { data: budgets = [] } = useQuery({
    queryKey: ["budgets"],
    queryFn: () => api.finance.budgets(),
  });
  const { data: survivalResp } = useQuery({
    queryKey: ["survival"],
    queryFn: () => api.finance.survival(),
  });
  const { data: goals = [] } = useQuery({
    queryKey: ["savings-goals"],
    queryFn: () => api.finance.savingsGoals(),
  });

  const survival = survivalResp?.plan;
  const mom = insights?.month_over_month;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-charcoal">Financial Overview</h1>
          <p className="text-sm text-slate-500">Live balances, budgets, and spending powered by your records</p>
        </div>
        <Link
          to="/chat"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-mint-500 text-white text-sm font-semibold hover:bg-mint-600 shadow-sm self-start"
        >
          <Bot className="w-4 h-4" />
          Ask SpendSense AI
        </Link>
      </div>

      {balError && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{balError.message || "Failed to load dashboard data from backend."}</span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Available Balance</span>
            <Wallet className="w-4 h-4 text-mint-600" />
          </div>
          <p className="text-2xl font-bold text-charcoal mt-2">
            {balLoading ? "..." : formatINR(balance?.available_balance)}
          </p>
          <p className="text-xs text-slate-400 mt-1">Net across all recorded transactions</p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Monthly Income</span>
            <ArrowDownRight className="w-4 h-4 text-mint-600" />
          </div>
          <p className="text-2xl font-bold text-mint-700 mt-2">
            {balLoading ? "..." : formatINR(balance?.monthly_income)}
          </p>
          <p className="text-xs text-slate-400 mt-1">All-time: {formatINR(balance?.total_income)}</p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Monthly Expenses</span>
            <ArrowUpRight className="w-4 h-4 text-rose-500" />
          </div>
          <p className="text-2xl font-bold text-charcoal mt-2">
            {balLoading ? "..." : formatINR(balance?.monthly_expenses)}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {mom?.expense_change_pct !== null && mom?.expense_change_pct !== undefined
              ? `${mom.expense_change_pct > 0 ? "+" : ""}${mom.expense_change_pct}% vs last month`
              : `All-time: ${formatINR(balance?.total_expenses)}`}
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Monthly Savings</span>
            <PiggyBank className="w-4 h-4 text-lavender-600" />
          </div>
          <p className="text-2xl font-bold text-lavender-600 mt-2">
            {balLoading ? "..." : formatINR(balance?.monthly_savings)}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {balance?.remaining_budget !== null && balance?.remaining_budget !== undefined
              ? `Budget left: ${formatINR(balance.remaining_budget)}`
              : "Set budgets to track limits"}
          </p>
        </div>
      </div>

      {/* Active Survival Mode Banner */}
      {survival && (
        <div className="bg-gradient-to-r from-mint-50 via-white to-lavender-50 rounded-2xl border border-lavender-100 shadow-card p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-xl bg-lavender-100 text-lavender-600 flex items-center justify-center shrink-0">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-lavender-600">
                Money Survival Mode Active
              </p>
              <p className="text-lg font-bold text-charcoal">
                {formatINR(survival.daily_limit)}/day safe limit{" "}
                <span className="text-sm font-normal text-slate-500">
                  ({survival.remaining_days} days until {formatShortDate(survival.next_income_date)})
                </span>
              </p>
            </div>
          </div>
          <Link
            to="/survival"
            className="px-4 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-charcoal hover:bg-slate-50 self-start sm:self-center"
          >
            View Survival Plan
          </Link>
        </div>
      )}

      {/* Charts + Budgets */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-mint-600" />
              <h2 className="font-semibold text-charcoal">This Month&apos;s Spending by Category</h2>
            </div>
            <span className="text-sm font-bold text-charcoal">{formatINR(summary?.total_spent)}</span>
          </div>
          {summary?.by_category?.length > 0 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={summary.by_category.slice(0, 7)} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
                  <XAxis dataKey="category" tick={{ fontSize: 12, fill: "#64748B" }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 12, fill: "#64748B" }} axisLine={false} tickLine={false} />
                  <Tooltip
                    formatter={(val) => formatINR(val)}
                    contentStyle={{ borderRadius: "12px", border: "1px solid #E2E8F0", fontSize: "12px" }}
                  />
                  <Bar dataKey="amount" radius={[8, 8, 0, 0]}>
                    {summary.by_category.slice(0, 7).map((_, idx) => (
                      <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-sm text-slate-400">
              No expenses recorded this month yet. Try telling the AI Assistant what you spent!
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-charcoal">Budget Progress</h2>
            <Link to="/budgets" className="text-xs font-medium text-mint-600 hover:underline">
              Manage
            </Link>
          </div>
          {budgets.length === 0 ? (
            <p className="text-sm text-slate-400 py-8 text-center">No budgets set for this month.</p>
          ) : (
            <div className="space-y-3.5">
              {budgets.slice(0, 5).map((b) => (
                <div key={b.id || b.category} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-medium text-charcoal">{b.category}</span>
                    <span className="text-slate-500">
                      {formatINR(b.spent)} / {formatINR(b.budget_limit)}
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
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
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Spending Insights + Savings Goals */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-charcoal">Spending Insights</h2>
            {mom && (
              <span
                className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-0.5 rounded-full ${
                  (mom.expense_difference || 0) > 0
                    ? "bg-rose-50 text-rose-700"
                    : "bg-mint-50 text-mint-700"
                }`}
              >
                {(mom.expense_difference || 0) > 0 ? (
                  <TrendingUp className="w-3.5 h-3.5" />
                ) : (
                  <TrendingDown className="w-3.5 h-3.5" />
                )}
                {mom.direction}
              </span>
            )}
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50">
              <p className="text-slate-500">Avg Daily Spend</p>
              <p className="font-bold text-charcoal text-sm mt-0.5">
                {formatINR(insights?.patterns?.avg_daily_spend)}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50">
              <p className="text-slate-500">Discretionary Spend</p>
              <p className="font-bold text-charcoal text-sm mt-0.5">
                {formatINR(insights?.unnecessary_expenses?.total)}
              </p>
            </div>
          </div>
          {insights?.outliers?.length > 0 && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200/70 text-xs text-rose-800">
              <strong>Outlier Spend:</strong> {insights.outliers[0].description} ({formatINR(insights.outliers[0].amount)})
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-charcoal">Savings Goals</h2>
            <Link to="/savings" className="text-xs font-medium text-mint-600 hover:underline">
              Manage
            </Link>
          </div>
          {goals.length === 0 ? (
            <p className="text-sm text-slate-400 py-4 text-center">No savings goals yet.</p>
          ) : (
            <div className="space-y-3">
              {goals.slice(0, 3).map((g) => (
                <div key={g.id} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-medium text-charcoal">{g.name}</span>
                    <span className="text-slate-500">
                      {formatINR(g.saved_amount)} / {formatINR(g.target_amount)} ({g.progress_pct}%)
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-mint-500"
                      style={{ width: `${Math.min(100, g.progress_pct)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Recent Transactions */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-charcoal">Recent Transactions</h2>
          <Link to="/transactions" className="text-xs font-medium text-mint-600 hover:underline">
            View all
          </Link>
        </div>
        {transactions.length === 0 ? (
          <p className="text-sm text-slate-400 py-6 text-center">No transactions yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {transactions.map((t) => (
              <div key={t.id} className="py-3 flex items-center justify-between text-sm">
                <div>
                  <p className="font-medium text-charcoal">{t.description}</p>
                  <p className="text-xs text-slate-400">
                    {t.category} • {formatShortDate(t.date)}
                    {t.payment_method ? ` • ${t.payment_method.toUpperCase()}` : ""}
                  </p>
                </div>
                <span className={`font-semibold ${t.type === "income" ? "text-mint-600" : "text-charcoal"}`}>
                  {t.type === "income" ? "+" : "-"}
                  {formatINR(t.amount)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
