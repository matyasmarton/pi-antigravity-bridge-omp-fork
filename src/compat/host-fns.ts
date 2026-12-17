/**
 * Fork-local vendored host functions (omp 19.2.1+).
 *
 * The bundled `@oh-my-pi/pi-coding-agent` module omits these pure helpers
 * (importing any of them fails extension validation), so they are vendored
 * here with logic byte-identical to the canonical pre-19.2 implementations
 * (`@earendil-works/pi-coding-agent@1.1.0`: `dist/core/messages.js`,
 * `dist/core/session-manager.js`, `dist/core/compaction/compaction.js`).
 * All are pure functions over entry/message data — no host coupling, no
 * session I/O — so vendoring cannot drift from host behavior.
 *
 * `estimateTokens` IS still bundled, so it stays an import (same metering
 * the host uses).
 */

import { estimateTokens } from "@oh-my-pi/pi-coding-agent";
import type { SessionEntry } from "@oh-my-pi/pi-coding-agent";

/** LLM usage shape (structural subset actually read below). */
export interface UsageLike {
	totalTokens?: number;
	input?: number;
	output?: number;
	cacheRead?: number;
	cacheWrite?: number;
}

type AnyEntry = SessionEntry & {
	type?: string;
	id?: string;
	parentId?: string;
	message?: {
		role?: string;
		content?: unknown;
		usage?: UsageLike;
		stopReason?: string;
		provider?: string;
		model?: string;
	};
	modelId?: string;
	model?: string;
	summary?: string;
	fromId?: string;
	tokensBefore?: number;
	customType?: string;
	content?: unknown;
	display?: unknown;
	details?: unknown;
	timestamp?: number;
};

type AnyMessage = {
	role?: string;
	content?: unknown;
	usage?: UsageLike;
	stopReason?: string;
	timestamp?: number;
	summary?: string;
	fromId?: string;
	tokensBefore?: number;
	customType?: string;
	display?: unknown;
	details?: unknown;
	excludeFromContext?: boolean;
	command?: string;
	output?: string;
	cancelled?: boolean;
	exitCode?: number | null;
	truncated?: boolean;
	fullOutputPath?: string;
	provider?: string;
	model?: string;
};

/** Total context tokens from usage (native total or component sum). */
export function calculateContextTokens(usage: UsageLike): number {
	return (
		usage.totalTokens || (usage.input ?? 0) + (usage.output ?? 0) + (usage.cacheRead ?? 0) + (usage.cacheWrite ?? 0)
	);
}

export const COMPACTION_SUMMARY_PREFIX = `The conversation history before this point was compacted into the following summary:

<summary>
`;
export const COMPACTION_SUMMARY_SUFFIX = `
</summary>`;
export const BRANCH_SUMMARY_PREFIX = `The following is a summary of a branch that this conversation came back from:

<summary>
`;
export const BRANCH_SUMMARY_SUFFIX = `</summary>`;

/** Convert a BashExecutionMessage to user message text for LLM context. */
export function bashExecutionToText(msg: AnyMessage): string {
	let text = `Ran \`${msg.command}\`\n`;
	if (msg.output) {
		text += `\`\`\`\n${msg.output}\n\`\`\``;
	} else {
		text += "(no output)";
	}
	if (msg.cancelled) {
		text += "\n\n(command cancelled)";
	} else if (msg.exitCode !== null && msg.exitCode !== undefined && msg.exitCode !== 0) {
		text += `\n\nCommand exited with code ${msg.exitCode}`;
	}
	if (msg.truncated && msg.fullOutputPath) {
		text += `\n\n[Output truncated. Full output: ${msg.fullOutputPath}]`;
	}
	return text;
}

export function createBranchSummaryMessage(summary: string, fromId: string, timestamp: number) {
	return { role: "branchSummary", summary, fromId, timestamp: new Date(timestamp).getTime() };
}

export function createCompactionSummaryMessage(summary: string, tokensBefore: number, timestamp: number) {
	return {
		role: "compactionSummary",
		summary,
		tokensBefore,
		timestamp: new Date(timestamp).getTime(),
	};
}

/** Convert CustomMessageEntry to AgentMessage format. */
export function createCustomMessage(
	customType: string,
	content: unknown,
	display: unknown,
	details: unknown,
	timestamp: number,
) {
	return { role: "custom", customType, content, display, details, timestamp: new Date(timestamp).getTime() };
}

/**
 * Project one selected session entry into LLM/runtime messages.
 * Plain custom entries are display/state entries and do not participate.
 */
export function sessionEntryToContextMessages(entry: SessionEntry): AnyMessage[] {
	const e = entry as unknown as AnyEntry;
	if (e.type === "message") {
		const message = (e.message ?? {}) as AnyMessage;
		// Session files are parsed without validation; old versions, forks, or
		// hand-edited files can contain messages with null/missing content.
		if (
			(message.role === "user" || message.role === "assistant" || message.role === "toolResult") &&
			message.content == null
		) {
			return [{ ...message, content: [] }];
		}
		return [message];
	}
	if (e.type === "custom_message") {
		return [createCustomMessage(e.customType ?? "", e.content ?? [], e.display, e.details, e.timestamp ?? 0)];
	}
	if (e.type === "branch_summary" && e.summary) {
		return [createBranchSummaryMessage(e.summary, e.fromId ?? "", e.timestamp ?? 0)];
	}
	if (e.type === "compaction") {
		return [createCompactionSummaryMessage(e.summary ?? "", e.tokensBefore ?? 0, e.timestamp ?? 0)];
	}
	return [];
}

function buildEntryIndex(entries: SessionEntry[], byId?: Map<string, SessionEntry>): Map<string, SessionEntry> {
	if (byId) return byId;
	const index = new Map<string, SessionEntry>();
	for (const entry of entries) {
		index.set((entry as unknown as AnyEntry).id ?? "", entry);
	}
	return index;
}

function buildSessionPath(
	entries: SessionEntry[],
	leafId?: string | null,
	byId?: Map<string, SessionEntry>,
): SessionEntry[] {
	const index = buildEntryIndex(entries, byId);
	let leaf: SessionEntry | undefined;
	if (leafId === null) return [];
	if (leafId) leaf = index.get(leafId);
	leaf ??= entries[entries.length - 1];
	if (!leaf) return [];
	const path: SessionEntry[] = [];
	let current: SessionEntry | undefined = leaf;
	while (current) {
		path.push(current);
		const parentId = (current as unknown as AnyEntry).parentId;
		current = parentId ? index.get(parentId) : undefined;
	}
	path.reverse();
	return path;
}

function getSessionContextSettings(path: SessionEntry[]): { thinkingLevel: string; model: unknown } {
	let thinkingLevel = "off";
	let model: unknown = null;
	for (const entry of path) {
		const e = entry as unknown as AnyEntry;
		if (e.type === "thinking_level_change") {
			thinkingLevel = e.thinkingLevel ?? thinkingLevel;
		} else if (e.type === "model_change") {
			model = { provider: e.provider, modelId: e.modelId };
		} else if (e.type === "message" && e.message?.role === "assistant") {
			model = { provider: e.message.provider, modelId: e.message.model };
		}
	}
	return { thinkingLevel, model };
}

/**
 * Build the active, compaction-aware session entry list (follows the current
 * leaf path; latest compaction represented by itself + kept entries after it).
 */
export function buildContextEntries(
	entries: SessionEntry[],
	leafId?: string | null,
	byId?: Map<string, SessionEntry>,
): SessionEntry[] {
	const path = buildSessionPath(entries, leafId, byId);
	let compaction: SessionEntry | null = null;
	for (const entry of path) {
		if ((entry as unknown as AnyEntry).type === "compaction") compaction = entry;
	}
	if (!compaction) return path;
	const compactionId = (compaction as unknown as AnyEntry).id;
	const compactionIdx = path.findIndex((entry) => (entry as unknown as AnyEntry).id === compactionId);
	if (compactionIdx < 0) return path;
	const firstKeptEntryId = (compaction as unknown as AnyEntry & { firstKeptEntryId?: string }).firstKeptEntryId;
	const contextEntries: SessionEntry[] = [compaction];
	let foundFirstKept = false;
	for (let i = 0; i < compactionIdx; i++) {
		const entry = path[i];
		if ((entry as unknown as AnyEntry).id === firstKeptEntryId) foundFirstKept = true;
		if (foundFirstKept) contextEntries.push(entry);
	}
	contextEntries.push(...path.slice(compactionIdx + 1));
	return contextEntries;
}

/** Build the session context from entries using tree traversal. */
export function buildSessionContext(
	entries: SessionEntry[],
	leafId?: string | null,
	byId?: Map<string, SessionEntry>,
): { messages: AnyMessage[]; thinkingLevel: string; model: unknown } {
	const path = buildSessionPath(entries, leafId, byId);
	const { thinkingLevel, model } = getSessionContextSettings(path);
	const messages = buildContextEntries(entries, leafId, byId).flatMap(sessionEntryToContextMessages);
	return { messages, thinkingLevel, model };
}

/**
 * Transform AgentMessages (including custom types) to LLM-compatible Messages.
 */
export function convertToLlm(messages: AnyMessage[]): AnyMessage[] {
	return messages
		.map((m) => {
			switch (m.role) {
				case "bashExecution":
					// Skip messages excluded from context (!! prefix)
					if (m.excludeFromContext) return undefined;
					return {
						role: "user",
						content: [{ type: "text", text: bashExecutionToText(m) }],
						timestamp: m.timestamp,
					};
				case "custom": {
					const content =
						typeof m.content === "string" ? [{ type: "text", text: m.content }] : m.content;
					return { role: "user", content, timestamp: m.timestamp };
				}
				case "branchSummary":
					return {
						role: "user",
						content: [{ type: "text", text: BRANCH_SUMMARY_PREFIX + m.summary + BRANCH_SUMMARY_SUFFIX }],
						timestamp: m.timestamp,
					};
				case "compactionSummary":
					return {
						role: "user",
						content: [
							{ type: "text", text: COMPACTION_SUMMARY_PREFIX + m.summary + COMPACTION_SUMMARY_SUFFIX },
						],
						timestamp: m.timestamp,
					};
				case "user":
				case "assistant":
				case "toolResult":
					return m;
				default:
					return undefined;
			}
		})
		.filter((m) => m !== undefined);
}

function isCutPointMessage(message: AnyMessage): boolean {
	switch (message.role) {
		case "user":
		case "assistant":
		case "bashExecution":
		case "custom":
		case "branchSummary":
		case "compactionSummary":
			return true;
		case "toolResult":
			return false;
	}
	return false;
}

function isTurnStartMessage(message: AnyMessage): boolean {
	switch (message.role) {
		case "user":
		case "bashExecution":
		case "custom":
		case "branchSummary":
		case "compactionSummary":
			return true;
		case "assistant":
		case "toolResult":
			return false;
	}
	return false;
}

function isTurnStartEntry(entry: SessionEntry): boolean {
	if ((entry as unknown as AnyEntry).type === "compaction") return false;
	return sessionEntryToContextMessages(entry).some(isTurnStartMessage);
}

/** Indices of context-visible user-like or assistant messages (never tool results). */
function findValidCutPoints(entries: SessionEntry[], startIndex: number, endIndex: number): number[] {
	const cutPoints: number[] = [];
	for (let i = startIndex; i < endIndex; i++) {
		const entry = entries[i];
		if ((entry as unknown as AnyEntry).type === "compaction") continue;
		if (sessionEntryToContextMessages(entry).some(isCutPointMessage)) cutPoints.push(i);
	}
	return cutPoints;
}

/** Context-visible user-role message starting the turn containing entryIndex (-1 if none). */
export function findTurnStartIndex(entries: SessionEntry[], entryIndex: number, startIndex: number): number {
	for (let i = entryIndex; i >= startIndex; i--) {
		if (isTurnStartEntry(entries[i])) return i;
	}
	return -1;
}

/**
 * Find the cut point keeping approximately `keepRecentTokens`. Walk backwards
 * from newest accumulating estimates; cut at the closest valid cut point.
 * Never cuts at tool results. See canonical findCutPoint for full contract.
 */
export function findCutPoint(
	entries: SessionEntry[],
	startIndex: number,
	endIndex: number,
	keepRecentTokens: number,
): { firstKeptEntryIndex: number; turnStartIndex: number; isSplitTurn: boolean } {
	const cutPoints = findValidCutPoints(entries, startIndex, endIndex);
	if (cutPoints.length === 0) {
		return { firstKeptEntryIndex: startIndex, turnStartIndex: -1, isSplitTurn: false };
	}
	let accumulatedTokens = 0;
	let cutIndex = cutPoints[0];
	for (let i = endIndex - 1; i >= startIndex; i--) {
		const entry = entries[i];
		const messageTokens = sessionEntryToContextMessages(entry).reduce(
			(sum, message) => sum + estimateTokens(message as never),
			0,
		);
		if (messageTokens === 0) continue;
		accumulatedTokens += messageTokens;
		if (accumulatedTokens >= keepRecentTokens) {
			for (let c = 0; c < cutPoints.length; c++) {
				if (cutPoints[c] >= i) {
					cutIndex = cutPoints[c];
					break;
				}
			}
			break;
		}
	}
	while (cutIndex > startIndex) {
		const prevEntry = entries[cutIndex - 1];
		if (
			(prevEntry as unknown as AnyEntry).type === "compaction" ||
			sessionEntryToContextMessages(prevEntry).length > 0
		) {
			break;
		}
		cutIndex--;
	}
	const cutEntry = entries[cutIndex];
	const startsTurn = isTurnStartEntry(cutEntry);
	const turnStartIndex = startsTurn ? -1 : findTurnStartIndex(entries, cutIndex, startIndex);
	return { firstKeptEntryIndex: cutIndex, turnStartIndex, isSplitTurn: !startsTurn && turnStartIndex !== -1 };
}
