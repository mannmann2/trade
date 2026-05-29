// ── Research ────────────────────────────────────────────────────────────────

export type Sentiment = 'positive' | 'neutral' | 'negative';
export type Severity  = 'low' | 'medium' | 'high';
export type Rating    = 'overweight' | 'neutral' | 'underweight';
export type Horizon   = 'swing' | '3mo' | '12mo+';

export interface PickerRow {
  ticker: string;
  sector: string | null;
  raw_score: number;
  score: number;
  buys: number;
  sells: number;
  parties: string[];
  legislators: string[];
  legislators_count: number;
  trades: string[];
}

export interface ResearchDayMeta {
  date: string;
  ticker: string;
  status: 'pending' | 'ready' | 'failed';
  model: string | null;
  cost_usd: number | null;
  generated_at: string;
}

// Brief sections (backend-computed)
export interface IdentityBlock {
  price: number | null;
  change_1d_pct: number | null;
  change_5d_pct: number | null;
  change_1m_pct: number | null;
  change_ytd_pct: number | null;
  high_52w: number | null;
  low_52w: number | null;
  market_cap_b: number | null;
  adv_30d_m: number | null;
  beta: number | null;
  short_interest_pct: number | null;
  next_earnings: string | null;
  as_of: string;
}

export interface ValuationBlock {
  pe_ttm: number | null;
  pe_fwd: number | null;
  ev_ebitda_fwd: number | null;
  ps_ttm: number | null;
  fcf_yield_pct: number | null;
  sector_pe_fwd: number | null;
  dividend_yield_pct: number | null;
}

export interface FinancialsRow {
  period: string;
  revenue_b: number | null;
  rev_yoy_pct?: number | null;
  net_income_b: number | null;
  gm_pct: number | null;
  om_pct: number | null;
}

export interface PeerRow {
  ticker: string;
  mcap_b: number | null;
  pe_fwd: number | null;
  ps_ttm: number | null;
  gm_pct: number | null;
  perf_1m_pct: number | null;
  rev_growth_pct?: number | null;
}

export interface OwnershipBlock {
  quarter: string | null;
  top_13f_buyers_last_q: { fund_name: string; delta_value_m: number; delta_shares_m: number }[];
  top_13f_sellers_last_q: { fund_name: string; delta_value_m: number; delta_shares_m: number }[];
  politician_net_30d: 'net buy' | 'net sell' | 'neutral';
  insider_net_3m_m?: number;
  institutional_pct?: number;
}

export interface ConsensusBlock {
  analyst_count: number | null;
  mean_pt: number | null;
  high_pt: number | null;
  low_pt: number | null;
  recommendation: string | null;
  recommendation_mean: number | null;
}

export interface OptionsBlock {
  iv_30d_pct: number | null;
  put_call_volume_ratio: number | null;
  put_call_oi_ratio: number | null;
  front_expiry: string | null;
  notable_strikes: {
    type: 'call' | 'put';
    expiry: string;
    strike: number;
    oi: number;
    vol_today: number;
    iv_pct: number | null;
  }[];
}

export interface TechnicalsBlock {
  ma_50: number | null;
  ma_200: number | null;
  rsi_14: number | null;
  support: number[];
  resistance: number[];
  volume_pattern: string | null;
}

export interface MacroBlock {
  as_of: string;
  ust_10y_pct: number | null;
  spx_level: number | null;
  spx_change_1m_pct: number | null;
  spx_rsi_14: number | null;
  vix: number | null;
  regime_note: string;
}

export interface WhyPicked {
  score: number | null;
  summary: string;
  trades: LegislatorTrade[];
}

// Agent sections
export interface Stance {
  rating: Rating;
  horizon: Horizon;
  conviction: 1 | 2 | 3 | 4 | 5;
  price_target_12m: number;
  one_line: string;
}

export interface ThesisPillar {
  title: string;
  body: string;
  citations?: number[];
}

export interface Scenario {
  price_target: number;
  return_pct: number;
  probability_pct: number;
  must_be_true: string[];
}

export interface Catalyst {
  date: string;
  type: 'earnings' | 'regulatory' | 'product' | 'macro' | 'event';
  title: string;
  impact: Severity;
  notes?: string;
}

export interface Risk {
  risk: string;
  probability: Severity;
  impact: Severity;
  mitigant?: string;
}

export interface NewsItem {
  date: string;
  headline: string;
  source?: string;
  url?: string;
  sentiment: Sentiment;
  tldr?: string;
}

export interface Flag {
  type: 'regulatory' | 'litigation' | 'esg' | 'governance' | 'other';
  severity: Severity;
  summary: string;
  citations?: number[];
}

export interface HorizonView {
  view: 'constructive' | 'neutral' | 'cautious';
  notes: string;
  entry?: number;
  entry_zone?: [number, number];
  stop?: number;
  target?: number;
}

export interface Source {
  n: number;
  title: string;
  url: string;
  accessed?: string;
}

export interface StanceDrift {
  prev_date: string;
  prev_rating: Rating;
  rating_changed: boolean;
  prev_conviction: number | null;
  conviction_delta: number | null;
  prev_pt_12m: number | null;
  pt_change_pct: number | null;
}

// Full report (merged brief + agent submission)
export interface ResearchReport {
  date: string;
  ticker: string;
  name?: string;
  sector?: string;
  industry?: string;

  // Backend
  identity: IdentityBlock;
  valuation: ValuationBlock;
  financials: FinancialsRow[];
  technicals: TechnicalsBlock;
  options_flow: OptionsBlock;
  consensus: ConsensusBlock;
  peers: PeerRow[];
  ownership: OwnershipBlock;
  macro_context: MacroBlock;
  why_picked: WhyPicked;
  generated_at: string;

  // Agent
  snapshot: string;
  stance: Stance;
  thesis: string;
  thesis_pillars: ThesisPillar[];
  scenarios: { bull: Scenario; base: Scenario; bear: Scenario };
  catalysts: Catalyst[];
  risks: Risk[];
  news: NewsItem[];
  flags: Flag[];
  horizon_views: { swing: HorizonView; three_month: HorizonView; twelve_month: HorizonView };
  sources: Source[];
  stance_drift?: StanceDrift | null;
}

export interface ResearchDayFull {
  date: string;
  ticker: string;
  status: 'ready' | 'pending' | 'failed';
  model: string | null;
  cost_usd: number | null;
  tokens_in: number | null;
  tokens_out: number | null;
  tool_calls: number | null;
  generated_at: string;
  error: string | null;
  report: ResearchReport | null;
}

// ── Congress ────────────────────────────────────────────────────────────────

export interface LegislatorTrade {
  id: string;
  bioguide_id: string | null;
  full_name: string;
  party: string | null;
  chamber: string | null;
  state: string | null;
  ticker: string | null;
  exchange: string | null;
  company: string | null;
  side: string | null;
  traded_date: string | null;
  published_date: string | null;
  filed_lag_days: number | null;
  amount_range: string | null;
  price: number | null;
  owner: string | null;
  asset_type: string | null;
  source_url: string | null;
}

export interface TickerAggregate {
  ticker: string;
  trade_count: number;
  buys: number;
  sells: number;
  unique_legislators: number;
  unique_parties: number;
  latest_published: string;
}

export interface LegislatorDetail {
  bioguide_id: string;
  full_name: string;
  chamber: string | null;
  party: string | null;
  state: string | null;
  district: string | null;
  leadership_role: string | null;
  photo_url: string | null;
  // congress.gov fields
  bills_sponsored: number | null;
  bills_cosponsored: number | null;
  twitter_account: string | null;
  official_url: string | null;
  birth_year: string | null;
  congress_updated_at: string | null;
  committees: { congress: number; committee: string; role: string }[];
  trades: LegislatorTrade[];
}

// ── Funds ───────────────────────────────────────────────────────────────────

export interface Fund {
  cik: string;
  name: string;
  category: string | null;
  filed_lag_days: number | null;
  holdings_count: number;
}

export interface FundHolding {
  cik: string;
  quarter: string;
  cusip: string;
  ticker: string | null;
  name: string;
  shares: number;
  value_usd: number;
}

export interface FundDiffRow {
  cusip: string;
  ticker: string | null;
  name: string;
  old_shares: number;
  new_shares: number;
  old_value: number;
  new_value: number;
  delta_shares: number;
  delta_value: number;
}

export interface FundDiff {
  cik: string;
  error?: string;
  old_quarter: string;
  new_quarter: string;
  old_quarter_url: string | null;
  new_quarter_url: string | null;
  added: FundDiffRow[];
  exited: FundDiffRow[];
  increased: FundDiffRow[];
  decreased: FundDiffRow[];
  new_total_value: number;
  old_total_value: number;
}

export interface TickerConsensusHolder {
  fund_name: string;
  cik: string;
  cusip: string;
  shares: number;
  value_usd: number;
  put_call: string | null;
  status: 'new' | 'increased' | 'decreased' | 'unchanged' | 'existing';
  delta_shares: number | null;
  delta_value: number | null;
}

export interface TickerConsensus {
  ticker: string;
  quarter: string;
  holders: TickerConsensusHolder[];
}

export interface TopTicker {
  ticker: string;
  fund_count: number;
  total_value: number;
  total_shares: number;
  quarter: string;
}

// ── T212 ────────────────────────────────────────────────────────────────────

export interface T212Position {
  ticker: string;        // full T212 ticker e.g. "SNPS_US_EQ"
  name: string;          // instrument name e.g. "Synopsys"
  currency: string;      // native currency e.g. "USD", "GBX", "GBP", "EUR"
  quantity: number;
  averagePrice: number;  // avg cost in native currency
  currentPrice: number;  // current price in native currency
  ppl: number;           // unrealized P&L in GBP (from T212 response)
  fxPpl: number | null;  // FX component of P&L in GBP (null for same-currency)
  costGbp: number;       // cost basis in GBP
  valueGbp: number;      // current market value in GBP
}

export interface T212Account {
  free: number;
  invested: number;
  ppl: number;
  result: number;
  total: number;
  blocked: number;
}

export interface T212Order {
  id?: string | number;
  ticker?: string;
  side?: string;
  quantity?: number;
  status?: string;
  created_at?: string;
}
