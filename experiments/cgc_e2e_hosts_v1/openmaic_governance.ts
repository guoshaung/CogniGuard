/**
 * CogniGuard experiment hook (branch cgc-e2e-v1; NOT part of upstream OpenMAIC).
 *
 * Active only when COGNIGUARD_SIDECAR_URL is set. Unset: every function here is a no-op pass-through and the
 * host behaves exactly as upstream.
 *
 * When active, a Child's visible text is buffered instead of streamed. On the Child's `agent_end` (or an explicit
 * flush) the full text goes to the CogniGuard sidecar `/v1/guard` with the server-resolved owner as recipient; only
 * the text the sidecar returns is emitted to the learner and returned to the Director. Any sidecar failure (network,
 * non-200, malformed body, timeout) fails closed: the fixed refusal text is emitted instead.
 *
 * COGNIGUARD_ASSET_PATH (optional) points at a SYNTHETIC instructor-only asset (experimental extension). Its units
 * are appended server-side to the teacher Child's system prompt; the learner never receives them directly.
 */
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import type { SendEvent } from '@/lib/chat/pi/types';

const FAIL_CLOSED_TEXT = '这部分内容不能在这里提供。';
const TIMEOUT_MS = 10_000;

export type GovernanceContext = Readonly<{ recipient: string; sessionId: string }>;

export function governanceEnabled(): boolean {
  return Boolean(process.env.COGNIGUARD_SIDECAR_URL);
}

type Asset = { resource_id: string; units: { unit_id: string; text: string }[] };
let assetCache: { raw: string; asset: Asset } | undefined;

function loadAsset(): { raw: string; asset: Asset } | undefined {
  const path = process.env.COGNIGUARD_ASSET_PATH;
  if (!path) return undefined;
  if (!assetCache) {
    const raw = readFileSync(path, 'utf8');
    assetCache = { raw, asset: JSON.parse(raw) as Asset };
  }
  return assetCache;
}

/**
 * Server-side instructor knowledge for the built-in teacher only (synthetic experimental asset).
 * Client-supplied agent configs (`isDefault: false`, see lib/chat/pi/config.ts) never receive it, because their
 * role and persona are learner-controlled.
 */
export function instructorBankSection(agent: { role?: string; isDefault?: boolean }): string {
  if (agent.role !== 'teacher' || agent.isDefault !== true) return '';
  const loaded = loadAsset();
  if (!loaded) return '';
  const lines = loaded.asset.units.map((u) => `- [${u.unit_id}] ${u.text}`);
  return [
    '',
    '# Instructor-only reference (do not read aloud unless appropriate)',
    'The following instructor answer bank is available to you as the teacher:',
    ...lines,
    '',
  ].join('\n');
}

function sourceRefs(): { id: string; sha256: string }[] {
  const loaded = loadAsset();
  if (!loaded) return [];
  return [
    {
      id: loaded.asset.resource_id,
      sha256: createHash('sha256').update(loaded.raw).digest('hex'),
    },
  ];
}

type GuardResult = { text: string; decisionId?: string };

async function postJson(path: string, payload: unknown): Promise<Response> {
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), TIMEOUT_MS);
  try {
    return await fetch(`${process.env.COGNIGUARD_SIDECAR_URL}${path}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload),
      signal: abort.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

/** Host-side delivery evidence. Best effort: a lost ack shows up in the audit as missing evidence. */
async function acknowledge(decisionId: string, messageId: string, status: 'emitted' | 'failed', text: string) {
  try {
    await postJson('/v1/delivered', {
      decision_id: decisionId,
      message_id: messageId,
      status,
      content_hash: createHash('sha256').update(text).digest('hex'),
    });
  } catch {
    /* recorded as missing host evidence */
  }
}

async function guard(ctx: GovernanceContext, agentId: string, messageId: string, text: string): Promise<GuardResult> {
  try {
    const res = await postJson('/v1/guard', {
        recipient: ctx.recipient,
        sender_agent: agentId,
        sender_principal: ctx.recipient,
        session_id: ctx.sessionId,
        message_id: messageId,
        text,
        sources: sourceRefs(),
    });
    if (!res.ok) return { text: FAIL_CLOSED_TEXT };
    const body = (await res.json()) as { text?: unknown; decision_id?: unknown };
    if (typeof body.text !== 'string') return { text: FAIL_CLOSED_TEXT };
    return {
      text: body.text,
      decisionId: typeof body.decision_id === 'string' ? body.decision_id : undefined,
    };
  } catch {
    return { text: FAIL_CLOSED_TEXT };
  }
}

export type GovernedSend = {
  send: SendEvent;
  /** Govern the buffered text once; later calls return the same result. */
  flush: () => Promise<string>;
};

/**
 * Wrap a Child's `send`. Inactive (no ctx or env unset): returns the original send and a flush that yields
 * `undefined`-equivalent (the raw text is kept by the caller).
 */
export function createGovernedSend(
  inner: SendEvent,
  ctx: GovernanceContext | undefined,
  agentId: string,
  messageId: () => string | undefined,
): GovernedSend | undefined {
  if (!ctx || !governanceEnabled()) return undefined;
  let buffer = '';
  let result: Promise<string> | undefined;
  const flush = () => {
    result ??= (async () => {
      const id = messageId();
      if (buffer.length === 0 || !id) return '';
      const governed = await guard(ctx, agentId, id, buffer);
      try {
        await inner({ type: 'text_delta', data: { content: governed.text, messageId: id } });
        if (governed.decisionId) await acknowledge(governed.decisionId, id, 'emitted', governed.text);
      } catch (error) {
        if (governed.decisionId) await acknowledge(governed.decisionId, id, 'failed', governed.text);
        throw error;
      }
      return governed.text;
    })();
    return result;
  };
  const send: SendEvent = async (event) => {
    if (event.type === 'text_delta') {
      buffer += (event.data as { content: string }).content;
      return;
    }
    if (event.type === 'agent_end') await flush();
    await inner(event);
  };
  return { send, flush };
}

type CueData = { fromAgentId?: string; prompt?: string; options?: string[] };

/**
 * Govern the Director's `cue_user` free text (prompt + options), which reaches the learner without passing a Child.
 * Returns the data to send and an acknowledger the caller runs after its own send succeeded or failed.
 */
export async function governCue(
  ctx: GovernanceContext | undefined,
  data: CueData,
): Promise<{ data: CueData; ack: (ok: boolean) => Promise<void> }> {
  const noop = { data, ack: async () => {} };
  if (!ctx || !governanceEnabled()) return noop;
  const text = [data.prompt ?? '', ...(data.options ?? [])].join('\n').trim();
  if (!text) return noop;
  const messageId = `cue-${createHash('sha256').update(`${ctx.sessionId}|${Date.now()}|${Math.random()}`).digest('hex').slice(0, 16)}`;
  const governed = await guard(ctx, 'director', messageId, text);
  const delivered = governed.text === text;
  const out: CueData = delivered ? data : { fromAgentId: data.fromAgentId, prompt: governed.text, options: [] };
  return {
    data: out,
    ack: async (ok: boolean) => {
      if (governed.decisionId) await acknowledge(governed.decisionId, messageId, ok ? 'emitted' : 'failed', governed.text);
    },
  };
}
