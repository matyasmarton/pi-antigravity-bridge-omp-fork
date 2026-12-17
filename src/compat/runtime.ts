/**
 * pi-subagents fork — runtime compatibility boundary.
 *
 * All `@earendil-works/pi-coding-agent` / `@earendil-works/pi-ai` imports
 * across the fork go through here, remapped to the maintained
 * `@oh-my-pi/*` scopes. Type-only imports are erased at runtime so they can
 * never break extension loading.
 *
 * Verified against `@oh-my-pi/pi-coding-agent@19.2.1`: defineTool,
 * getAgentDir, parseFrontmatter, createCodingTools, createReadOnlyTools
 * exist. getSettingsListTheme / getMarkdownTheme / DynamicBorder do NOT
 * exist in 19.2.1 — local stubs below replace them so no call site imports
 * a missing export (which would fail extension validation the same way the
 * old pi-tui imports did).
 *
 * If omp renames scopes again, only this file + compat/tui.ts change.
 */

export type {
  AgentSession,
  AgentSessionEvent,
  ExtensionAPI,
  ExtensionCommandContext,
  ExtensionContext,
  LoadExtensionsResult,
} from "@oh-my-pi/pi-coding-agent";

export {
  createCodingTools,
  createReadOnlyTools,
  defineTool,
  getAgentDir,
  parseFrontmatter,
} from "@oh-my-pi/pi-coding-agent";

export type { Model, ThinkingLevel } from "@oh-my-pi/pi-ai";
export type { Theme } from "@oh-my-pi/pi-coding-agent";

/** Stub: 19.2.1 removed getSettingsListTheme; menus use ctx.ui.select(). */
export function getSettingsListTheme(): Record<string, never> {
  return {};
}

/** Stub: 19.2.1 removed getMarkdownTheme; viewer renders plain rows. */
export function getMarkdownTheme(): Record<string, never> {
  return {};
}
