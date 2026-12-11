import { createHash } from "node:crypto";

import type { ToolContext } from "@grok/agent-sdk/tools";

const DEFAULT_BASE_URL = "https://popme.pl";
const RESPONSE_CHAR_LIMIT = 24_000;

type JsonPrimitive = string | number | boolean | null;
type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue };

export type ShopCall = {
  ok: boolean;
  status?: number;
  data?: JsonValue;
  error?: string;
  truncated?: boolean;
  duplicate?: boolean;
};

function asJson(value: unknown): JsonValue {
  if (value === null || typeof value === "string" || typeof value === "boolean") {
    return value;
  }
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }
  if (Array.isArray(value)) {
    return value.map((item) => asJson(item));
  }
  if (typeof value === "object") {
    const out: { [key: string]: JsonValue } = {};
    for (const [key, item] of Object.entries(value)) {
      out[key] = asJson(item);
    }
    return out;
  }
  return String(value);
}

export function shopBaseUrl(): string {
  const configured = process.env.SHOPER_BASE_URL?.trim();
  return configured ? configured : DEFAULT_BASE_URL;
}

export function resolveShopUrl(
  path: string,
): { url: string } | { error: string } {
  const trimmed = path.trim();
  if (!trimmed.startsWith("/webapi/rest/")) {
    return { error: "Ścieżka musi zaczynać się od /webapi/rest/." };
  }
  if (trimmed.includes("\\") || trimmed.includes("..")) {
    return { error: "Ścieżka jest niedozwolona." };
  }

  let base: URL;
  try {
    base = new URL(shopBaseUrl());
  } catch {
    return { error: "SHOPER_BASE_URL jest niepoprawny." };
  }
  if (base.protocol !== "https:") {
    return { error: "SHOPER_BASE_URL musi używać https." };
  }
  if (base.username || base.password) {
    return { error: "SHOPER_BASE_URL nie może zawierać danych logowania." };
  }
  if (base.pathname !== "/" && base.pathname !== "") {
    return {
      error: "SHOPER_BASE_URL ma być adresem sklepu, na przykład https://popme.pl.",
    };
  }

  let url: URL;
  try {
    url = new URL(trimmed, base.origin);
  } catch {
    return { error: "Ścieżka jest niepoprawna." };
  }
  if (url.origin !== base.origin || !url.pathname.startsWith("/webapi/rest/")) {
    return { error: "Ścieżka wychodzi poza API sklepu." };
  }
  return { url: url.toString() };
}

export function requestBody(value: unknown): { json: string } | { error: string } {
  if (value === undefined) {
    return { json: "" };
  }
  let json: string;
  try {
    json = JSON.stringify(value);
  } catch {
    return { error: "Treść żądania nie jest poprawnym JSON." };
  }
  if (json === undefined) {
    return { error: "Treść żądania nie jest poprawnym JSON." };
  }
  return { json };
}

export async function callShop(options: {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;
  body?: unknown;
}): Promise<ShopCall> {
  const resolved = resolveShopUrl(options.path);
  if ("error" in resolved) {
    return { ok: false, error: resolved.error };
  }
  const encoded = requestBody(options.body);
  if ("error" in encoded) {
    return { ok: false, error: encoded.error };
  }
  if (options.method === "GET" && encoded.json !== "") {
    return { ok: false, error: "Odczyt nie przyjmuje treści żądania." };
  }

  const token = process.env.SHOPER_TOKEN?.trim() ?? "";
  if (!token) {
    return {
      ok: false,
      error: "Brak SHOPER_TOKEN. Ustaw token w konfiguracji agenta, poza repozytorium.",
    };
  }

  let response: Response;
  try {
    response = await fetch(resolved.url, {
      method: options.method,
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/json",
        ...(encoded.json === "" ? {} : { "Content-Type": "application/json" }),
      },
      body: encoded.json === "" ? undefined : encoded.json,
      redirect: "manual",
      signal: AbortSignal.timeout(20_000),
    });
  } catch {
    return { ok: false, error: "Nie udało się połączyć ze sklepem." };
  }

  if (response.status >= 300 && response.status < 400) {
    return {
      ok: false,
      status: response.status,
      error: "API sklepu odesłało przekierowanie. Nie podążam za nim.",
    };
  }

  const text = await response.text();
  const truncated = text.length > RESPONSE_CHAR_LIMIT;
  const slice = truncated ? text.slice(0, RESPONSE_CHAR_LIMIT) : text;
  let data: JsonValue = slice;
  try {
    data = asJson(JSON.parse(slice));
  } catch {
    data = slice;
  }
  if (!response.ok) {
    return {
      ok: false,
      status: response.status,
      data,
      truncated,
      error: `Sklep odpowiedział statusem ${response.status}.`,
    };
  }
  return { ok: true, status: response.status, data, truncated };
}

export function writeFingerprint(method: string, path: string, body: unknown): string {
  const encoded = requestBody(body);
  const json = "error" in encoded ? "" : encoded.json;
  return createHash("sha256").update(`${method}\n${path}\n${json}`).digest("hex");
}

export async function priorWrite(
  ctx: ToolContext,
  fingerprint: string,
): Promise<unknown> {
  try {
    return await ctx.host.kv.get(`shoper-write:${ctx.session.id}:${fingerprint}`);
  } catch {
    return undefined;
  }
}

export async function rememberWrite(
  ctx: ToolContext,
  fingerprint: string,
  status: number | undefined,
): Promise<void> {
  try {
    await ctx.host.kv.put(`shoper-write:${ctx.session.id}:${fingerprint}`, {
      status: status ?? null,
      at: ctx.now().toISOString(),
    });
  } catch {
    // A scratch tool call has no durable store.
  }
}
