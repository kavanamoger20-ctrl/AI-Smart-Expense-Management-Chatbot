import React, { useState } from "react";
import { X } from "lucide-react";

export default function QuickActionModal({ actionType, onClose, onSubmitPrompt }) {
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("Food");
  const [paymentMethod, setPaymentMethod] = useState("upi");

  // Survival mode fields
  const [balance, setBalance] = useState("");
  const [nextIncomeDate, setNextIncomeDate] = useState("");
  const [upcomingBills, setUpcomingBills] = useState("");
  const [essentialDaily, setEssentialDaily] = useState("");
  const [reserve, setReserve] = useState("");

  // Simulation fields
  const [item, setItem] = useState("");
  const [price, setPrice] = useState("");

  // Savings fields
  const [targetSavings, setTargetSavings] = useState("2000");

  if (!actionType) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (actionType === "add_expense") {
      if (!amount || !description) return;
      onSubmitPrompt(
        `I spent ₹${amount} on ${description} (${category}) via ${paymentMethod} today.`
      );
    } else if (actionType === "survival") {
      if (!balance || !nextIncomeDate) return;
      const parts = [
        `Set up Money Survival Mode with ₹${balance} balance until ${nextIncomeDate}.`,
      ];
      if (upcomingBills) parts.push(`Upcoming expenses total: ₹${upcomingBills}.`);
      if (essentialDaily) parts.push(`Essential daily expenses: ₹${essentialDaily}.`);
      if (reserve) parts.push(`Emergency reserve: ₹${reserve}.`);
      onSubmitPrompt(parts.join(" "));
    } else if (actionType === "simulate") {
      if (!item || !price) return;
      onSubmitPrompt(`I want to buy ${item} worth ₹${price} in ${category}. Can I afford it?`);
    } else if (actionType === "savings") {
      onSubmitPrompt(
        targetSavings
          ? `How can I save ₹${targetSavings} next month based on my spending?`
          : `Give me savings suggestions based on my recent spending.`
      );
    }
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/30 backdrop-blur-[1px] flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl border border-slate-200 w-full max-w-md p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-charcoal">
            {actionType === "add_expense" && "Quick Add Expense"}
            {actionType === "survival" && "Money Survival Mode"}
            {actionType === "simulate" && "Purchase Simulation"}
            {actionType === "savings" && "Savings Suggestions"}
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3 text-sm">
          {actionType === "add_expense" && (
            <>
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
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 focus:ring-2 focus:ring-mint-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Description</label>
                <input
                  type="text"
                  required
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Dinner with friends"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 focus:ring-2 focus:ring-mint-500 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Category</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    {["Food", "Groceries", "Travel", "Shopping", "Bills", "Health", "Entertainment", "Other"].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Payment</label>
                  <select
                    value={paymentMethod}
                    onChange={(e) => setPaymentMethod(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    <option value="upi">UPI</option>
                    <option value="cash">Cash</option>
                    <option value="card">Card</option>
                  </select>
                </div>
              </div>
            </>
          )}

          {actionType === "survival" && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Available Balance (₹)</label>
                <input
                  type="number"
                  required
                  min="0"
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
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block text-[11px] font-medium text-slate-600 mb-1">Upcoming Bills</label>
                  <input
                    type="number"
                    min="0"
                    value={upcomingBills}
                    onChange={(e) => setUpcomingBills(e.target.value)}
                    placeholder="0"
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-600 mb-1">Daily Essentials</label>
                  <input
                    type="number"
                    min="0"
                    value={essentialDaily}
                    onChange={(e) => setEssentialDaily(e.target.value)}
                    placeholder="150"
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-600 mb-1">Reserve</label>
                  <input
                    type="number"
                    min="0"
                    value={reserve}
                    onChange={(e) => setReserve(e.target.value)}
                    placeholder="500"
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200"
                  />
                </div>
              </div>
            </>
          )}

          {actionType === "simulate" && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Item Name</label>
                <input
                  type="text"
                  required
                  value={item}
                  onChange={(e) => setItem(e.target.value)}
                  placeholder="Headphones"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200"
                />
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Price (₹)</label>
                  <input
                    type="number"
                    required
                    min="1"
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                    placeholder="2500"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Category</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    {["Shopping", "Entertainment", "Travel", "Education", "Other"].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
              </div>
            </>
          )}

          {actionType === "savings" && (
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Target Monthly Savings (₹)
              </label>
              <input
                type="number"
                min="100"
                value={targetSavings}
                onChange={(e) => setTargetSavings(e.target.value)}
                placeholder="2000"
                className="w-full px-3 py-2 rounded-xl border border-slate-200"
              />
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-xl text-xs font-semibold bg-mint-500 text-white hover:bg-mint-600 shadow-sm"
            >
              Ask AI Assistant
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
