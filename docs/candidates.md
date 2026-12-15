# Feature candidates (T003)

Long-open, popular requests in zed-industries/zed that Zevi could deliver as
patches. Research of 2026-12-15 against Zed v1.32.0: the top 200 open issues
by 👍, all 8572 Feature Requests discussions, maintainer comments on 45
issues and 8 discussions. "D#" is a discussion. Re-check upstream status
before starting any item: things move.

## Recommended order

1. **Save with sudo** — #13259 (154). S/M: `fs`, `project` buffer store,
   `askpass`, `workspace` prompt. No maintainer comment, no PR. Low
   conflict risk; testable with `FakeFs` and a mocked askpass.
2. **Before launch / task dependencies** — #28517, #14777, #8325
   (32 + 25 + 32). M: `task`, `tasks_ui` (our run configuration editor),
   `project` inventory. Extends run configurations; low risk.
3. **Local History** (PyCharm-style) — D#24004, D#23793 (292 + 55). M/L:
   new crate plus a save hook in the buffer store and a diff view.
   Maintainers want it via a future CRDB design; keep the hook minimal so
   the patch can be dropped when upstream lands.
4. **Indentation auto-detection** (+ per-file tab settings) — #4681, #4867
   (140 + 207). S/M: `language`, `editor`, status bar. Medium risk:
   language settings are refactored often.
5. **Test coverage in the gutter** (lcov / cobertura) — D#24002 (88). M:
   new parser crate, `editor` gutter, "Run with coverage" in `tasks_ui`.
   Mostly additive; groundwork for a test explorer (#5242).

Spares: remember project search include/exclude (#17060, #19333; S),
`#region` folding (#12518, D#41167, D#37421, #19957), scratch files
(D#32441), multiple keymap files (#16294), confirm closing a terminal with
a running process (#20051), hungry backspace (#5056), clickable breadcrumbs
(#5272, #9996), type-to-filter (#17547) and file nesting (D#25156) in the
project panel (higher conflict risk), Find All References panel (#5117;
follow the maintainers' plan).

## Wait for upstream

Open upstream PRs exist; a parallel patch would conflict:
git branch merge (#57982, PR #58116), ignore whitespace in diff (PRs
#68086, #67719), Search Everywhere (#15896, PR #66592), `.code-workspace`
(#9459, PR #46225), smooth scrolling (#4355, PR #68190), line-level staging
(#45295).

## Large but in high demand

Test explorer (#5242, 903; after items 2 and 5), flash / easymotion labels
for `/` search (#14801, #4930), jj support (#21538), multiple windows /
tab drag-out (#9662 and others; architectural, too risky for a patch
stack), mouse bindings (#10647), undo tree (#17455).

Out of scope: webview extensions, AI / collaboration server features,
mobile clients.
