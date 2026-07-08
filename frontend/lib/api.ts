/** Client typé de l'API ÉcartBE — tous les appels passent par le proxy /api. */

export type Status = "added" | "removed" | "modified" | "unchanged";

export type SidePayload = {
  filename: string;
  sheets: string[];
  sheet: string | null;
  header_row: number;
  columns: string[];
  numeric_columns: string[];
  row_count: number;
  preview: Record<string, unknown>[];
};

export type ColumnMappingDto = {
  left: string;
  right: string;
  score: number;
  method: "exact" | "synonym" | "fuzzy" | "user";
};

export type MappingDto = {
  mappings: ColumnMappingDto[];
  unmapped_left: string[];
  unmapped_right: string[];
  suggested_keys: string[];
  roles: Record<string, string>;
};

export type SessionPayload = {
  session_id: string;
  a: SidePayload;
  b: SidePayload;
  mapping: MappingDto;
};

export type AnomalyDto = {
  type: string;
  severity: "error" | "warning";
  side: "A" | "B";
  column: string | null;
  row_index: number | null;
  key: string | null;
  message: string;
};

export type GroupImpactDto = {
  group: string;
  counts: Record<Status, number>;
  delta_by_column: Record<string, number>;
};

export type CompareSummary = {
  counts: Record<Status, number>;
  pct_touched: number;
  impact_by_column: Record<string, { before: number; after: number; delta: number }>;
  by_group: GroupImpactDto[];
  anomalies: AnomalyDto[];
  row_count: number;
};

export type CellChangeDto = {
  column: string;
  before: unknown;
  after: unknown;
  delta: number | null;
  delta_pct: number | null;
};

export type RowDiffDto = {
  status: Status;
  key: string;
  index_a: number | null;
  index_b: number | null;
  data: Record<string, unknown>;
  changes: CellChangeDto[];
  match_method: "key" | "fuzzy" | null;
  similarity: number | null;
};

export type CompareRequest = {
  mappings: { left: string; right: string }[];
  key_cols: string[];
  fuzzy_threshold: number;
  group_col?: string;
};

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Erreur ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* réponse sans corps JSON */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function createSession(fileA: File, fileB: File): Promise<SessionPayload> {
  const form = new FormData();
  form.append("file_a", fileA);
  form.append("file_b", fileB);
  return handle(await fetch("/api/sessions", { method: "POST", body: form }));
}

export async function createDemoSession(): Promise<SessionPayload> {
  return handle(await fetch("/api/sessions/demo", { method: "POST" }));
}

export async function updateSide(
  sessionId: string,
  side: "a" | "b",
  body: { sheet?: string; header_row?: number },
): Promise<SessionPayload> {
  return handle(await fetch(`/api/sessions/${sessionId}/sides/${side}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }));
}

export async function compare(
  sessionId: string,
  body: CompareRequest,
): Promise<CompareSummary> {
  return handle(await fetch(`/api/sessions/${sessionId}/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }));
}

export async function fetchRows(
  sessionId: string,
  params: { status?: string; group?: string; q?: string; offset?: number; limit?: number },
): Promise<{ total: number; rows: RowDiffDto[] }> {
  const search = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") search.set(k, String(v));
  }
  return handle(await fetch(`/api/sessions/${sessionId}/rows?${search}`));
}

export async function deleteSession(sessionId: string): Promise<void> {
  await fetch(`/api/sessions/${sessionId}`, { method: "DELETE" });
}

export function exportUrl(sessionId: string, kind: "xlsx" | "csv"): string {
  return `/api/sessions/${sessionId}/export.${kind}`;
}

export type AiStatus = { mode: "anthropic" | "openai" | "rules"; model: string | null };

export type SummaryResponse = {
  mode: "anthropic" | "openai" | "rules";
  model?: string;
  text: string;
  fallback_from?: string;
  fallback_reason?: string;
};

export async function aiStatus(): Promise<AiStatus> {
  return handle(await fetch("/api/ai/status"));
}

export async function generateSummary(sessionId: string): Promise<SummaryResponse> {
  return handle(await fetch(`/api/sessions/${sessionId}/summary`, { method: "POST" }));
}
