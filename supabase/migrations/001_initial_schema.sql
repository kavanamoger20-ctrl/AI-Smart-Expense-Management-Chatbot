-- SpendSense AI - Initial PostgreSQL Schema, Indexes, RLS Policies, Triggers & Seed Data
-- Run this migration in Supabase SQL Editor or via Supabase CLI.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- 1. TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.profiles (
    id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name text NOT NULL DEFAULT '',
    email text,
    currency text NOT NULL DEFAULT 'INR',
    monthly_income_estimate numeric(14, 2) NOT NULL DEFAULT 0 CHECK (monthly_income_estimate >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.categories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid REFERENCES auth.users(id) ON DELETE CASCADE,
    name text NOT NULL,
    type text NOT NULL CHECK (type IN ('income', 'expense')),
    icon text NOT NULL DEFAULT 'tag',
    color text NOT NULL DEFAULT '#10B981',
    is_essential boolean NOT NULL DEFAULT false,
    is_default boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_categories_unique_scope
    ON public.categories (
        COALESCE(user_id, '00000000-0000-0000-0000-000000000000'::uuid),
        lower(name),
        type
    );

CREATE TABLE IF NOT EXISTS public.transactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    type text NOT NULL CHECK (type IN ('income', 'expense')),
    amount numeric(14, 2) NOT NULL CHECK (amount > 0 AND amount <= 100000000),
    category_id uuid REFERENCES public.categories(id) ON DELETE SET NULL,
    category text NOT NULL,
    description text NOT NULL DEFAULT '',
    date date NOT NULL DEFAULT CURRENT_DATE,
    payment_method text CHECK (
        payment_method IN ('upi', 'cash', 'card', 'bank_transfer', 'other')
        OR payment_method IS NULL
    ),
    idempotency_key text,
    source text NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'chatbot', 'recurring')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_transactions_user_date
    ON public.transactions (user_id, date DESC, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_transactions_user_category
    ON public.transactions (user_id, lower(category));

CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_user_idempotency
    ON public.transactions (user_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.budgets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    category text NOT NULL,
    month_key text NOT NULL CHECK (month_key ~ '^\d{4}-\d{2}$'),
    amount_limit numeric(14, 2) NOT NULL CHECK (amount_limit > 0 AND amount_limit <= 100000000),
    alert_threshold_pct integer NOT NULL DEFAULT 80 CHECK (alert_threshold_pct BETWEEN 1 AND 100),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_budgets_user_cat_month
    ON public.budgets (user_id, lower(category), month_key);

CREATE INDEX IF NOT EXISTS idx_budgets_user_month
    ON public.budgets (user_id, month_key);

CREATE TABLE IF NOT EXISTS public.savings_goals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    name text NOT NULL,
    target_amount numeric(14, 2) NOT NULL CHECK (target_amount > 0 AND target_amount <= 100000000),
    saved_amount numeric(14, 2) NOT NULL DEFAULT 0 CHECK (saved_amount >= 0),
    target_date date,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'paused')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_savings_goals_user_date
    ON public.savings_goals (user_id, target_date);

CREATE TABLE IF NOT EXISTS public.survival_plans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    initial_balance numeric(14, 2) NOT NULL CHECK (initial_balance >= 0),
    current_balance numeric(14, 2) NOT NULL,
    start_date date NOT NULL DEFAULT CURRENT_DATE,
    next_income_date date NOT NULL,
    upcoming_expenses jsonb NOT NULL DEFAULT '[]'::jsonb,
    essential_daily_expenses numeric(14, 2) NOT NULL DEFAULT 0 CHECK (essential_daily_expenses >= 0),
    emergency_reserve numeric(14, 2) NOT NULL DEFAULT 0 CHECK (emergency_reserve >= 0),
    remaining_days integer NOT NULL CHECK (remaining_days >= 1),
    daily_limit numeric(14, 2) NOT NULL,
    weekly_limit numeric(14, 2) NOT NULL,
    shortage_warning boolean NOT NULL DEFAULT false,
    shortage_amount numeric(14, 2) NOT NULL DEFAULT 0,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_survival_plans_user_active
    ON public.survival_plans (user_id, is_active, updated_at DESC);

CREATE TABLE IF NOT EXISTS public.chat_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL,
    cards jsonb NOT NULL DEFAULT '[]'::jsonb,
    tool_calls jsonb NOT NULL DEFAULT '[]'::jsonb,
    client_message_id text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chat_history_user_date
    ON public.chat_history (user_id, created_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_chat_history_idempotency
    ON public.chat_history (user_id, role, client_message_id)
    WHERE client_message_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    type text NOT NULL CHECK (
        type IN ('budget_alert', 'survival_warning', 'outlier_spend', 'savings_milestone', 'info')
    ),
    title text NOT NULL,
    message text NOT NULL,
    is_read boolean NOT NULL DEFAULT false,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_date
    ON public.notifications (user_id, is_read, created_at DESC);

-- ============================================================================
-- 2. TRIGGERS (updated_at & auto-profile creation)
-- ============================================================================

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON public.profiles;
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_transactions_updated_at ON public.transactions;
CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON public.transactions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_budgets_updated_at ON public.budgets;
CREATE TRIGGER trg_budgets_updated_at
    BEFORE UPDATE ON public.budgets
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_savings_goals_updated_at ON public.savings_goals;
CREATE TRIGGER trg_savings_goals_updated_at
    BEFORE UPDATE ON public.savings_goals
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_survival_plans_updated_at ON public.survival_plans;
CREATE TRIGGER trg_survival_plans_updated_at
    BEFORE UPDATE ON public.survival_plans
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, email, full_name)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'full_name', split_part(COALESCE(NEW.email, ''), '@', 1))
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ============================================================================
-- 3. ROW LEVEL SECURITY (RLS)
-- ============================================================================

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.savings_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.survival_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;

-- Profiles
DROP POLICY IF EXISTS "profiles_select_own" ON public.profiles;
CREATE POLICY "profiles_select_own" ON public.profiles
    FOR SELECT USING (auth.uid() = id);

DROP POLICY IF EXISTS "profiles_insert_own" ON public.profiles;
CREATE POLICY "profiles_insert_own" ON public.profiles
    FOR INSERT WITH CHECK (auth.uid() = id);

DROP POLICY IF EXISTS "profiles_update_own" ON public.profiles;
CREATE POLICY "profiles_update_own" ON public.profiles
    FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

DROP POLICY IF EXISTS "profiles_delete_own" ON public.profiles;
CREATE POLICY "profiles_delete_own" ON public.profiles
    FOR DELETE USING (auth.uid() = id);

-- Categories (defaults readable by all authenticated users; custom rows strictly owned)
DROP POLICY IF EXISTS "categories_select_default_or_own" ON public.categories;
CREATE POLICY "categories_select_default_or_own" ON public.categories
    FOR SELECT USING (user_id IS NULL OR auth.uid() = user_id);

DROP POLICY IF EXISTS "categories_insert_own" ON public.categories;
CREATE POLICY "categories_insert_own" ON public.categories
    FOR INSERT WITH CHECK (auth.uid() = user_id AND is_default = false);

DROP POLICY IF EXISTS "categories_update_own" ON public.categories;
CREATE POLICY "categories_update_own" ON public.categories
    FOR UPDATE USING (auth.uid() = user_id AND is_default = false)
    WITH CHECK (auth.uid() = user_id AND is_default = false);

DROP POLICY IF EXISTS "categories_delete_own" ON public.categories;
CREATE POLICY "categories_delete_own" ON public.categories
    FOR DELETE USING (auth.uid() = user_id AND is_default = false);

-- Transactions
DROP POLICY IF EXISTS "transactions_select_own" ON public.transactions;
CREATE POLICY "transactions_select_own" ON public.transactions
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "transactions_insert_own" ON public.transactions;
CREATE POLICY "transactions_insert_own" ON public.transactions
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "transactions_update_own" ON public.transactions;
CREATE POLICY "transactions_update_own" ON public.transactions
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "transactions_delete_own" ON public.transactions;
CREATE POLICY "transactions_delete_own" ON public.transactions
    FOR DELETE USING (auth.uid() = user_id);

-- Budgets
DROP POLICY IF EXISTS "budgets_select_own" ON public.budgets;
CREATE POLICY "budgets_select_own" ON public.budgets
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "budgets_insert_own" ON public.budgets;
CREATE POLICY "budgets_insert_own" ON public.budgets
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "budgets_update_own" ON public.budgets;
CREATE POLICY "budgets_update_own" ON public.budgets
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "budgets_delete_own" ON public.budgets;
CREATE POLICY "budgets_delete_own" ON public.budgets
    FOR DELETE USING (auth.uid() = user_id);

-- Savings Goals
DROP POLICY IF EXISTS "savings_goals_select_own" ON public.savings_goals;
CREATE POLICY "savings_goals_select_own" ON public.savings_goals
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "savings_goals_insert_own" ON public.savings_goals;
CREATE POLICY "savings_goals_insert_own" ON public.savings_goals
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "savings_goals_update_own" ON public.savings_goals;
CREATE POLICY "savings_goals_update_own" ON public.savings_goals
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "savings_goals_delete_own" ON public.savings_goals;
CREATE POLICY "savings_goals_delete_own" ON public.savings_goals
    FOR DELETE USING (auth.uid() = user_id);

-- Survival Plans
DROP POLICY IF EXISTS "survival_plans_select_own" ON public.survival_plans;
CREATE POLICY "survival_plans_select_own" ON public.survival_plans
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "survival_plans_insert_own" ON public.survival_plans;
CREATE POLICY "survival_plans_insert_own" ON public.survival_plans
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "survival_plans_update_own" ON public.survival_plans;
CREATE POLICY "survival_plans_update_own" ON public.survival_plans
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "survival_plans_delete_own" ON public.survival_plans;
CREATE POLICY "survival_plans_delete_own" ON public.survival_plans
    FOR DELETE USING (auth.uid() = user_id);

-- Chat History
DROP POLICY IF EXISTS "chat_history_select_own" ON public.chat_history;
CREATE POLICY "chat_history_select_own" ON public.chat_history
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "chat_history_insert_own" ON public.chat_history;
CREATE POLICY "chat_history_insert_own" ON public.chat_history
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "chat_history_update_own" ON public.chat_history;
CREATE POLICY "chat_history_update_own" ON public.chat_history
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "chat_history_delete_own" ON public.chat_history;
CREATE POLICY "chat_history_delete_own" ON public.chat_history
    FOR DELETE USING (auth.uid() = user_id);

-- Notifications
DROP POLICY IF EXISTS "notifications_select_own" ON public.notifications;
CREATE POLICY "notifications_select_own" ON public.notifications
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "notifications_insert_own" ON public.notifications;
CREATE POLICY "notifications_insert_own" ON public.notifications
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "notifications_update_own" ON public.notifications;
CREATE POLICY "notifications_update_own" ON public.notifications
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "notifications_delete_own" ON public.notifications;
CREATE POLICY "notifications_delete_own" ON public.notifications
    FOR DELETE USING (auth.uid() = user_id);

-- ============================================================================
-- 4. ATOMIC TRANSACTION HELPERS (PostgreSQL RPC)
-- ============================================================================

CREATE OR REPLACE FUNCTION public.contribute_to_savings_goal_atomic(
    p_user_id uuid,
    p_goal_id uuid,
    p_amount numeric
)
RETURNS public.savings_goals
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_goal public.savings_goals;
BEGIN
    IF p_amount <= 0 THEN
        RAISE EXCEPTION 'Contribution amount must be positive';
    END IF;

    UPDATE public.savings_goals
    SET
        saved_amount = saved_amount + p_amount,
        status = CASE
            WHEN saved_amount + p_amount >= target_amount THEN 'completed'
            ELSE status
        END,
        updated_at = now()
    WHERE id = p_goal_id AND user_id = p_user_id
    RETURNING * INTO v_goal;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Savings goal not found for user';
    END IF;

    RETURN v_goal;
END;
$$;

-- ============================================================================
-- 5. DEFAULT CATEGORIES SEED
-- ============================================================================

INSERT INTO public.categories (user_id, name, type, icon, color, is_essential, is_default)
VALUES
    (NULL, 'Food', 'expense', 'utensils', '#10B981', true, true),
    (NULL, 'Groceries', 'expense', 'shopping-basket', '#059669', true, true),
    (NULL, 'Travel', 'expense', 'car', '#3B82F6', true, true),
    (NULL, 'Bills', 'expense', 'receipt', '#F59E0B', true, true),
    (NULL, 'Rent', 'expense', 'home', '#6366F1', true, true),
    (NULL, 'Health', 'expense', 'heart-pulse', '#EF4444', true, true),
    (NULL, 'Education', 'expense', 'graduation-cap', '#8B5CF6', true, true),
    (NULL, 'Shopping', 'expense', 'shopping-bag', '#EC4899', false, true),
    (NULL, 'Entertainment', 'expense', 'film', '#A855F7', false, true),
    (NULL, 'Subscriptions', 'expense', 'repeat', '#64748B', false, true),
    (NULL, 'Other', 'expense', 'tag', '#94A3B8', false, true),
    (NULL, 'Salary', 'income', 'briefcase', '#10B981', true, true),
    (NULL, 'Freelance', 'income', 'laptop', '#0EA5E9', false, true),
    (NULL, 'Investment', 'income', 'trending-up', '#8B5CF6', false, true),
    (NULL, 'Gift', 'income', 'gift', '#EC4899', false, true),
    (NULL, 'Refund', 'income', 'rotate-ccw', '#14B8A6', false, true),
    (NULL, 'Other', 'income', 'plus-circle', '#64748B', false, true)
ON CONFLICT DO NOTHING;
