---
name: ui-code-review
description: >-
  Produce a complete code review of a change set as ONE page read in the
  browser, served by a local server so the reader can chat with Claude in it. The
  page reads top to bottom: the overview first (what the change does, scope,
  before/after architecture diagrams, a high-level verdict, advantages,
  disadvantages, risks, cross-cutting concerns, skipped bookkeeping), then every
  semantic change in full, then the bookkeeping diff, so every changed line is on
  the page. Each change shows its briefing, diagrams, surrounding code, and a
  GitHub-style diff with the review findings interleaved in it under the lines
  they cover. The overview, each change, each finding, and each diff line has a
  chat box, and Claude answers in the page. A button on each finding with a
  suggested fix has Claude apply it, and any other request typed in a chat box
  (an edit, a GitHub comment, an approval) comes back as a summary with a Confirm
  button; nothing happens before the reader confirms. The review hunts for AI
  slop, refactor and abstraction opportunities, and dead code, not just bugs. The review itself is
  produced by the run-review-lenses skill, which fans out to a parallel subagent
  per review lens installed in the environment and writes review.json; this skill
  renders that file as the page. It reviews the NET diff (against origin/main by
  default, including uncommitted work when the tree is dirty), reading commits for
  intent while ignoring changes that later commits undid. The page is also written as one HTML file that needs
  no server and fetches nothing; opened from the file, the chat boxes keep notes
  only. Use this whenever the user wants a visual/web/GUI code review,
  a GitHub-like diff walkthrough, a review "in a browser", a review page or
  report they can read and share, or the interactive-code-review content without
  the back-and-forth. The finished page opens in the reader's browser on its own, and the
  skill keeps answering the reader's questions from it until they are done.
  For a turn-by-turn review that posts comments or applies fixes, use
  interactive-code-review instead. A bare "review this code" that says nothing
  about wanting a page belongs to run-review-lenses, not here.
---

# UI Code Review

Review a change set and write the whole thing out as **one HTML page**, then stay
with the reader while they read it.

The review is not done here. `run-review-lenses` produces it — the net-diff
classification, the parallel lens fan-out, the per-change briefing beats — and
writes `review.json`. This skill turns that file into a page: the reader gets the
whole review at once in a browser. A small local server (`scripts/live_server.py`)
serves the page and connects its chat boxes to this session.

`interactive-code-review` reads the same file and walks it turn by turn instead.

## The page

`scripts/render_app.py` bakes `state.json` into one HTML page. One page, read top
to bottom, as in review-together:

- **Overview first** — what the change does, scope, the before/after architecture
  diagrams, the verdict, the advantages / disadvantages / risks, the cross-cutting
  concerns, the folded list of skipped bookkeeping, and a chat box for the whole
  review;
- **Every change below it**, in order, each in full: its briefing, diagrams and
  old-way/new-way pair, the surrounding code, and its diff. The review findings sit
  **inside the diff**, in a row under the last line they cover, with that block of
  lines highlighted. Each finding has its own chat box. A click on a line number
  opens a chat about that line, in place. A chat box ends each change;
- **Bookkeeping last**, with the skipped changes' diff, so every changed line of the
  net diff is on the page. A banner lists any changed line that no section shows;
- a section nav on the left, and in the top bar unified vs. split, ignore
  whitespace, whole file, and whether Claude is listening or thinking.

Because the page is the entire review, everything the reader needs has to be
*in* it. There is no conversation to fill a gap: an unstated caller, a missing
"why", or a finding you meant to explain in chat is simply lost. Write it out.

## What this skill does not do

It acts only on what the reader confirms: Claude summarizes the action first, and the
reader's Confirm button (or **Apply suggested fix**) is the go-ahead. It never
posts, edits, approves, or commits on a chat message alone. It does not walk the reviewer through the changes one at a time. If the user wants any of that,
they want `interactive-code-review`; say so and switch. If they want the findings
alone with no page at all, that is `run-review-lenses` on its own.

Read each resource as you reach the step that needs it:

- `references/page-content.md` — what the overview and each change section must
  say.
- `references/diagrams.md` — when a diagram earns its place, and the specs for the
  before/after diagrams, the old-way/new-way usage pair, and the advantages /
  disadvantages / risks block.
- `references/web-presentation.md` + `scripts/render_app.py` — the `state.json`
  model, the toggles, and how to render.
- `references/live-discussion.md` — the server, the listener loop, and how to
  answer the reader.

## Workflow

### 1. Run the review

Invoke **`run-review-lenses`**. It establishes scope (the net diff against
`origin/main`, extended through uncommitted work when the tree is dirty), walks
the commits for intent, splits semantic changes from bookkeeping, gathers each
change's context, fans out a parallel subagent per installed review lens, and
writes `review.json`. Pass `caller: ui-code-review`, so it stops at the file
instead of printing its own summary. If the user named a PR, branch, or range,
pass that through too. Ask for `full` briefing depth — the page is read by someone
who may never have seen the code, and there is no conversation to fill a gap.

Read that file. It is the whole review:

- `overview.what` / `overview.verdict` and `structural[]` → the overview section;
- `summary` — the counts and the `routine` bookkeeping list → the folded list;
- `changes[]` — the queue in order, each with its `diff`, `briefing`, `context`,
  and `comments` → one section each, in order, below the overview.

The queue is fixed. Every entry gets its own section, including the ones with an
empty `comments` list. Do not add, drop, or reorder.

### 2. Draw what the diff cannot say

Per `references/diagrams.md`, and only where it earns its place:

- **before/after architecture diagrams** in `overview.diagrams` when the change
  moves control or data flow, moves a responsibility between components, or adds
  or collapses a layer — and per change in `changes[].diagrams` when one queue
  item restructures something local. A single-file logic fix, a rename, or a diff
  that already reads clearly gets **no** diagram.
- **the old way vs. the new way** in `changes[].usage` when a call signature, a
  protocol, or an abstraction boundary changed, so the reader sees what they must
  now write.
- **advantages, disadvantages, and risks** in `overview.tradeoffs`, which is
  required, and in `changes[].tradeoffs` for a change with its own bargain.
  Disadvantages are costs accepted permanently; risks are what may go wrong on
  rollout or later. They are different lists.

### 3. Build the state and render the page

Start from `review.json` and **add** to it — it already carries the `overview`
(`what`, `scope_line`, `verdict`), the `summary` with its bookkeeping `routine`
list, and every `changes[]` entry with its `diff`, `briefing` beats, `context`
blocks, and merged `comments[]`. Never rewrite a field it owns.

What this skill adds, per `references/web-presentation.md` and the content
`references/page-content.md` describes:

- `overview.cross_cutting` — the `structural[]` findings as flat display strings,
  one per entry;
- `overview.diagrams` and `overview.tradeoffs` from step 2;
- per change: `collapse` for boilerplate-like segments the page does not fold on its
  own (`references/web-presentation.md`, "Folded boilerplate"); `diagrams`, `usage`,
  and `tradeoffs` from step 2; plus the alternate
  diff renderings the toolbar needs — the whole-file `diff_all`, the
  whitespace-ignored `diff_nows` / `diff_all_nows`, and the old/new file text in
  `files` where they help. The contract's `diff` already holds **only this
  change's hunks**; leave it that way.

```bash
python3 <skill>/scripts/live_server.py serve <workdir>/state.json --dir <workdir>/live --open
```

(Paths are relative to this skill's directory.) Run it in the background. It
serves the page, re-reading `state.json` on each load, prints the URL, and opens
the page in the reader's browser. Always pass `--open`: the page is the review and
the reader is waiting to read it.

For a plain file with no chat, `render_app.py <workdir>/state.json -o
<workdir>/review.html --open` writes the same page without a server.

### 4. Hand over the page and answer the reader

Give the reader the URL and a short headline: the verdict in a sentence or two,
and how many changes are written up against how many bookkeeping edits were
skipped. Do not restate the review in the terminal. Then read
`references/live-discussion.md` and run the listener loop: start
`live_server.py wait` in the background, answer each message with `reply`, start
`wait` again. Stop the server and the listener, by their task ids, when the reader
says they are done.

## Notes

- Keep change `id`s short and stable (`c1`, `c2`, …); the page anchors findings to
  new-file line numbers via those ids, in both directions — a finding jumps to its
  diff line, and the line's marker jumps back to the finding.
- Never hand-author SVG or HTML into a state field. Diagrams are declarative; the
  renderer draws them.
- Never drop a change. `run-review-lenses` already collapsed the bookkeeping into
  `summary.routine`; every entry in `changes[]` gets its own section. A semantic
  change is never omitted for being small, obvious, or free of findings.
- Every text field renders inline markdown only (`` `code` ``, `**bold**`,
  `*italic*`, newlines). Code goes in `context[]`, not in a fenced block.
- `scripts/render_app.py` is stdlib-only; the page is offline-safe (no CDN, no
  fetch) and theme-aware, so it can be copied or attached like any other file.
- Rendering never fails because a browser could not be launched: `--open` reports
  it on stderr and leaves the written page behind.
