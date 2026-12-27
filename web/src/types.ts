export type Kind = 'drug' | 'diagnosis' | 'lab';
export type Comparison = '' | '>' | '>=' | '<' | '<=';
export type When = 'any' | 'before_index' | 'on_or_after_index' | 'after_index';

export interface Concept { code: string; description: string; unit?: string | null }

/** One line of the question, as the person edits it. */
export interface Condition {
  id: number;
  type: Kind;
  concept: Concept | null;
  op: Comparison;
  value: string;
  when: When;
}

export interface Question {
  start: '' | 'drug' | 'diagnosis';
  startCode: Concept | null;
  minAge: string;
  maxAge: string;
  conditions: Condition[];
}

/** The body of POST /api/count. Mirrors Query in clinical/query.py. */
export interface CountQuery {
  index?: { type: 'drug' | 'diagnosis'; code: string };
  min_age_at_index?: number;
  max_age_at_index?: number;
  criteria: { type: Kind; code: string; when: When; op?: Exclude<Comparison, ''>; value?: number }[];
}

export type CountResult =
  | { refused: true; count: null; reason: string }
  | {
      refused: false;
      count: number;
      receipt: {
        filters: { filter: string; patients_left: number | string }[];
        cleaning: { records: string; rule: string; rows: number | string }[];
      };
    };

export interface Report {
  /** True on the public site, which holds made-up patients only. */
  demo: boolean;
  files: Record<string, { rows_in: number; kept: number; removed: number }>;
  removed: { file: string; reason: string; meaning: string; rows: number }[];
  changed_or_flagged: { file: string; rule: string; rows: number }[];
  privacy: { text_columns_checked: number; identifiers_found: number; dates_shifted: boolean };
}
