// /agy tasks overlay: pick from one conversation's background tasks.
//
// Migrated from the legacy Container/SelectList/DynamicBorder custom renderer
// (removed with the old pi-tui) plus the @estebanforge/pi-tui-dialogs kit to
// the native `ctx.ui.select()` dialog (omp 19.2.1+). Watch-only: picking a
// task closes (the list IS the dashboard); tails live in the command form:
// /agy tasks tail <id>. esc closes.

import type { ExtensionUIContext } from "@oh-my-pi/pi-coding-agent";
import type { SelectItem } from "./compat/tui.js";
import type { AgyTask } from "./tasks.js";

export type TasksBrowserAction = { type: "rescan" } | { type: "close" };

export function taskItems(tasks: AgyTask[]): SelectItem[] {
	return tasks.map((t) => {
		const when = new Date(t.modifiedMs);
		const stamp = `${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}`;
		const state = t.livenessKnown ? (t.active ? "ACTIVE" : "idle") : "liveness?";
		return {
			value: String(t.id),
			label: `#${t.id} · ${state}`,
			description: `${humanBytes(t.bytes)} · last write ${stamp}`,
		};
	});
}

function humanBytes(n: number): string {
	if (n < 1024) return `${n}B`;
	if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)}KB`;
	return `${(n / (1024 * 1024)).toFixed(1)}MB`;
}

const RESCAN_LABEL = "↻ Rescan list";
const CLOSE_LABEL = "Close";

/** Render the overlay. Resolves rescan (caller re-lists and reopens) or
 *  close. */
export async function showTasksBrowser(
	ctx: ExtensionUIContext,
	tasks: AgyTask[],
	livenessKnown: boolean,
): Promise<TasksBrowserAction> {
	const items = taskItems(tasks);
	if (!livenessKnown) {
		ctx.notify("lsof not found; liveness unknown (install lsof for ACTIVE/idle)", "warning");
	}
	const options = [
		...items.map((item) => ({
			label: typeof item.label === "string" ? item.label : String(item.value ?? ""),
			description: typeof item.description === "string" ? item.description : undefined,
		})),
		{ label: RESCAN_LABEL },
		{ label: CLOSE_LABEL },
	];
	const picked = await ctx.select(
		`Antigravity tasks (${tasks.length})\n↑↓ navigate · r rescan via the rescan row · esc close · /agy tasks tail <id> for a log`,
		options,
	);
	if (picked === RESCAN_LABEL) return { type: "rescan" };
	return { type: "close" };
}
