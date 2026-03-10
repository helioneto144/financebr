export interface Account {
  id: string;
  name: string;
  institution: string;
  account_type: string;
  balance: number;
  currency: string;
  last_synced: string | null;
  created_at: string;
}

export interface Category {
  id: string;
  name: string;
  icon: string;
  color: string;
  is_system: boolean;
}

export interface Transaction {
  id: string;
  account_id: string;
  date: string;
  description: string;
  amount: number;
  category_id: string | null;
  category: Category | null;
  created_at: string;
}

export interface PaginatedTransactions {
  items: Transaction[];
  total: number;
  page: number;
  page_size: number;
}

export interface TransactionSummary {
  period_start: string;
  period_end: string;
  income: number;
  expenses: number;
  net: number;
  transaction_count: number;
}

export interface MonthlySummary {
  month: string; // "YYYY-MM"
  income: number;
  expenses: number;
  net: number;
}

export interface CategoryBreakdown {
  category_id: string;
  category_name: string;
  icon: string;
  color: string;
  total: number;
  count: number;
}

export interface Insight {
  id: string;
  title: string;
  body: string;
  generated_at: string;
}

export interface InsightsResponse {
  insights: Insight[];
  generated_at: string | null;
}

export interface Settings {
  email: string;
  groq_api_key: string;
  sync_interval_minutes: number;
  port: number;
}

export interface SyncLog {
  id: number;
  started_at: string;
  finished_at: string | null;
  status: string;
  accounts_synced: number;
  transactions_added: number;
  error_message: string | null;
}

export interface SyncStatus {
  is_running: boolean;
  last_sync: SyncLog | null;
}

export interface MerchantTotal {
  description: string;
  total: number;
  count: number;
}
