import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  Edit3,
  PiggyBank,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Tag,
  Trash2,
  TrendingDown,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatINR, formatShortDate } from "../../lib/format";

const CHART_COLORS = ["#10B981", "#8B5CF6", "#3B82F6", "#F59E0B", "#EC4899", "#64748B"];

const COMMON_CATEGORIES = [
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

function TransactionConfirmationCard({ card, onUndoTransaction, onChangeCategory, onEditTransaction }) {
  const tx = card.data || {};
  const [editingCat, setEditingCat] = useState(false);
  const [editingAmt, setEditingAmt] = useState(false);
  const [newAmount, setNewAmount] = useState(String(tx.amount || ""));
  const [busy, setBusy] = useState(false);

  const isIncome = tx.type === "income";

  const handleCatSelect = async (cat) => {
    setBusy(true);
    try {
      await onChangeCategory?.(tx.id, cat);
      setEditingCat(false);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    const parsed = Number(newAmount);
    if (!parsed || parsed <= 0) return;
    setBusy(true);
    try {
      await onEditTransaction?.(tx.id, { amount: parsed });
      setEditingAmt(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div
            className={`w-9 h-9 rounded-xl flex items-center justify-center ${
              isIncome ? "bg-mint-50 text-mint-600" : "bg-lavender-50 text-lavender-600"
            }`}
          >
            {isIncome ? <ArrowDownRight className="w-5 h-5" /> : <ArrowUpRight className="w-5 h-5" />}
          </div>
          <div>
            <p className="text-xs font-medium text-slate-500">{card.title}</p>
            <p className="text-lg font-bold text-charcoal">{formatINR(tx.amount)}</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-mint-50 text-mint-700">
          <CheckCircle2 className="w-3.5 h-3.5" />
          {tx.category}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
        <span>Item: <strong className="text-charcoal font-medium">{tx.description}</strong></span>
        <span>Date: <strong className="text-charcoal font-medium">{formatShortDate(tx.date)}</strong></span>
        {tx.payment_method && (
          <span className="uppercase px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
            {tx.payment_method}
          </span>
        )}
      </div>

      {tx.budget_alert && (
        <div className="flex items-start gap-2 p-2.5 rounded-xl bg-amber-50 border border-amber-200/70 text-xs text-amber-800">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{tx.budget_alert}</span>
        </div>
      )}

      {tx.survival_daily_limit !== null && tx.survival_daily_limit !== undefined && (
        <div className="text-xs px-2.5 py-1.5 rounded-xl bg-lavender-50 text-lavender-600 font-medium">
          Survival daily limit recalculated: {formatINR(tx.survival_daily_limit)}/day
        </div>
      )}

      {editingAmt && (
        <form onSubmit={handleSaveEdit} className="flex items-center gap-2 pt-1">
          <input
            type="number"
            min="1"
            step="any"
            value={newAmount}
            onChange={(e) => setNewAmount(e.target.value)}
            className="w-32 px-2.5 py-1.5 text-xs rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-mint-500"
            placeholder="Amount"
          />
          <button
            type="submit"
            disabled={busy}
            className="px-3 py-1.5 text-xs font-medium rounded-lg bg-mint-500 text-white hover:bg-mint-600"
          >
            Save
          </button>
          <button
            type="button"
            onClick={() => setEditingAmt(false)}
            className="px-2 py-1.5 text-xs text-slate-500"
          >
            Cancel
          </button>
        </form>
      )}

      {editingCat && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {COMMON_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              disabled={busy}
              onClick={() => handleCatSelect(cat)}
              className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                cat === tx.category
                  ? "bg-mint-500 text-white border-mint-500"
                  : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-lavender-50"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      )}

      {tx.id && (onEditTransaction || onChangeCategory || onUndoTransaction) && (
        <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-100">
          {onEditTransaction && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setNewAmount(String(tx.amount || ""));
                setEditingAmt((v) => !v);
              }}
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-charcoal px-2 py-1 rounded-lg hover:bg-slate-100"
            >
              <Edit3 className="w-3.5 h-3.5" /> Edit
            </button>
          )}
          {onChangeCategory && (
            <button
              type="button"
              disabled={busy}
              onClick={() => setEditingCat((v) => !v)}
              className="inline-flex items-center gap-1 text-xs font-medium text-lavender-600 hover:bg-lavender-50 px-2 py-1 rounded-lg"
            >
              <Tag className="w-3.5 h-3.5" /> Change Category
            </button>
          )}
          {onUndoTransaction && (
            <button
              type="button"
              disabled={busy}
              onClick={() => onUndoTransaction(tx.id)}
              className="inline-flex items-center gap-1 text-xs font-medium text-rose-600 hover:bg-rose-50 px-2 py-1 rounded-lg ml-auto"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Undo
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function BalanceCard({ card }) {
  const d = card.data || {};
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
          <Wallet className="w-4 h-4 text-mint-600" />
          <span>{card.title}</span>
        </div>
        <span className="text-xs px-2 py-0.5 rounded-full bg-mint-50 text-mint-700 font-medium">
          {d.month_key || "Current"}
        </span>
      </div>
      <div>
        <p className="text-xs text-slate-500">Available Balance</p>
        <p className="text-2xl font-bold text-charcoal">{formatINR(d.available_balance)}</p>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-2 border-t border-slate-100 text-xs">
        <div className="p-2.5 rounded-xl bg-mint-50/70">
          <p className="text-slate-500">Total Income</p>
          <p className="font-semibold text-mint-700 mt-0.5">{formatINR(d.total_income)}</p>
        </div>
        <div className="p-2.5 rounded-xl bg-rose-50/70">
          <p className="text-slate-500">Total Expenses</p>
          <p className="font-semibold text-rose-700 mt-0.5">{formatINR(d.total_expenses)}</p>
        </div>
        <div className="p-2.5 rounded-xl bg-lavender-50">
          <p className="text-slate-500">Monthly Savings</p>
          <p className="font-semibold text-lavender-600 mt-0.5">{formatINR(d.monthly_savings)}</p>
        </div>
        <div className="p-2.5 rounded-xl bg-slate-50">
          <p className="text-slate-500">Remaining Budget</p>
          <p className="font-semibold text-charcoal mt-0.5">
            {d.remaining_budget !== null && d.remaining_budget !== undefined
              ? formatINR(d.remaining_budget)
              : "No budget"}
          </p>
        </div>
      </div>
    </div>
  );
}

function SpendingSummaryCard({ card }) {
  const d = card.data || {};
  const chartData = (d.by_category || []).slice(0, 6);
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">
            {card.title} ({d.period})
          </p>
          <p className="text-xl font-bold text-charcoal mt-0.5">{formatINR(d.total_spent)}</p>
        </div>
        <span className="text-xs text-slate-500">{d.transaction_count || 0} txns</span>
      </div>

      {chartData.length > 0 && (
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
              <XAxis dataKey="category" tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
              <Tooltip
                formatter={(val) => formatINR(val)}
                contentStyle={{ borderRadius: "12px", border: "1px solid #E2E8F0", fontSize: "12px" }}
              />
              <Bar dataKey="amount" radius={[6, 6, 0, 0]}>
                {chartData.map((_, idx) => (
                  <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {chartData.length === 0 && (
        <p className="text-xs text-slate-400 py-3">No expenses recorded in this period.</p>
      )}
    </div>
  );
}

function SpendingAnalysisCard({ card }) {
  const d = card.data || {};
  const mom = d.month_over_month || {};
  const isUp = (mom.expense_difference || 0) > 0;
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-sm font-semibold text-charcoal">{card.title}</p>
        <span
          className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1 rounded-full ${
            isUp ? "bg-rose-50 text-rose-700" : "bg-mint-50 text-mint-700"
          }`}
        >
          {isUp ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
          {mom.expense_change_pct !== null && mom.expense_change_pct !== undefined
            ? `${mom.expense_change_pct > 0 ? "+" : ""}${mom.expense_change_pct}% MoM`
            : "MoM"}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 text-xs">
        <div className="p-2.5 rounded-xl bg-slate-50">
          <p className="text-slate-500">This Month ({d.current_month})</p>
          <p className="font-bold text-charcoal text-sm mt-0.5">{formatINR(d.current_month_expenses)}</p>
        </div>
        <div className="p-2.5 rounded-xl bg-slate-50">
          <p className="text-slate-500">Last Month ({d.last_month})</p>
          <p className="font-bold text-charcoal text-sm mt-0.5">{formatINR(d.last_month_expenses)}</p>
        </div>
      </div>

      {d.highest_categories?.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-slate-500">Top Categories</p>
          <div className="flex flex-wrap gap-1.5">
            {d.highest_categories.slice(0, 3).map((c) => (
              <span key={c.category} className="text-xs px-2.5 py-1 rounded-full bg-lavender-50 text-lavender-600 font-medium">
                {c.category}: {formatINR(c.amount)} ({c.share_pct}%)
              </span>
            ))}
          </div>
        </div>
      )}

      {d.unnecessary_expenses?.count > 0 && (
        <div className="p-2.5 rounded-xl bg-amber-50/80 border border-amber-200/70 text-xs text-amber-900">
          <strong>Discretionary Spend:</strong> {formatINR(d.unnecessary_expenses.total)} across{" "}
          {d.unnecessary_expenses.count} item(s).
        </div>
      )}

      {d.outliers?.length > 0 && (
        <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200/70 text-xs text-rose-800">
          <strong>Outlier Alert:</strong> {d.outliers[0].description} ({formatINR(d.outliers[0].amount)})
        </div>
      )}
    </div>
  );
}

function BudgetStatusCard({ card }) {
  const budgets = card.data?.budgets || [];
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <p className="text-sm font-semibold text-charcoal">{card.title}</p>
      {budgets.length === 0 ? (
        <p className="text-xs text-slate-400">No budgets configured for this month yet.</p>
      ) : (
        <div className="space-y-3">
          {budgets.map((b) => {
            const pct = Math.min(100, Number(b.percent_used || 0));
            const barColor =
              b.status === "exceeded"
                ? "bg-rose-500"
                : b.status === "warning"
                ? "bg-amber-500"
                : "bg-mint-500";
            return (
              <div key={b.category} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-charcoal">{b.category}</span>
                  <span className="text-slate-600">
                    {formatINR(b.spent)} / {formatINR(b.budget_limit)} ({b.percent_used}%)
                  </span>
                </div>
                <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                  <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                </div>
                {b.alert && <p className="text-[11px] text-amber-700">{b.alert}</p>}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function SurvivalModeCard({ card }) {
  const d = card.data || {};
  return (
    <div className="bg-white rounded-2xl border border-lavender-100 shadow-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-lavender-600" />
          <span className="text-sm font-semibold text-charcoal">{card.title}</span>
        </div>
        <span className="text-xs px-2.5 py-0.5 rounded-full bg-lavender-50 text-lavender-600 font-medium">
          {d.remaining_days} days left
        </span>
      </div>

      <div className="p-3.5 rounded-xl bg-gradient-to-r from-mint-50 to-lavender-50 flex items-center justify-between">
        <div>
          <p className="text-xs text-slate-600">Safe Daily Limit</p>
          <p className="text-2xl font-bold text-mint-700">{formatINR(d.daily_limit)}/day</p>
        </div>
        <div className="text-right">
          <p className="text-xs text-slate-500">Weekly Limit</p>
          <p className="text-base font-semibold text-charcoal">{formatINR(d.weekly_limit)}/wk</p>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 text-xs">
        <div className="p-2 rounded-xl bg-slate-50">
          <p className="text-slate-500">Balance</p>
          <p className="font-semibold text-charcoal">{formatINR(d.current_balance)}</p>
        </div>
        <div className="p-2 rounded-xl bg-slate-50">
          <p className="text-slate-500">Upcoming Bills</p>
          <p className="font-semibold text-charcoal">{formatINR(d.upcoming_expenses_total)}</p>
        </div>
        <div className="p-2 rounded-xl bg-slate-50">
          <p className="text-slate-500">Reserve</p>
          <p className="font-semibold text-charcoal">{formatINR(d.emergency_reserve)}</p>
        </div>
      </div>

      {d.shortage_warning && (
        <div className="flex items-start gap-2 p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            Shortage alert: your daily limit is below your essential daily expenses (estimated gap{" "}
            {formatINR(d.shortage_amount)}).
          </span>
        </div>
      )}
    </div>
  );
}

function PurchaseSimulationCard({ card }) {
  const d = card.data || {};
  const badgeStyle =
    d.impact_level === "Safe"
      ? "bg-mint-50 text-mint-700 border-mint-200"
      : d.impact_level === "Caution"
      ? "bg-amber-50 text-amber-800 border-amber-200"
      : "bg-rose-50 text-rose-700 border-rose-200";

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-xs text-slate-500">Purchase Simulation</p>
          <p className="text-base font-bold text-charcoal">
            {d.item} — {formatINR(d.price)}
          </p>
        </div>
        <span className={`px-3 py-1 rounded-full text-xs font-semibold border ${badgeStyle}`}>
          {d.impact_level}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 text-xs">
        <div className="p-2.5 rounded-xl bg-slate-50">
          <p className="text-slate-500">Before Purchase</p>
          <p className="font-semibold text-charcoal text-sm mt-0.5">{formatINR(d.current_balance)}</p>
        </div>
        <div className="p-2.5 rounded-xl bg-slate-50">
          <p className="text-slate-500">After Purchase</p>
          <p
            className={`font-semibold text-sm mt-0.5 ${
              d.balance_after_purchase < 0 ? "text-rose-600" : "text-charcoal"
            }`}
          >
            {formatINR(d.balance_after_purchase)}
          </p>
        </div>
      </div>

      <p className="text-xs text-slate-600">{d.reason}</p>
      <div className="text-[11px] text-lavender-600 bg-lavender-50 px-2.5 py-1 rounded-lg inline-block font-medium">
        Simulation only — no transaction recorded
      </div>
    </div>
  );
}

function SavingsGoalCard({ card }) {
  const goals = card.data?.goals || [];
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-3">
      <div className="flex items-center gap-2">
        <PiggyBank className="w-4 h-4 text-mint-600" />
        <p className="text-sm font-semibold text-charcoal">{card.title}</p>
      </div>
      {goals.length === 0 ? (
        <p className="text-xs text-slate-400">No savings goals yet.</p>
      ) : (
        <div className="space-y-3">
          {goals.map((g) => (
            <div key={g.id} className="space-y-1.5">
              <div className="flex justify-between text-xs">
                <span className="font-medium text-charcoal">{g.name}</span>
                <span className="text-slate-600">
                  {formatINR(g.saved_amount)} / {formatINR(g.target_amount)} ({g.progress_pct}%)
                </span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-mint-500"
                  style={{ width: `${Math.min(100, g.progress_pct || 0)}%` }}
                />
              </div>
              {g.required_monthly_savings && (
                <p className="text-[11px] text-slate-500">
                  Need {formatINR(g.required_monthly_savings)}/mo ({g.months_left} mo left)
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function SavingsSuggestionsCard({ card }) {
  const d = card.data || {};
  const list = d.suggestions || [];
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-2.5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-mint-600" />
          <p className="text-sm font-semibold text-charcoal">{card.title}</p>
        </div>
        <span className="text-xs font-semibold text-mint-700 bg-mint-50 px-2.5 py-0.5 rounded-full">
          Potential: {formatINR(d.estimated_achievable_savings)}
        </span>
      </div>
      {list.length === 0 ? (
        <p className="text-xs text-slate-400">Record more expenses so I can spot discretionary savings.</p>
      ) : (
        <ul className="space-y-1.5 text-xs text-slate-700">
          {list.map((s) => (
            <li key={s.category} className="p-2 rounded-xl bg-slate-50 flex justify-between gap-2">
              <span>{s.tip}</span>
              <strong className="text-mint-700 shrink-0">+{formatINR(s.suggested_savings)}</strong>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function DeleteConfirmationCard({ card, onConfirmDelete }) {
  const tx = card.data || {};
  return (
    <div className="bg-white rounded-2xl border border-rose-200 shadow-card p-4 space-y-2.5">
      <div className="flex items-center gap-2 text-rose-700 text-sm font-semibold">
        <Trash2 className="w-4 h-4" />
        <span>Confirm Deletion</span>
      </div>
      <p className="text-xs text-slate-600">
        Delete <strong>{tx.description}</strong> ({formatINR(tx.amount)}, {tx.category}) on{" "}
        {formatShortDate(tx.date)}?
      </p>
      {onConfirmDelete && (
        <button
          type="button"
          onClick={() => onConfirmDelete(tx.id)}
          className="px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-medium hover:bg-rose-700"
        >
          Confirm Delete
        </button>
      )}
    </div>
  );
}

function TransactionsListCard({ card }) {
  const txs = card.data?.transactions || [];
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 space-y-2">
      <p className="text-sm font-semibold text-charcoal">{card.title}</p>
      {txs.length === 0 ? (
        <p className="text-xs text-slate-400">No matching transactions found.</p>
      ) : (
        <div className="divide-y divide-slate-100">
          {txs.slice(0, 6).map((t) => (
            <div key={t.id} className="py-2 flex items-center justify-between text-xs">
              <div>
                <p className="font-medium text-charcoal">{t.description}</p>
                <p className="text-slate-400">
                  {t.category} • {formatShortDate(t.date)}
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
  );
}

export default function ChatCards({
  cards = [],
  onUndoTransaction,
  onChangeCategory,
  onEditTransaction,
  onConfirmDelete,
}) {
  if (!cards || cards.length === 0) return null;

  return (
    <div className="space-y-2.5 mt-2">
      {cards.map((card, idx) => {
        const key = `${card.type}-${idx}`;
        switch (card.type) {
          case "transaction_confirmation":
          case "transaction_updated":
            return (
              <TransactionConfirmationCard
                key={key}
                card={card}
                onUndoTransaction={onUndoTransaction}
                onChangeCategory={onChangeCategory}
                onEditTransaction={onEditTransaction}
              />
            );
          case "delete_confirmation_required":
            return <DeleteConfirmationCard key={key} card={card} onConfirmDelete={onConfirmDelete} />;
          case "transaction_deleted":
            return (
              <div key={key} className="text-xs px-3 py-2 rounded-xl bg-slate-100 text-slate-600 inline-block">
                Deleted: {card.data?.description} ({formatINR(card.data?.amount)})
              </div>
            );
          case "balance":
            return <BalanceCard key={key} card={card} />;
          case "spending_summary":
            return <SpendingSummaryCard key={key} card={card} />;
          case "spending_analysis":
            return <SpendingAnalysisCard key={key} card={card} />;
          case "budget_status":
            return <BudgetStatusCard key={key} card={card} />;
          case "survival_mode":
            return <SurvivalModeCard key={key} card={card} />;
          case "purchase_simulation":
            return <PurchaseSimulationCard key={key} card={card} />;
          case "savings_goal":
            return <SavingsGoalCard key={key} card={card} />;
          case "savings_suggestions":
            return <SavingsSuggestionsCard key={key} card={card} />;
          case "transactions_list":
            return <TransactionsListCard key={key} card={card} />;
          default:
            return null;
        }
      })}
    </div>
  );
}
