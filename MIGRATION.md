# pi-antigravity-bridge omp fork — migration notes

Fork of `@estebanforge/pi-antigravity-bridge@1.23.6` as
`pi-antigravity-bridge-omp-fork@1.23.6-fork.1` (private npm package).
Source of truth: this directory, published to
github.com/matyasmarton/pi-antigravity-bridge-omp-fork and registered in
`~/.omp/plugins/package.json` as a `github:` dependency, so
`omp plugin upgrade pi-antigravity-bridge-omp-fork` pulls the latest
pushed port. Upstream releases are ported automatically by GitHub
Actions (`.github/workflows/port-upstream.yml`).
Only this fork loads on omp: every legacy `@earendil-works/*` /
`@mariozechner/*` / `@estebanforge/pi-tui-dialogs` value import fails
extension validation there.

Port history: 1.16.1-fork.1 (2026-11-28, omp 19.2.1) → 1.23.6-fork.1
(2026-12-17, omp 19.4.11). Re-port playbook: copy upstream
`src/`+`extensions/` over, scope-remap `@earendil-works/*` and
`@mariozechner/*` → `@oh-my-pi/*`, restore `src/compat/`, then redo the
per-file rewrites below. Files unchanged upstream since 1.16.1
(`artifacts-ui.ts`, `tasks-ui.ts`) keep their ported versions verbatim.

Acceptance (run per port): `omp models` lists `antigravity/*` with no
`Failed to load extension` for the bridge (stderr or newest
`~/.omp/logs/omp.*.log`), and a fresh
`omp -p --no-session --model antigravity/gemini-4-neon --thinking high`
replies, with `provider proxy resolved … provider=antigravity` in the log.
Pre-existing unrelated failure: `omp-subagent-plugin` (`croner` missing).

## Per-file changes (beyond scope remap)

| File | Change |
|---|---|
| `package.json` | Renamed `pi-antigravity-bridge-omp-fork@1.23.6-fork.1`, `private: true`. `peerDeps`/`devDeps` `@oh-my-pi/*@19.4.11`. Dropped `@estebanforge/pi-tui-dialogs`; added `diff@8.0.4` + `get-east-asian-width@1.7.0` (vendored-compat deps). Kept `@estebanforge/pi-ask-shared`, `@modelcontextprotocol/sdk`. Repository points at the GitHub fork. |
| `tsconfig.json` | Minimal, `jsxImportSource: @oh-my-pi/pi-tui`, includes `extensions` + `src`. |
| `src/compat/tui.ts`, `src/compat/runtime.ts` | Copied verbatim from `pi-subagents` fork (identical to `rpiv-btw` copies). `rows()`/`text()` render contract, key compat, runtime re-export boundary. |
| `src/compat/host-fns.ts` | Copied verbatim from `rpiv-btw` fork (vendored `buildSessionContext` family). |
| `src/compat/diff-string.ts` | Vendored `generateDiffString` (byte-identical logic to `@earendil-works/pi-coding-agent@1.5.1` `dist/core/tools/edit-diff.js`; `Diff.diffLines` from `diff@8.0.4`). |
| `src/ask-tool.ts` | `Text` → compat `text()` aliased `textRow` (3 renderers; alias required — renderers shadow `text` with a local string variable, the 1.16.1 fork's unaliased import was a latent render-time bug). `buildSessionContext` → `./compat/host-fns.js`; `contentText`/`ThinkingLevel` → `@oh-my-pi/pi-ai`; `ExtensionAPI` type → `@oh-my-pi/pi-coding-agent`. |
| `src/diff-render.ts` | `generateDiffString` → `./compat/diff-string.js`. Only caller-visible change. |
| `src/artifacts-ui.ts` | Rewrote `showArtifactsBrowser` on `ctx.ui.select()`: artifact rows carry `{label, description}`, plus `↻ Rescan list` / `Close` rows mapping to the unchanged `{open, rescan, close}` action union. `DynamicBorder` chrome dropped. Unchanged upstream 1.16.1→1.23.6. |
| `src/tasks-ui.ts` | Same treatment for `showTasksBrowser` (`{rescan, close}`). Liveness warning moved to `ui.notify`. Unchanged upstream 1.16.1→1.23.6. |
| `src/engine-picker.ts` | `dialogChoice` → `ctx.ui.select()` with intro folded into the title. Kit types replaced by local `EngineChoiceOption` / `EngineSettingsRow`. `showEnginePicker(ctx)` signature unchanged. 1.23.6 adds the dormant stream-json consent gate (`showStreamJsonWarning` etc., paused upstream, no call sites); ported to `ctx.select` the same way. |
| `extensions/index.ts` | Dropped `Text` + dialogs-kit imports; `registerEntryRenderer` → `registerMessageRenderer`, `entry.data` → `message.details`, `new Text(...)` → `text(...)`; settings `DialogMenu` overlay → select loop (`openAgyPicker` with local `PickerRow`, `currentOf`/`applyValue` helpers, same rows/values/save/notify semantics, engine row opens the engine modal via `openEngineAfterSave`); dropped `event.reason === "startup"` conjunct. |
| `src/approval-detect.ts`, `src/skills.ts`, `src/config.ts` | Scope remap only (`CONFIG_DIR_NAME`, `getAgentDir` → `@oh-my-pi/pi-coding-agent`). |
| `src/provider.ts`, `src/runtime.ts`, `src/models.ts`, `src/history-*.ts`, `src/approval-gate.ts`, `src/web-tools.ts`, all other new modules | Scope remap only (type-only imports erased at load; new modules `account.ts`, `direct-tools.ts`, `lean-agent.ts`, `prompt-append.ts`, `quota-memo.ts`, `auth-state.ts`, `compaction-preempt.ts`, `native-fileops.ts`, `executor-notice.ts`, `agy-spawn.ts`, `acp/frame-pack.ts` included). |
| `src/patch-cleanup.ts` | Untouched except scope remap NOT applied to the `PACKAGE_NAME = "@earendil-works/pi-coding-agent"` runtime lookup string (unpatching legacy installs; inert on omp). Keep the literal string through future remaps. |

## Uncertain names: probe verdicts (`-e` probe files, loader is authority)

| Name | Verdict | Action |
|---|---|---|
| `generateDiffString` (`pi-coding-agent`) | REJECTED (`Export named 'generateDiffString' not found`) | Vendored faithful copy in `src/compat/diff-string.ts`. Only `generateDiffString` vendored — the sibling edit helpers were never imported. |
| `contentText` (`pi-ai`) | PRESENT | Direct import from `@oh-my-pi/pi-ai`. |
| `CONFIG_DIR_NAME` (`pi-coding-agent`) | PRESENT | Direct import (no local `.pi` const needed). |
| `buildSessionContext` (`pi-coding-agent`) | PRESENT | Still rewired to vendored `src/compat/host-fns.ts` per fork convention (pure, byte-identical). |
| `createAssistantMessageEventStream`, `getCurrentSystemPrompt`, `getCurrentTools` (`pi-ai`) | PRESENT | Direct imports from `@oh-my-pi/pi-ai`. |
| `createBash/Edit/WriteToolDefinition`, `getAgentDir` | PRESENT (probed) | Direct imports from `@oh-my-pi/pi-coding-agent`. |
| upstream pi 1.9 `label` field on models (1.22.1) | UNPROBED on omp 19.4.11 | Passed through by scope remap; registry ignores unknown fields. Verify in picker if labels look wrong. |
| pi 1.x `codemode` / builtin MCP / `tool_search` tools (1.17.2+) | UNPROBED on omp | Bridge catalog guards on tool presence; omp equivalents may simply not appear. No-op if absent. |

## ProviderConfig drift (`pi.registerProvider("antigravity", …)`)

Stays a runtime `registerProvider` call. Object deltas, all in the models
mapping:

- `thinkingLevelMap` does not exist in omp 19.x (`ThinkingLevel` moved
  toward `pi-catalog`/`ThinkingConfig`; registry `ProviderModelConfig`
  takes `thinking?: ThinkingConfig`). The key is still passed through
  (registry reads known fields, ignores the rest) and `reasoning: true`
  is retained, but the effort toggle in the model picker may be inert
  until the mapping is rewritten against the new thinking config.
- `api: "agy-bridge"` custom sentinel + `streamSimple` unchanged: this is
  the documented custom-provider path; `baseUrl`/`apiKey` placeholders
  retained as before (streaming intercepts everything).

## Behavior deltas / degradations

1. `pi.on("model_select", …)` kept (probe: unknown event names are
   registration-safe, never throw) but **dormant**: omp's `ExtensionEvent`
   union has no model event, so the handoff toast never fires. Digest still
   re-delivers context silently.
2. First-run engine picker: `SessionStartEvent` has no `reason`, so the
   `reason === "startup"` conjunct was dropped. The config-file guard
   (`shouldOfferEnginePicker`) still prevents repeats; edge case: a genuine
   first-run session *switch* before any save could show the picker there.
3. Settings free-type values (turn-cap `1-1440`, ACP timeout `1000-300000`)
   were already fixed option lists; unchanged. Arbitrary values still go
   through `config.json` / env, as before.
4. `tsc --noEmit` reports 1.x→19.x type drift (event payloads,
   `ToolDefinition` generics, `renderCall` signatures, `ThinkingLevelMap`).
   None of it affects the loader (no typecheck at load); left as-is for
   minimal diff. `ui.confirm`/`ui.input`/`ui.select`/`ui.notify`/`ui.setStatus`
   all match reference-fork usage.
5. Settings picker interaction differs from upstream's cycling DialogMenu:
   select-loop (pick row → pick value → Done saves). Same rows, values,
   save/notify semantics.

## /model picker smoke list (interactive; not runnable headless)

1. `omp` launches with the fork enabled, zero bridge `Failed to load extension` lines.
2. `/model` lists `antigravity/gemini-*`; selecting one routes turns through
   the bridge (check `/agy doctor` for engine + binary status).
3. `/agy` (no args) opens the settings select loop; change mode, Done saves
   (`Saved: …` notify); engine row opens the engine modal.
4. `/agy engine` with no args opens the engine picker; esc cancels.
5. `/agy artifacts` / `/agy tasks` open the select browsers; rescan row
   re-lists, esc closes, artifact pick opens the file.
6. AskAntigravity tool card renders (no `Text` component) on a delegation call.

## Updating

1. Upstream releases are ported automatically by
   `.github/workflows/port-upstream.yml` (daily schedule): it compares the
   npm latest version against this fork's base version, runs
   `scripts/port/port.py`, reinstalls, smoke-builds, and pushes to `main`.
   If upstream changes a section the script anchors on, it fails loudly
   (red workflow) — re-port manually per the playbook above, fix
   `scripts/port/port.py` anchors, and push.
2. Locally: `omp plugin upgrade pi-antigravity-bridge-omp-fork` pulls the
   latest pushed commit and restarts are picked up on next omp start.
   (Bare `omp update --plugins` / `omp plugin upgrade` only handle
   marketplace plugins; the targeted upgrade is the one that pulls git
   deps — verified 2026-12-17. `scripts/pull-latest.sh` remains as a
   bun-level fallback that force-re-resolves the github dep.)
