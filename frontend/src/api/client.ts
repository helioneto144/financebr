import type {
  Account,
  Category,
  CategoryBreakdown,
  InsightsResponse,
  MerchantTotal,
  MonthlySummary,
  PaginatedTransactions,
  Settings,
  SyncLog,
  SyncStatus,
  Transaction,
  TransactionSummary,
} from "../types";

const BASE = "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

// Accounts
export const getAccounts = () => request<Account[]>("/accounts");
export const getAccount = (id: string) => request<Account>(`/accounts/${id}`);

// Transactions
export interface TransactionFilters {
  account_id?: string;
  category_id?: string;
  search?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
}

export const getTransactions = (filters: TransactionFilters = {}) => {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => {
    if (v !== undefined && v !== "") params.set(k, String(v));
  });
  const qs = params.toString();
  return request<PaginatedTransactions>(`/transactions${qs ? `?${qs}` : ""}`);
};

export const getTransactionSummary = (params: {
  date_from?: string;
  date_to?: string;
  account_id?: string;
  exclude_internal?: boolean;
}) => {
  const qs = new URLSearchParams(
    Object.fromEntries(
      Object.entries(params)
        .filter(([, v]) => v !== undefined)
        .map(([k, v]) => [k, String(v)]),
    ),
  ).toString();
  return request<TransactionSummary>(
    `/transactions/summary${qs ? `?${qs}` : ""}`,
  );
};

export const getMonthlySummary = (params: {
  date_from: string;
  date_to: string;
  account_id?: string;
  exclude_internal?: boolean;
}) => {
  const qs = new URLSearchParams(
    Object.fromEntries(
      Object.entries(params)
        .filter(([, v]) => v !== undefined)
        .map(([k, v]) => [k, String(v)]),
    ),
  ).toString();
  return request<MonthlySummary[]>(`/transactions/monthly-summary?${qs}`);
};

export const updateTransaction = (id: string, category_id: string) =>
  request<Transaction>(`/transactions/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ category_id }),
  });

// Categories
export const getCategories = () => request<Category[]>("/categories");

export const getCategoryBreakdown = (params: {
  date_from?: string;
  date_to?: string;
  account_id?: string;
  exclude_internal?: boolean;
}) => {
  const qs = new URLSearchParams(
    Object.fromEntries(
      Object.entries(params)
        .filter(([, v]) => v !== undefined)
        .map(([k, v]) => [k, String(v)]),
    ),
  ).toString();
  return request<CategoryBreakdown[]>(
    `/categories/breakdown${qs ? `?${qs}` : ""}`,
  );
};

export const createCategory = (data: {
  id: string;
  name: string;
  icon: string;
  color: string;
}) =>
  request<Category>("/categories", {
    method: "POST",
    body: JSON.stringify(data),
  });

// Insights
export const getInsights = () => request<InsightsResponse>("/insights");
export const generateInsights = () =>
  request<InsightsResponse>("/insights/generate", { method: "POST" });

// Settings
export const getSettings = () => request<Settings>("/settings");
export const updateSettings = (data: Partial<Settings>) =>
  request<Settings>("/settings", { method: "PUT", body: JSON.stringify(data) });

// Top merchants
export const getTopMerchants = (params: {
  date_from?: string;
  date_to?: string;
  account_id?: string;
  exclude_internal?: boolean;
  limit?: number;
}) => {
  const qs = new URLSearchParams(
    Object.fromEntries(
      Object.entries(params)
        .filter(([, v]) => v !== undefined)
        .map(([k, v]) => [k, String(v)]),
    ),
  ).toString();
  return request<MerchantTotal[]>(
    `/transactions/top-merchants${qs ? `?${qs}` : ""}`,
  );
};

// Sync
export const triggerSync = () =>
  request<{ status: string }>("/sync", { method: "POST" });
export const getSyncStatus = () => request<SyncStatus>("/sync/status");
export const getSyncLogs = () => request<SyncLog[]>("/sync/logs");
export const triggerRecategorize = () =>
  request<{ status: string; categories_updated: number; amounts_fixed: number }>(
    "/sync/recategorize",
    { method: "POST" },
  );
export const getSyncDebug = () =>
  request<{
    total_accounts: number;
    total_transactions: number;
    zero_balance_count: number;
    zero_balance_accounts: Array<{ name: string; institution: string; type: string; last_synced: string }>;
    category_distribution: Array<{ category: string; count: number }>;
  }>("/sync/debug");
