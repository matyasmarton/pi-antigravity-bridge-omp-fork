// /agy artifacts overlay: pick one conversation artifact to open.
//
// Migrated from the legacy Container/SelectList/DynamicBorder custom renderer
// (removed with the old pi-tui) plus the @estebanforge/pi-tui-dialogs kit to
// the native `ctx.ui.select()` dialog (omp 19.2.1+). Read-only on purpose:
// picking a file opens it with the OS default handler; the caller loop
// re-lists on rescan. esc closes.

import type { ExtensionUIContext } from "@oh-my-pi/pi-coding-agent";
import type { SelectItem } from "./compat/tui.js";
import type { AgyArtifact } from "./artifacts.js";

export type ArtifactsBrowserAction =
	| { type: "open"; artifact: AgyArtifact }
	| { type: "rescan" }
	| { type: "close" };

function humanBytes(n: number): string {
	if (n < 1024) return `${n}B`;
	if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)}KB`;
	return `${(n / (1024 * 1024)).toFixed(1)}MB`;
}

export function artifactItems(artifacts: AgyArtifact[]): SelectItem[] {
	return artifacts.map((a, i) => {
		const when = new Date(a.modifiedMs);
		const stamp = `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, "0")}-${String(when.getDate()).padStart(2, "0")} ${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}`;
		return {
			value: String(i),
			label: a.name,
			description: `${a.kind} · ${a.mediaType} · ${humanBytes(a.bytes)} · ${stamp}`,
		};
	});
}

const RESCAN_LABEL = "↻ Rescan list";
const CLOSE_LABEL = "Close";

/** Render the overlay. Resolves with what the user asked for: open (with the
 *  selected artifact), rescan, or close. */
export async function showArtifactsBrowser(
	ctx: ExtensionUIContext,
	artifacts: AgyArtifact[],
): Promise<ArtifactsBrowserAction> {
	const items = artifactItems(artifacts);
	const options = [
		...items.map((item) => ({
			label: typeof item.label === "string" ? item.label : String(item.value ?? ""),
			description: typeof item.description === "string" ? item.description : undefined,
		})),
		{ label: RESCAN_LABEL },
		{ label: CLOSE_LABEL },
	];
	const picked = await ctx.select(
		`Antigravity artifacts (${artifacts.length})\n↑↓ navigate · enter open · esc close`,
		options,
	);
	if (picked === undefined || picked === CLOSE_LABEL) return { type: "close" };
	if (picked === RESCAN_LABEL) return { type: "rescan" };
	const item = items.find((entry) => entry.label === picked);
	if (!item) return { type: "close" };
	const artifact = artifacts[Number(item.value)];
	if (!artifact) return { type: "close" };
	return { type: "open", artifact };
}
