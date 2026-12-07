"""SQLite implementation of FinanceRepository + local user accounts for out-of-the-box persistence."""

from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.db.memory_store import DEFAULT_CATEGORIES


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_iso_date(value: Any) -> str:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)[:10]


class SqliteStore:
    """Thread-safe SQLite repository with strict user_id scoping and default category seeding."""

    def __init__(self, db_path: str = "spendsense.db") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA foreign_keys = ON;")
            if self.db_path != ":memory:":
                cur.execute("PRAGMA journal_mode = WAL;")

            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id TEXT PRIMARY KEY,
                    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                    icon TEXT NOT NULL DEFAULT 'tag',
                    color TEXT NOT NULL DEFAULT '#10B981',
                    is_essential INTEGER NOT NULL DEFAULT 0,
                    is_default INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                    amount REAL NOT NULL CHECK (amount > 0),
                    category_id TEXT,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    date TEXT NOT NULL,
                    payment_method TEXT,
                    idempotency_key TEXT,
                    source TEXT NOT NULL DEFAULT 'manual',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_tx_user_date
                    ON transactions (user_id, date DESC, created_at DESC);

                CREATE UNIQUE INDEX IF NOT EXISTS idx_tx_user_idempotency
                    ON transactions (user_id, idempotency_key)
                    WHERE idempotency_key IS NOT NULL;

                CREATE TABLE IF NOT EXISTS budgets (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    category TEXT NOT NULL,
                    month_key TEXT NOT NULL,
                    amount_limit REAL NOT NULL CHECK (amount_limit > 0),
                    alert_threshold_pct INTEGER NOT NULL DEFAULT 80,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_budgets_user_cat_month
                    ON budgets (user_id, lower(category), month_key);

                CREATE TABLE IF NOT EXISTS savings_goals (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    target_amount REAL NOT NULL CHECK (target_amount > 0),
                    saved_amount REAL NOT NULL DEFAULT 0,
                    target_date TEXT,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS survival_plans (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    initial_balance REAL NOT NULL,
                    current_balance REAL NOT NULL,
                    start_date TEXT NOT NULL,
                    next_income_date TEXT NOT NULL,
                    upcoming_expenses TEXT NOT NULL DEFAULT '[]',
                    essential_daily_expenses REAL NOT NULL DEFAULT 0,
                    emergency_reserve REAL NOT NULL DEFAULT 0,
                    remaining_days INTEGER NOT NULL,
                    daily_limit REAL NOT NULL,
                    weekly_limit REAL NOT NULL,
                    shortage_warning INTEGER NOT NULL DEFAULT 0,
                    shortage_amount REAL NOT NULL DEFAULT 0,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_history (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    cards TEXT NOT NULL DEFAULT '[]',
                    tool_calls TEXT NOT NULL DEFAULT '[]',
                    client_message_id TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_chat_idempotency
                    ON chat_history (user_id, role, client_message_id)
                    WHERE client_message_id IS NOT NULL;

                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                """
            )

            now = _now_iso()
            for cat in DEFAULT_CATEGORIES:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO categories
                        (id, user_id, name, type, icon, color, is_essential, is_default, created_at)
                    VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cat["id"],
                        cat["name"],
                        cat["type"],
                        cat["icon"],
                        cat["color"],
                        1 if cat.get("is_essential") else 0,
                        1 if cat.get("is_default") else 0,
                        now,
                    ),
                )
            self._conn.commit()

    # ------------------------------------------------------------------
    # Users (Local Auth)
    # ------------------------------------------------------------------
    def create_user(self, email: str, password_hash: str, full_name: str = "") -> Dict[str, Any]:
        clean_email = email.strip().lower()
        now = _now_iso()
        uid = str(uuid4())
        clean_name = full_name.strip() or clean_email.split("@")[0]
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO users (id, full_name, email, password_hash, currency, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'INR', ?, ?)
                """,
                (uid, clean_name, clean_email, password_hash, now, now),
            )
            self._conn.commit()
        return {
            "id": uid,
            "full_name": clean_name,
            "email": clean_email,
            "currency": "INR",
            "created_at": now,
        }

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        clean_email = email.strip().lower()
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE lower(email) = ? LIMIT 1",
                (clean_email,),
            ).fetchone()
        return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, full_name, email, currency, created_at FROM users WHERE id = ? LIMIT 1",
                (user_id,),
            ).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------
    def list_categories(self, user_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM categories
                WHERE user_id IS NULL OR user_id = ?
                ORDER BY is_default DESC, name ASC
                """,
                (user_id,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_essential"] = bool(d["is_essential"])
            d["is_default"] = bool(d["is_default"])
            out.append(d)
        return out

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------
    def get_transaction_by_idempotency_key(self, user_id: str, idempotency_key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM transactions WHERE user_id = ? AND idempotency_key = ? LIMIT 1",
                (user_id, idempotency_key),
            ).fetchone()
        return dict(row) if row else None

    def create_transaction(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        idem = data.get("idempotency_key")
        if idem:
            existing = self.get_transaction_by_idempotency_key(user_id, idem)
            if existing:
                return existing
        now = _now_iso()
        tx_id = str(uuid4())
        tx_date = _to_iso_date(data.get("date") or date.today())
        amount = round(float(data["amount"]), 2)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO transactions
                    (id, user_id, type, amount, category_id, category, description, date,
                     payment_method, idempotency_key, source, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx_id,
                    user_id,
                    data["type"],
                    amount,
                    data.get("category_id"),
                    data["category"],
                    data.get("description", ""),
                    tx_date,
                    data.get("payment_method"),
                    idem,
                    data.get("source", "manual"),
                    now,
                    now,
                ),
            )
            self._conn.commit()
        return self.get_transaction(user_id, tx_id)  # type: ignore[return-value]

    def get_transaction(self, user_id: str, transaction_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM transactions WHERE user_id = ? AND id = ? LIMIT 1",
                (user_id, transaction_id),
            ).fetchone()
        return dict(row) if row else None

    def list_transactions(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        tx_type: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        clauses = ["user_id = ?"]
        params: List[Any] = [user_id]
        if start_date:
            clauses.append("date >= ?")
            params.append(start_date.isoformat())
        if end_date:
            clauses.append("date <= ?")
            params.append(end_date.isoformat())
        if category:
            clauses.append("lower(category) = ?")
            params.append(category.strip().lower())
        if tx_type:
            clauses.append("type = ?")
            params.append(tx_type)
        if search:
            term = f"%{search.strip().lower()}%"
            clauses.append("(lower(description) LIKE ? OR lower(category) LIKE ?)")
            params.extend([term, term])

        params.append(int(limit))
        sql = f"""
            SELECT * FROM transactions
            WHERE {' AND '.join(clauses)}
            ORDER BY date DESC, created_at DESC, rowid DESC
            LIMIT ?
        """
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def update_transaction(self, user_id: str, transaction_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        clean = {k: v for k, v in updates.items() if v is not None}
        if not clean:
            return self.get_transaction(user_id, transaction_id)
        if "date" in clean:
            clean["date"] = _to_iso_date(clean["date"])
        if "amount" in clean:
            clean["amount"] = round(float(clean["amount"]), 2)
        clean["updated_at"] = _now_iso()

        allowed = {"type", "amount", "category_id", "category", "description", "date", "payment_method", "updated_at"}
        assignments = [f"{k} = ?" for k in clean if k in allowed]
        values = [clean[k] for k in clean if k in allowed]
        if not assignments:
            return self.get_transaction(user_id, transaction_id)
        values.extend([user_id, transaction_id])

        with self._lock:
            cur = self._conn.execute(
                f"UPDATE transactions SET {', '.join(assignments)} WHERE user_id = ? AND id = ?",
                values,
            )
            self._conn.commit()
            if cur.rowcount == 0:
                return None
        return self.get_transaction(user_id, transaction_id)

    def delete_transaction(self, user_id: str, transaction_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM transactions WHERE user_id = ? AND id = ?",
                (user_id, transaction_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------
    def upsert_budget(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        cat = data["category"].strip()
        month_key = data["month_key"]
        limit_amt = round(float(data["amount_limit"]), 2)
        threshold = int(data.get("alert_threshold_pct", 80))
        now = _now_iso()

        with self._lock:
            existing = self._conn.execute(
                """
                SELECT * FROM budgets
                WHERE user_id = ? AND lower(category) = ? AND month_key = ?
                LIMIT 1
                """,
                (user_id, cat.lower(), month_key),
            ).fetchone()

            if existing:
                bid = existing["id"]
                self._conn.execute(
                    """
                    UPDATE budgets
                    SET category = ?, amount_limit = ?, alert_threshold_pct = ?, updated_at = ?
                    WHERE user_id = ? AND id = ?
                    """,
                    (cat, limit_amt, threshold, now, user_id, bid),
                )
                self._conn.commit()
                row = self._conn.execute("SELECT * FROM budgets WHERE id = ?", (bid,)).fetchone()
                return dict(row)

            bid = str(uuid4())
            self._conn.execute(
                """
                INSERT INTO budgets
                    (id, user_id, category, month_key, amount_limit, alert_threshold_pct, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (bid, user_id, cat, month_key, limit_amt, threshold, now, now),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM budgets WHERE id = ?", (bid,)).fetchone()
            return dict(row)

    def list_budgets(self, user_id: str, month_key: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
        clauses = ["user_id = ?"]
        params: List[Any] = [user_id]
        if month_key:
            clauses.append("month_key = ?")
            params.append(month_key)
        if category:
            clauses.append("lower(category) = ?")
            params.append(category.strip().lower())
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM budgets WHERE {' AND '.join(clauses)} ORDER BY lower(category) ASC",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_budget(self, user_id: str, budget_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM budgets WHERE user_id = ? AND id = ?",
                (user_id, budget_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Survival Plans
    # ------------------------------------------------------------------
    @staticmethod
    def _decode_survival(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["upcoming_expenses"] = json.loads(d.get("upcoming_expenses") or "[]")
        d["shortage_warning"] = bool(d.get("shortage_warning"))
        d["is_active"] = bool(d.get("is_active"))
        return d

    def save_survival_plan(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        pid = str(uuid4())
        with self._lock:
            self._conn.execute(
                "UPDATE survival_plans SET is_active = 0, updated_at = ? WHERE user_id = ? AND is_active = 1",
                (now, user_id),
            )
            self._conn.execute(
                """
                INSERT INTO survival_plans (
                    id, user_id, initial_balance, current_balance, start_date, next_income_date,
                    upcoming_expenses, essential_daily_expenses, emergency_reserve,
                    remaining_days, daily_limit, weekly_limit, shortage_warning, shortage_amount,
                    is_active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    pid,
                    user_id,
                    round(float(data["initial_balance"]), 2),
                    round(float(data["current_balance"]), 2),
                    _to_iso_date(data.get("start_date") or date.today()),
                    _to_iso_date(data["next_income_date"]),
                    json.dumps(data.get("upcoming_expenses") or []),
                    round(float(data.get("essential_daily_expenses", 0)), 2),
                    round(float(data.get("emergency_reserve", 0)), 2),
                    int(data["remaining_days"]),
                    round(float(data["daily_limit"]), 2),
                    round(float(data["weekly_limit"]), 2),
                    1 if data.get("shortage_warning") else 0,
                    round(float(data.get("shortage_amount", 0)), 2),
                    now,
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM survival_plans WHERE id = ?", (pid,)).fetchone()
        return self._decode_survival(row)

    def get_active_survival_plan(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM survival_plans
                WHERE user_id = ? AND is_active = 1
                ORDER BY updated_at DESC, rowid DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        return self._decode_survival(row) if row else None

    def update_survival_plan(self, user_id: str, plan_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {
            "current_balance",
            "remaining_days",
            "daily_limit",
            "weekly_limit",
            "shortage_warning",
            "shortage_amount",
            "is_active",
        }
        assignments = []
        values: List[Any] = []
        for k, v in updates.items():
            if k not in allowed:
                continue
            assignments.append(f"{k} = ?")
            if k in ("shortage_warning", "is_active"):
                values.append(1 if v else 0)
            else:
                values.append(v)
        if not assignments:
            return self.get_active_survival_plan(user_id)
        assignments.append("updated_at = ?")
        values.append(_now_iso())
        values.extend([user_id, plan_id])

        with self._lock:
            cur = self._conn.execute(
                f"UPDATE survival_plans SET {', '.join(assignments)} WHERE user_id = ? AND id = ?",
                values,
            )
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            row = self._conn.execute("SELECT * FROM survival_plans WHERE id = ?", (plan_id,)).fetchone()
        return self._decode_survival(row) if row else None

    # ------------------------------------------------------------------
    # Savings Goals
    # ------------------------------------------------------------------
    def create_savings_goal(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        gid = str(uuid4())
        target = round(float(data["target_amount"]), 2)
        saved = round(float(data.get("saved_amount", 0)), 2)
        status = "completed" if saved >= target else "active"
        t_date = _to_iso_date(data["target_date"]) if data.get("target_date") else None
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO savings_goals
                    (id, user_id, name, target_amount, saved_amount, target_date, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (gid, user_id, data["name"], target, saved, t_date, status, now, now),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM savings_goals WHERE id = ?", (gid,)).fetchone()
        return dict(row)

    def list_savings_goals(self, user_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM savings_goals WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_savings_goal(self, user_id: str, goal_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM savings_goals WHERE user_id = ? AND id = ? LIMIT 1",
                (user_id, goal_id),
            ).fetchone()
        return dict(row) if row else None

    def contribute_savings_goal(self, user_id: str, goal_id: str, amount: float) -> Optional[Dict[str, Any]]:
        with self._lock:
            goal = self.get_savings_goal(user_id, goal_id)
            if not goal:
                return None
            new_saved = round(float(goal["saved_amount"]) + float(amount), 2)
            new_status = "completed" if new_saved >= float(goal["target_amount"]) else goal.get("status", "active")
            self._conn.execute(
                "UPDATE savings_goals SET saved_amount = ?, status = ?, updated_at = ? WHERE user_id = ? AND id = ?",
                (new_saved, new_status, _now_iso(), user_id, goal_id),
            )
            self._conn.commit()
            return self.get_savings_goal(user_id, goal_id)

    def delete_savings_goal(self, user_id: str, goal_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM savings_goals WHERE user_id = ? AND id = ?",
                (user_id, goal_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Chat History
    # ------------------------------------------------------------------
    @staticmethod
    def _decode_chat(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["cards"] = json.loads(d.get("cards") or "[]")
        d["tool_calls"] = json.loads(d.get("tool_calls") or "[]")
        return d

    def get_chat_by_client_message_id(self, user_id: str, role: str, client_message_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM chat_history
                WHERE user_id = ? AND role = ? AND client_message_id = ?
                LIMIT 1
                """,
                (user_id, role, client_message_id),
            ).fetchone()
        return self._decode_chat(row) if row else None

    def add_chat_message(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        mid = str(uuid4())
        now = _now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO chat_history
                    (id, user_id, role, content, cards, tool_calls, client_message_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid,
                    user_id,
                    data["role"],
                    data["content"],
                    json.dumps(data.get("cards") or []),
                    json.dumps(data.get("tool_calls") or []),
                    data.get("client_message_id"),
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM chat_history WHERE id = ?", (mid,)).fetchone()
        return self._decode_chat(row)

    def list_chat_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM chat_history
                WHERE user_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (user_id, int(limit)),
            ).fetchall()
        decoded = [self._decode_chat(r) for r in rows]
        decoded.reverse()
        return decoded

    def clear_chat_history(self, user_id: str) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM chat_history WHERE user_id = ?", (user_id,))
            self._conn.commit()
            return cur.rowcount

    def sync_chat_transaction(
        self,
        user_id: str,
        transaction_id: str,
        updated_tx: Optional[Dict[str, Any]] = None,
        deleted: bool = False,
        formatted_amount: Optional[str] = None,
    ) -> None:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, cards FROM chat_history WHERE user_id = ? AND role = 'assistant' ORDER BY rowid DESC LIMIT 60",
                (user_id,),
            ).fetchall()
            for r in rows:
                cards = json.loads(r["cards"] or "[]")
                changed = False
                for idx, card in enumerate(cards):
                    cdata = card.get("data") or {}
                    if cdata.get("id") != transaction_id:
                        continue
                    if card.get("type") not in (
                        "transaction_confirmation",
                        "transaction_updated",
                        "delete_confirmation_required",
                    ):
                        continue
                    changed = True
                    if deleted:
                        cards[idx] = {
                            "type": "transaction_deleted",
                            "title": "Transaction Deleted",
                            "data": {
                                "id": transaction_id,
                                "description": cdata.get("description", ""),
                                "amount": cdata.get("amount", 0),
                            },
                        }
                    elif updated_tx:
                        merged = {**cdata, **updated_tx}
                        if formatted_amount:
                            merged["formatted_amount"] = formatted_amount
                        card["data"] = merged
                if changed:
                    self._conn.execute(
                        "UPDATE chat_history SET cards = ? WHERE id = ? AND user_id = ?",
                        (json.dumps(cards), r["id"], user_id),
                    )
            self._conn.commit()

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    @staticmethod
    def _decode_notification(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["is_read"] = bool(d.get("is_read"))
        d["metadata"] = json.loads(d.get("metadata") or "{}")
        return d

    def add_notification(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        nid = str(uuid4())
        now = _now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO notifications (id, user_id, type, title, message, is_read, metadata, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    nid,
                    user_id,
                    data["type"],
                    data["title"],
                    data["message"],
                    json.dumps(data.get("metadata") or {}),
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM notifications WHERE id = ?", (nid,)).fetchone()
        return self._decode_notification(row)

    def list_notifications(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM notifications
                WHERE user_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (user_id, int(limit)),
            ).fetchall()
        return [self._decode_notification(r) for r in rows]

    def mark_notification_read(self, user_id: str, notification_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND id = ?",
                (user_id, notification_id),
            )
            self._conn.commit()
            return cur.rowcount > 0
