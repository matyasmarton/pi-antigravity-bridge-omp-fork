#!/usr/bin/env python3
"""Port an upstream @estebanforge/pi-antigravity-bridge package dir into
this omp fork. See MIGRATION.md for the manual playbook this script
automates. Every replacement asserts its anchor count: if upstream
changes a section, the script fails loudly instead of half-porting.

Usage: port.py <upstream-package-dir> <fork-root> [omp-version]
"""
import json
import os
import shutil
import sys

UP = sys.argv[1]
ROOT = sys.argv[2]
OMP_VER = sys.argv[3] if len(sys.argv) > 3 else "19.4.11"
FILES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "files")


def fail(msg):
    print(f"PORT FAILED: {msg}", file=sys.stderr)
    sys.exit(1)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, t):
    with open(p, "w", encoding="utf-8") as f:
        f.write(t)


def sub(text, old, new, count, where):
    n = text.count(old)
    if n != count:
        fail(f"{where}: expected {count} occurrence(s), found {n} of:\n{old[:200]}")
    return text.replace(old, new)


def sync_dir(src, dst, keep_prefix=None):
    """Copy src over dst; delete dst files absent from src (except keep_prefix)."""
    for dirpath, dirnames, filenames in os.walk(dst):
        rel = os.path.relpath(dirpath, dst)
        src_dir = os.path.join(src, rel) if rel != "." else src
        for fn in filenames:
            relp = fn if rel == "." else os.path.join(rel, fn)
            if keep_prefix and relp.startswith(keep_prefix):
                continue
            if not os.path.exists(os.path.join(src_dir, fn)):
                os.remove(os.path.join(dirpath, fn))
    shutil.copytree(src, dst, dirs_exist_ok=True)


# ---------------------------------------------------------------- copy
sync_dir(os.path.join(UP, "src"), os.path.join(ROOT, "src"), keep_prefix="compat/")
sync_dir(os.path.join(UP, "extensions"), os.path.join(ROOT, "extensions"))
for fn in ("README.md", "CHANGELOG.md"):
    shutil.copy(os.path.join(UP, fn), os.path.join(ROOT, fn))

# ---------------------------------------------------------- scope remap
REMAP = [
    ("@earendil-works/pi-coding-agent", "@oh-my-pi/pi-coding-agent"),
    ("@earendil-works/pi-ai", "@oh-my-pi/pi-ai"),
    ("@earendil-works/pi-tui", "@oh-my-pi/pi-tui"),
    ("@mariozechner/pi-coding-agent", "@oh-my-pi/pi-coding-agent"),
    ("@mariozechner/pi-ai", "@oh-my-pi/pi-ai"),
    ("@mariozechner/pi-tui", "@oh-my-pi/pi-tui"),
]
for base in ("src", "extensions"):
    for dirpath, _, filenames in os.walk(os.path.join(ROOT, base)):
        if "compat" in os.path.relpath(dirpath, ROOT).split(os.sep):
            continue
        for fn in filenames:
            if not fn.endswith(".ts"):
                continue
            p = os.path.join(dirpath, fn)
            t = read(p)
            for a, b in REMAP:
                t = t.replace(a, b)
            write(p, t)

TS = os.path.join(ROOT, "src")


def xform(rel, fn):
    p = os.path.join(TS, rel)
    write(p, fn(read(p)))


# ------------------------------------------- hoist switch-local helpers
# Upstream declares callIdArg/acpFileArg/acpQueryArg between the case clauses
# of consumeActivity's switch. Bun/JSC leaves block-scoped function
# declarations inside a switch in TDZ until their declaration is evaluated,
# so jumping straight to a later case throws ReferenceError ("Cannot access
# 'acpQueryArg' before initialization") and kills the session. Hoist them to
# module scope beside ACP_READ_TOOLS.
HELPERS = '''/** Bridge callId arg of an MCP tool call (bridge_poll_result requires it). */
function callIdArg(args: Record<string, unknown>): string | undefined {
\tconst v = args.callId;
\treturn typeof v === "string" && v.length > 0 ? v : undefined;
}

/** File-path argument of an ACP tool call (observed: `file_path` on edits,
 *  `AbsolutePath` on view_file). Returns undefined when no path-like arg
 *  exists. */
function acpFileArg(args: Record<string, unknown>): string | undefined {
\tfor (const [k, v] of Object.entries(args)) {
\t\tif (typeof v === "string" && v.trim() && /file|path/i.test(k)) return v;
\t}
\treturn undefined;
}

/** Search-target argument of an ACP search call (observed: grep_search's
 *  `pattern`, search-family `query`). Returns undefined for other calls. */
function acpQueryArg(args: Record<string, unknown>): string | undefined {
\tfor (const [k, v] of Object.entries(args)) {
\t\tif (typeof v === "string" && v.trim() && /query|pattern/i.test(k)) return v;
\t}
\treturn undefined;
}

'''


def hoist_switch_helpers(t):
    t = sub(t, '\t\t\treturn "continue";\n' + HELPERS + '\t\tcase "tool_done": {',
            '\t\t\treturn "continue";\n\t\tcase "tool_done": {', 1, "provider switch helpers")
    t = sub(t, 'const ACP_READ_TOOLS = new Set(["read_file", "view_file"]);\n\nexport function consumeActivity(',
            'const ACP_READ_TOOLS = new Set(["read_file", "view_file"]);\n\n' + HELPERS + 'export function consumeActivity(',
            1, "provider helpers hoist")
    return t


xform("provider.ts", hoist_switch_helpers)


# ------------------------------------------------------------- ask-tool
def ask_tool(t):
    t = sub(
        t,
        'import { buildSessionContext } from "@oh-my-pi/pi-coding-agent";\n'
        'import { Text } from "@oh-my-pi/pi-tui";\n'
        'import { contentText, type ThinkingLevel } from "@oh-my-pi/pi-ai";',
        'import { contentText, type ThinkingLevel } from "@oh-my-pi/pi-ai";\n'
        'import { text as textRow } from "./compat/tui.js";\n'
        'import { buildSessionContext } from "./compat/host-fns.js";',
        1, "ask-tool imports")
    t = sub(t, "new Text(", "textRow(", 3, "ask-tool Text sites")
    t = sub(t, "textRow(text, 0, 0)", "textRow(text)", 2, "ask-tool Text args 1")
    t = sub(t, 'theme.fg("muted", status), 0, 0)', 'theme.fg("muted", status))', 1, "ask-tool Text args 2")
    return t


xform("ask-tool.ts", ask_tool)


# ------------------------------------------------------------ diff-render
xform("diff-render.ts", lambda t: sub(
    t,
    'import { generateDiffString } from "@oh-my-pi/pi-coding-agent";',
    'import { generateDiffString } from "./compat/diff-string.js";',
    1, "diff-render import"))


# ---------------------------------------------------------- patch-cleanup
xform("patch-cleanup.ts", lambda t: sub(
    t,
    'const PACKAGE_NAME = "@oh-my-pi/pi-coding-agent";',
    'const PACKAGE_NAME = "@earendil-works/pi-coding-agent";',
    1, "patch-cleanup PACKAGE_NAME"))


# ---------------------------------------------- whole-file UI templates
for fn in ("artifacts-ui.ts", "tasks-ui.ts"):
    shutil.copy(os.path.join(FILES, fn), os.path.join(TS, fn))


# ---------------------------------------------------------- engine-picker
ENGINE_CHOICE_IFACE = """/** One engine option. Local shape (replaces the dialog kit's ChoiceOption). */
export interface EngineChoiceOption {
\tvalue: string;
\tlabel: string;
\tdescription?: string;
}

"""
ENGINE_SETTINGS_IFACE = """export interface EngineSettingsRow {
\tid: string;
\tlabel: string;
\tdescription: string;
\tcurrentValue: Engine;
}

"""

SHOW_ENGINE_PICKER_NEW = """export async function showEnginePicker(ctx: ExtensionUIContext): Promise<Engine | undefined> {
\tconst picked = await ctx.select(
\t\t`Antigravity Bridge: choose your engine\\n${ENGINE_PICKER_INTRO}`,
\t\tENGINE_PICKER_ITEMS.map((item) => ({ label: item.label, description: item.description })),
\t);
\tif (picked === undefined) return undefined;
\tconst item = ENGINE_PICKER_ITEMS.find((entry) => entry.label === picked);
\tif (!item) return undefined;
\treturn toEngine(item.value);
}"""

SHOW_ENGINE_PICKER_OLD = """export async function showEnginePicker(ctx: ExtensionUIContext): Promise<Engine | undefined> {
\tconst picked = await dialogChoice(asDialogContext(ctx), "Antigravity Bridge: choose your engine", {
\t\tdescription: ENGINE_PICKER_INTRO,
\t\toptions: ENGINE_PICKER_ITEMS,
\t\tfooter: "↑↓ navigate · enter select · esc decide later",
\t});
\treturn picked === undefined ? undefined : toEngine(picked);
}"""

SHOW_WARNING_NEW = """export async function showStreamJsonWarning(ctx: ExtensionUIContext): Promise<"acp" | "keep" | undefined> {
\tconst picked = await ctx.select(
\t\t`Antigravity Bridge: stream-json engine warning\\n${STREAM_JSON_WARNING_INTRO}`,
\t\tSHOW_STREAM_JSON_WARNING_ITEMS.map((item) => ({ label: item.label, description: item.description })),
\t);
\tif (picked === undefined) return undefined;
\treturn picked === "Keep stream-json" ? "keep" : "acp";
}"""

SHOW_WARNING_OLD = """export async function showStreamJsonWarning(ctx: ExtensionUIContext): Promise<"acp" | "keep" | undefined> {
\tconst picked = await dialogChoice(asDialogContext(ctx), "Antigravity Bridge: stream-json engine warning", {
\t\tdescription: STREAM_JSON_WARNING_INTRO,
\t\toptions: SHOW_STREAM_JSON_WARNING_ITEMS,
\t\tfooter: "↑↓ navigate · enter select · esc decide later",
\t});
\tif (picked === undefined) return undefined;
\treturn picked === "keep" ? "keep" : "acp";
}"""

AS_DIALOG_CTX = """/** The kit's DialogContext wants the whole extension context, but both picker
 *  call sites hold only the ui object and are TUI-gated (ctx.mode === "tui")
 *  before they run. Wrap instead of threading two different ctx shapes. The
 *  cast is the pi-custom-options vs unknown-options signature gap; custom and
 *  notify exist at runtime on ExtensionUIContext. */
function asDialogContext(ui: ExtensionUIContext): DialogContext {
\treturn { hasUI: true, mode: "tui", ui: ui as unknown as DialogContext["ui"] };
}

"""


def engine_picker(t):
    t = sub(
        t,
        "// UI: the shared framed choice modal from @estebanforge/pi-tui-dialogs\n"
        "// (dialogChoice): one decision statement, a closed option list, esc cancels.",
        "// UI: the native ctx.ui.select() dialog (omp 19.4.11+; replaces the\n"
        "// @estebanforge/pi-tui-dialogs choice modal): one decision statement, a\n"
        "// closed option list, esc cancels.",
        1, "engine-picker header")
    t = sub(t, 'import { dialogChoice, type ChoiceOption, type DialogContext, type DialogRow } from "@estebanforge/pi-tui-dialogs";\n', "", 1, "engine-picker dialogs import")
    t = sub(t, "export const ENGINE_PICKER_ITEMS: ChoiceOption[]",
            ENGINE_CHOICE_IFACE + "export const ENGINE_PICKER_ITEMS: EngineChoiceOption[]",
            1, "engine-picker items type")
    t = sub(t, "export const SHOW_STREAM_JSON_WARNING_ITEMS: ChoiceOption[]",
            "export const SHOW_STREAM_JSON_WARNING_ITEMS: EngineChoiceOption[]",
            1, "engine-picker warning items type")
    t = sub(t, "export function engineSettingsRow(engine: Engine): DialogRow {",
            ENGINE_SETTINGS_IFACE + "export function engineSettingsRow(engine: Engine): EngineSettingsRow {",
            1, "engine-picker settings row type")
    t = sub(t, SHOW_ENGINE_PICKER_OLD, SHOW_ENGINE_PICKER_NEW, 1, "engine-picker showEnginePicker")
    t = sub(t, SHOW_WARNING_OLD, SHOW_WARNING_NEW, 1, "engine-picker showStreamJsonWarning")
    t = sub(t, AS_DIALOG_CTX, "", 1, "engine-picker asDialogContext")
    # comment above showEnginePicker mentions the kit; update wording
    t = t.replace("/** Render the choice modal via the shared dialog kit.",
                  "/** Render the choice modal via the native select dialog.")
    t = sub(t,
            "/** /agy settings row that opens the engine picker. Deliberately value-less:\n"
            " *  DialogMenu cycles rows that carry `values`, but resolves the menu with the\n"
            " *  row id on Enter for rows without — the caller then closes settings and",
            "/** /agy settings row that opens the engine picker. The select-driven\n"
            " *  settings loop shows it as an action row; picking it closes settings and",
            1, "engine-picker settings row comment")
    return t


xform("engine-picker.ts", engine_picker)


# -------------------------------------------------------- extensions/index
HELPERS = """
\tlet openEngineAfterSave = false;

\tconst currentOf = (id: string, fallback: string): string => {
\t\tswitch (id) {
\t\t\tcase "mode":
\t\t\t\treturn pending.mode ?? fallback;
\t\t\tcase "readonly":
\t\t\t\treturn pending.readOnly !== undefined ? (pending.readOnly ? "on" : "off") : fallback;
\t\t\tcase "permissions":
\t\t\t\treturn pending.skipPermissions !== undefined
\t\t\t\t\t? pending.skipPermissions
\t\t\t\t\t\t? "auto-approved"
\t\t\t\t\t\t: "prompt"
\t\t\t\t\t: fallback;
\t\t\tcase "ask":
\t\t\t\treturn pending.askTool !== undefined ? (pending.askTool ? "on" : "off") : fallback;
\t\t\tcase "web":
\t\t\t\treturn pending.webTools !== undefined ? (pending.webTools ? "on" : "off") : fallback;
\t\t\tcase "model":
\t\t\t\treturn pending.defaultModel ?? fallback;
\t\t\tcase "thinking":
\t\t\t\treturn pending.defaultThinking ?? fallback;
\t\t\tcase "bridge":
\t\t\t\treturn pending.bridgeTools ?? fallback;
\t\t\tcase "turn-cap":
\t\t\t\treturn pending.turnTimeoutMin !== undefined ? String(pending.turnTimeoutMin) : fallback;
\t\t\tcase "digest":
\t\t\t\treturn pending.digest !== undefined ? (pending.digest ? "on" : "off") : fallback;
\t\t\tcase "system-prompt":
\t\t\t\treturn pending.systemPrompt !== undefined ? (pending.systemPrompt ? "on" : "off") : fallback;
\t\t\tcase "acp-session-timeout":
\t\t\t\treturn pending.acp?.sessionTimeoutMs !== undefined
\t\t\t\t\t? String(pending.acp.sessionTimeoutMs)
\t\t\t\t\t: fallback;
\t\t\tcase "acp-session-retry":
\t\t\t\treturn pending.acp?.sessionRetryOnTimeout !== undefined
\t\t\t\t\t? pending.acp.sessionRetryOnTimeout
\t\t\t\t\t\t? "on"
\t\t\t\t\t\t: "off"
\t\t\t\t\t: fallback;
\t\t\tdefault:
\t\t\t\treturn fallback;
\t\t}
\t};

\tconst applyValue = (id: string, newValue: string): void => {
\t\tif (id === "mode") {
\t\t\tpending.mode = newValue as AgyMode;
\t\t} else if (id === "readonly") {
\t\t\tpending.readOnly = newValue === "on";
\t\t} else if (id === "permissions") {
\t\t\tpending.skipPermissions = newValue === "auto-approved";
\t\t} else if (id === "model") {
\t\t\tpending.defaultModel = newValue;
\t\t} else if (id === "thinking") {
\t\t\tpending.defaultThinking = newValue as ThinkingTier;
\t\t} else if (id === "ask") {
\t\t\tpending.askTool = newValue === "on";
\t\t} else if (id === "web") {
\t\t\tpending.webTools = newValue === "on";
\t\t} else if (id === "bridge") {
\t\t\tpending.bridgeTools = newValue as BridgeTools;
\t\t} else if (id === "turn-cap") {
\t\t\tpending.turnTimeoutMin = Number(newValue);
\t\t} else if (id === "digest") {
\t\t\tpending.digest = newValue === "on";
\t\t} else if (id === "system-prompt") {
\t\t\tpending.systemPrompt = newValue === "on";
\t\t} else if (id === "acp-session-timeout") {
\t\t\tpending.acp = {
\t\t\t\t...pending.acp,
\t\t\t\tsessionTimeoutMs: Number(newValue),
\t\t\t};
\t\t} else if (id === "acp-session-retry") {
\t\t\tpending.acp = {
\t\t\t\t...pending.acp,
\t\t\t\tsessionRetryOnTimeout: newValue === "on",
\t\t\t};
\t\t}
\t};

\tconst engineRow = engineSettingsRow(config.engine);
"""

SELECT_LOOP = """\tconst DONE_LABEL = "✓ Done (save)";
\tfor (;;) {
\t\tconst options = [
\t\t\t...rows.map((row) => ({
\t\t\t\tlabel: `${row.label} — ${currentOf(row.id, row.currentValue)}`,
\t\t\t\tdescription: row.description,
\t\t\t})),
\t\t\t{ label: DONE_LABEL, description: "Save pending changes and close" },
\t\t];
\t\tconst picked = await ui.select(
\t\t\t`Antigravity provider\\nConfig file: ${configPath()} — changes save on Done`,
\t\t\toptions,
\t\t);
\t\tif (picked === undefined || picked === DONE_LABEL) break;
\t\tconst row = rows[options.findIndex((option) => option.label === picked)];
\t\tif (!row) break;
\t\tif (row.id === ENGINE_SETTINGS_ROW_ID) {
\t\t\t// Value-less action row: close settings and open the engine picker
\t\t\t// modal (pending edits save first, as before).
\t\t\topenEngineAfterSave = true;
\t\t\tbreak;
\t\t}
\t\tconst next = await ui.select(
\t\t\t`${row.label} (now ${currentOf(row.id, row.currentValue)})\\n${row.description}`,
\t\t\trow.values,
\t\t);
\t\tif (next === undefined) continue;
\t\tapplyValue(row.id, next);
\t}
"""


def extensions_index(t):
    t = sub(t, 'import { Text } from "@oh-my-pi/pi-tui";\n', "", 1, "index Text import")
    t = sub(t, 'import { DIALOG_OPTIONS, DialogMenu, dialogBlocked, type DialogRow } from "@estebanforge/pi-tui-dialogs";\n', "", 1, "index dialogs import")
    t = sub(t, '} from "@oh-my-pi/pi-coding-agent";\n',
            '} from "@oh-my-pi/pi-coding-agent";\nimport { text } from "../src/compat/tui.js";\n',
            1, "index compat import anchor")
    t = sub(t, "registerEntryRenderer", "registerMessageRenderer", 2, "index renderers")
    t = sub(t, "(entry, { expanded }", "(message, { expanded }", 2, "index renderer params")
    t = sub(t, "const event = entry.data;", "const event = message.details;", 1, "index event data")
    t = sub(t, "const run = entry.data;", "const run = message.details;", 1, "index run data")
    t = sub(t, 'return new Text(lines.join("\\n"), 0, 0);', 'return text(lines.join("\\n"));', 2, "index Text sites")
    t = sub(t, 'event.reason === "startup" && ', "", 1, "index startup gate")
    # PickerRow interface before openAgyPicker
    t = sub(t, "async function openAgyPicker(",
            """/** One settings row for the select-loop picker (omp port: replaces the
 *  DialogMenu/DialogRow kit types). */
interface PickerRow {
\tid: string;
\tlabel: string;
\tdescription: string;
\tcurrentValue: string;
\tvalues: string[];
}

async function openAgyPicker(""",
            1, "index PickerRow insert")
    t = sub(t, "\tconst pending: PendingConfig = {};",
            "\tconst pending: PendingConfig = {};" + HELPERS,
            1, "index picker helpers")
    t = sub(t,
            "\tconst rows: DialogRow[] = [\n"
            "\t\t// Value-less action row: DialogMenu resolves the menu with this id on\n"
            "\t\t// Enter (see runEngineModal below); every other row cycles in place.\n"
            "\t\tengineSettingsRow(config.engine),",
            "\tconst rows: PickerRow[] = [\n"
            "\t\t// Value-less action row: picking it closes settings (saving pending\n"
            "\t\t// edits first) and opens the engine picker (see runEngineModal).\n"
            "\t\t{\n"
            "\t\t\tid: engineRow.id,\n"
            "\t\t\tlabel: engineRow.label,\n"
            "\t\t\tdescription: engineRow.description,\n"
            "\t\t\tcurrentValue: engineRow.currentValue,\n"
            "\t\t\tvalues: [],\n"
            "\t\t},",
            1, "index rows head")
    # DialogMenu block: span from ui.custom to its closing options line
    start_marker = "\tconst resolved = await ui.custom<string | undefined>("
    end_marker = '\t\t{ ...DIALOG_OPTIONS, blocked: dialogBlocked("Antigravity provider") },\n\t);\n'
    if t.count(start_marker) != 1 or t.count(end_marker) != 1:
        fail("index DialogMenu span markers not found exactly once")
    i = t.index(start_marker)
    j = t.index(end_marker) + len(end_marker)
    t = t[:i] + SELECT_LOOP + t[j:]
    t = sub(t, "resolved === ENGINE_SETTINGS_ROW_ID", "openEngineAfterSave", 2, "index resolved sites")
    t = sub(t, "\tconst engineRow = engineSettingsRow(config.engine);\n\n\n",
            "\tconst engineRow = engineSettingsRow(config.engine);\n",
            1, "index engineRow blank lines")
    return t


p = os.path.join(ROOT, "extensions", "index.ts")
write(p, extensions_index(read(p)))


# ------------------------------------------------------------ package.json
up_pkg = json.loads(read(os.path.join(UP, "package.json")))
ver = up_pkg["version"]
pkg = {
    "name": "pi-antigravity-bridge-omp-fork",
    "version": f"{ver}-fork.1",
    "description": f"Gemini provider for Pi via the Antigravity ACP server or stream-json agy CLI. Local durable fork of @estebanforge/pi-antigravity-bridge@{ver} migrated to reactive @oh-my-pi/* (omp {OMP_VER}+).",
    "keywords": up_pkg.get("keywords", []),
    "license": up_pkg.get("license", "MIT"),
    "author": up_pkg.get("author", "EstebanForge"),
    "repository": {
        "type": "git",
        "url": "git+https://github.com/matyasmarton/pi-antigravity-bridge-omp-fork.git",
    },
    "type": "module",
    "private": True,
    "files": ["extensions", "src", "README.md", "CHANGELOG.md", "LICENSE", "MIGRATION.md"],
    "pi": {"extensions": ["./extensions"]},
    "peerDependencies": {
        "@oh-my-pi/pi-ai": f">={OMP_VER}",
        "@oh-my-pi/pi-coding-agent": f">={OMP_VER}",
        "@oh-my-pi/pi-tui": f">={OMP_VER}",
    },
    "dependencies": {
        "@estebanforge/pi-ask-shared": "^0.1.7",
        "@modelcontextprotocol/sdk": "^1.31.0",
        "diff": "8.0.4",
        "get-east-asian-width": "^1.7.0",
    },
    "devDependencies": {
        "@oh-my-pi/pi-ai": OMP_VER,
        "@oh-my-pi/pi-coding-agent": OMP_VER,
        "@oh-my-pi/pi-tui": OMP_VER,
        "@types/node": "^25.5.0",
        "typebox": "^1.3.27",
        "typescript": "^6.0.0",
    },
    "scripts": {
        "build": 'node -e "require(\'fs\').rmSync(\'dist\',{recursive:true,force:true})" && tsc',
        "typecheck": "tsc --noEmit",
    },
}
write(os.path.join(ROOT, "package.json"), json.dumps(pkg, indent=2) + "\n")

# ---------------------------------------------------------------- guards
BAD = ['from "@estebanforge/pi-tui-dialogs"', 'from "@earendil-works', 'from "@mariozechner']
for base in ("src", "extensions"):
    for dirpath, _, filenames in os.walk(os.path.join(ROOT, base)):
        if "compat" in os.path.relpath(dirpath, ROOT).split(os.sep):
            continue
        for fn in filenames:
            if not fn.endswith(".ts"):
                continue
            t = read(os.path.join(dirpath, fn))
            for bad in BAD:
                if bad in t:
                    fail(f"guard: {bad} still present in {os.path.join(dirpath, fn)}")
            if "registerEntryRenderer" in t:
                fail(f"guard: registerEntryRenderer still present in {os.path.join(dirpath, fn)}")
prov_p = os.path.join(ROOT, "src", "provider.ts")
prov = read(prov_p)
if prov.index("function acpQueryArg(") > prov.index("export function consumeActivity("):
    fail("guard: switch helpers not hoisted above consumeActivity in src/provider.ts")

print(f"port ok: upstream {ver} -> {pkg['version']}")
