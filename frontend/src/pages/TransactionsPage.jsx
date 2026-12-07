import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Edit3, Plus, Search, Trash2, X } from "lucide-react";
import { api } from "../lib/api";
import { formatINR, formatShortDate } from "../lib/format";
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

const DEFAULT_INCOME_CATEGORIES = ["Salary", "Freelance", "Investment", "Gift", "Refund", "Other"];

export default function TransactionsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [filterType, setFilterType] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  const [type, setType] = useState("expense");
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState("Food");
  const [description, setDescription] = useState("");
  const [txDate, setTxDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [paymentMethod, setPaymentMethod] = useState("upi");

  const [editingId, setEditingId] = useState(null);
  const [editDraft, setEditDraft] = useState({ amount: "", description: "", category: "", date: "", payment_method: "upi" });

  const { data: rawCategories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: () => api.finance.categories(),
    staleTime: 60_000,
  });

  const { expenseCategories, incomeCategories, allCategoryNames } = useMemo(() => {
    const exp = rawCategories.filter((c) => c.type === "expense").map((c) => c.name);
    const inc = rawCategories.filter((c) => c.type === "income").map((c) => c.name);
    const expList = exp.length > 0 ? exp : DEFAULT_EXPENSE_CATEGORIES;
    const incList = inc.length > 0 ? inc : DEFAULT_INCOME_CATEGORIES;
    return {
      expenseCategories: expList,
      incomeCategories: incList,
      allCategoryNames: Array.from(new Set([...expList, ...incList])),
    };
  }, [rawCategories]);

  const formCategories = type === "income" ? incomeCategories : expenseCategories;

  const { data: transactions = [], isLoading } = useQuery({
    queryKey: ["transactions", { search, filterType, filterCategory }],
    queryFn: () =>
      api.finance.transactions({
        search: search || undefined,
        type: filterType || undefined,
        category: filterCategory || undefined,
        limit: 100,
      }),
  });

  const createMutation = useMutation({
    mutationFn: (payload) => api.finance.createTransaction(payload),
    onSuccess: () => {
      setErrorMsg("");
      setAmount("");
      setDescription("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not add transaction."),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => api.finance.deleteTransaction(id),
    onSuccess: () => {
      setErrorMsg("");
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not delete transaction."),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }) => api.finance.updateTransaction(id, payload),
    onSuccess: () => {
      setErrorMsg("");
      setEditingId(null);
      invalidateAllFinanceQueries(queryClient);
    },
    onError: (err) => setErrorMsg(err.message || "Could not update transaction."),
  });

  const handleTypeChange = (nextType) => {
    setType(nextType);
    const validList = nextType === "income" ? incomeCategories : expenseCategories;
    if (!validList.includes(category)) {
      setCategory(validList[0] || "Other");
    }
  };

  const handleAdd = (e) => {
    e.preventDefault();
    const num = Number(amount);
    if (!num || num <= 0) return;
    createMutation.mutate({
      type,
      amount: num,
      category,
      description: description.trim() || category,
      date: txDate,
      payment_method: paymentMethod,
      source: "manual",
    });
  };

  const startEditing = (tx) => {
    setEditingId(tx.id);
    setEditDraft({
      amount: String(tx.amount),
      description: tx.description || "",
      category: tx.category || "Other",
      date: String(tx.date || "").slice(0, 10),
      payment_method: tx.payment_method || "upi",
    });
  };

  const saveEdit = (tx) => {
    const num = Number(editDraft.amount);
    if (!num || num <= 0) {
      setErrorMsg("Amount must be greater than zero.");
      return;
    }
    updateMutation.mutate({
      id: tx.id,
      payload: {
        amount: num,
        description: editDraft.description.trim() || editDraft.category,
        category: editDraft.category,
        date: editDraft.date || undefined,
        payment_method: editDraft.payment_method || undefined,
      },
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-charcoal">Transactions</h1>
        <p className="text-sm text-slate-500">Search, add, edit, recategorize, or remove income and expenses</p>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center justify-between">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg("")} className="text-rose-500 hover:text-rose-700">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Add Transaction Form */}
      <form
        onSubmit={handleAdd}
        className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end"
      >
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Type</label>
          <select
            value={type}
            onChange={(e) => handleTypeChange(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            <option value="expense">Expense</option>
            <option value="income">Income</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Amount (₹)</label>
          <input
            type="number"
            required
            min="1"
            step="any"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="250"
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Category</label>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            {formCategories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Description</label>
          <input
            type="text"
            required
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={type === "income" ? "Monthly salary" : "Lunch / Groceries"}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Date &amp; Method</label>
          <div className="flex gap-1.5">
            <input
              type="date"
              value={txDate}
              onChange={(e) => setTxDate(e.target.value)}
              className="w-full px-2 py-2 rounded-xl border border-slate-200 text-xs"
            />
            <select
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value)}
              className="px-2 py-2 rounded-xl border border-slate-200 text-xs bg-white"
            >
              <option value="upi">UPI</option>
              <option value="cash">Cash</option>
              <option value="card">Card</option>
              <option value="bank_transfer">Bank</option>
              <option value="other">Other</option>
            </select>
          </div>
        </div>
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-mint-500 text-white text-sm font-semibold hover:bg-mint-600 disabled:opacity-50 shadow-sm"
        >
          <Plus className="w-4 h-4" />
          {createMutation.isPending ? "Adding..." : "Add"}
        </button>
      </form>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search description or category..."
            className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 bg-white text-sm"
          />
        </div>
        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          className="px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white text-sm"
        >
          <option value="">All Types</option>
          <option value="expense">Expenses</option>
          <option value="income">Income</option>
        </select>
        <select
          value={filterCategory}
          onChange={(e) => setFilterCategory(e.target.value)}
          className="px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white text-sm"
        >
          <option value="">All Categories</option>
          {allCategoryNames.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card overflow-hidden">
        {isLoading ? (
          <p className="p-8 text-center text-sm text-slate-400">Loading transactions...</p>
        ) : transactions.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-400">No transactions match your filter.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {transactions.map((t) => {
              const rowCats = t.type === "income" ? incomeCategories : expenseCategories;
              const isEditing = editingId === t.id;
              return (
                <div
                  key={t.id}
                  className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-50/70"
                >
                  {isEditing ? (
                    <div className="flex-1 grid grid-cols-1 sm:grid-cols-5 gap-2 items-center">
                      <input
                        type="text"
                        value={editDraft.description}
                        onChange={(e) => setEditDraft((d) => ({ ...d, description: e.target.value }))}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs"
                        placeholder="Description"
                      />
                      <input
                        type="number"
                        min="1"
                        step="any"
                        value={editDraft.amount}
                        onChange={(e) => setEditDraft((d) => ({ ...d, amount: e.target.value }))}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs"
                        placeholder="Amount"
                      />
                      <select
                        value={editDraft.category}
                        onChange={(e) => setEditDraft((d) => ({ ...d, category: e.target.value }))}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs bg-white"
                      >
                        {rowCats.map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                      <input
                        type="date"
                        value={editDraft.date}
                        onChange={(e) => setEditDraft((d) => ({ ...d, date: e.target.value }))}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs"
                      />
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => saveEdit(t)}
                          disabled={updateMutation.isPending}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-mint-500 text-white text-xs font-medium hover:bg-mint-600"
                        >
                          <Check className="w-3.5 h-3.5" /> Save
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100"
                        >
                          <X className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div>
                        <p className="font-medium text-charcoal text-sm">{t.description}</p>
                        <p className="text-xs text-slate-400">
                          {formatShortDate(t.date)}
                          {t.payment_method ? ` • ${t.payment_method.toUpperCase()}` : ""}
                          {t.source === "chatbot" ? " • via AI Chat" : ""}
                        </p>
                      </div>

                      <div className="flex items-center gap-2.5">
                        <select
                          value={t.category}
                          onChange={(e) =>
                            updateMutation.mutate({ id: t.id, payload: { category: e.target.value } })
                          }
                          className="px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 text-xs font-medium text-charcoal"
                        >
                          {rowCats.map((c) => (
                            <option key={c} value={c}>{c}</option>
                          ))}
                        </select>
                        <span
                          className={`font-semibold text-sm min-w-[90px] text-right ${
                            t.type === "income" ? "text-mint-600" : "text-charcoal"
                          }`}
                        >
                          {t.type === "income" ? "+" : "-"}
                          {formatINR(t.amount)}
                        </span>
                        <button
                          type="button"
                          onClick={() => startEditing(t)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-charcoal hover:bg-slate-100"
                          title="Edit"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteMutation.mutate(t.id)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
