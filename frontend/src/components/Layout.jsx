import React, { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Bot,
  LayoutDashboard,
  LogOut,
  PiggyBank,
  Receipt,
  ShieldAlert,
  Sparkles,
  Target,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";

const NAV_ITEMS = [
  { to: "/chat", label: "AI Assistant", icon: Bot },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/transactions", label: "Transactions", icon: Receipt },
  { to: "/budgets", label: "Budgets", icon: Target },
  { to: "/survival", label: "Survival Mode", icon: ShieldAlert },
  { to: "/savings", label: "Savings & Sim", icon: PiggyBank },
];

export default function Layout() {
  const { user, signOut } = useAuth();
  const queryClient = useQueryClient();
  const [showNotifs, setShowNotifs] = useState(false);

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.finance.notifications(),
    staleTime: 30_000,
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const handleMarkRead = async (id) => {
    await api.finance.markNotificationRead(id);
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  return (
    <div className="min-h-screen bg-[#F7F9FB] text-[#1E293B] flex flex-col md:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 bg-white border-r border-slate-200/80 shadow-sm z-20">
        <div className="px-6 py-5 flex items-center gap-3 border-b border-slate-100">
          <div className="w-9 h-9 rounded-xl bg-mint-500 text-white flex items-center justify-center shadow-sm">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <span className="font-bold text-lg tracking-tight text-charcoal">SpendSense</span>
            <span className="ml-1 text-xs font-semibold px-1.5 py-0.5 rounded-md bg-lavender-100 text-lavender-600">
              AI
            </span>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? "bg-mint-50 text-mint-700 shadow-xs ring-1 ring-mint-500/20"
                    : "text-slate-600 hover:bg-slate-50 hover:text-charcoal"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-100 space-y-3">
          <button
            type="button"
            onClick={() => setShowNotifs((v) => !v)}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-sm text-slate-600 hover:bg-slate-50 transition"
          >
            <span className="flex items-center gap-2">
              <Bell className="w-4 h-4" />
              Alerts
            </span>
            {unreadCount > 0 && (
              <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-lavender-100 text-lavender-600">
                {unreadCount}
              </span>
            )}
          </button>

          <div className="flex items-center justify-between px-2 pt-1">
            <div className="truncate">
              <p className="text-xs font-medium text-charcoal truncate">
                {user?.user_metadata?.full_name || user?.email || "Account"}
              </p>
              <p className="text-[11px] text-slate-400 truncate">{user?.email}</p>
            </div>
            <button
              type="button"
              onClick={signOut}
              title="Sign out"
              className="p-2 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile Header */}
      <header className="md:hidden sticky top-0 z-20 bg-white/95 backdrop-blur border-b border-slate-200/80 px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-mint-500 text-white flex items-center justify-center">
            <Sparkles className="w-4 h-4" />
          </div>
          <span className="font-bold text-base text-charcoal">SpendSense AI</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowNotifs((v) => !v)}
            className="relative p-2 rounded-lg text-slate-600 hover:bg-slate-100"
          >
            <Bell className="w-5 h-5" />
            {unreadCount > 0 && (
              <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-lavender-500" />
            )}
          </button>
          <button
            type="button"
            onClick={signOut}
            className="p-2 rounded-lg text-slate-500 hover:text-rose-600"
            title="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </header>

      {/* Notifications Popover */}
      {showNotifs && (
        <div className="fixed inset-0 z-40 bg-slate-900/20 flex justify-end" onClick={() => setShowNotifs(false)}>
          <div
            className="w-full max-w-sm bg-white h-full shadow-xl p-5 flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="font-semibold text-charcoal">Smart Alerts</h3>
              <button
                type="button"
                onClick={() => setShowNotifs(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto py-3 space-y-2.5">
              {notifications.length === 0 ? (
                <p className="text-sm text-slate-400 text-center py-10">No notifications yet.</p>
              ) : (
                notifications.map((n) => (
                  <div
                    key={n.id}
                    className={`p-3 rounded-xl border text-sm ${
                      n.is_read ? "bg-slate-50 border-slate-100" : "bg-lavender-50/70 border-lavender-100"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-medium text-charcoal">{n.title}</p>
                      {!n.is_read && (
                        <button
                          type="button"
                          onClick={() => handleMarkRead(n.id)}
                          className="text-xs text-mint-600 hover:underline shrink-0"
                        >
                          Mark read
                        </button>
                      )}
                    </div>
                    <p className="text-xs text-slate-600 mt-1">{n.message}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 md:pl-64 pb-20 md:pb-6">
        <div className="max-w-6xl mx-auto p-4 md:p-6">
          <Outlet />
        </div>
      </main>

      {/* Mobile Bottom Nav */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-20 bg-white border-t border-slate-200 flex justify-around py-1.5">
        {NAV_ITEMS.slice(0, 5).map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 px-2 py-1 rounded-lg text-[10px] font-medium ${
                isActive ? "text-mint-600" : "text-slate-500"
              }`
            }
          >
            <Icon className="w-4 h-4" />
            <span>{label.split(" ")[0]}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
