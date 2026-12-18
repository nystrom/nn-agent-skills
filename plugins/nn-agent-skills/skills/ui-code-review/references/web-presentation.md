# Web presentation

The page is one stdlib-only script plus a JSON state file:

- `state.json` — the whole review, written once by the skill.
- `scripts/render_app.py` — bakes it into a single self-contained HTML file (all
  CSS/JS inline, no CDN, no fetch, theme-aware). It opens over `file://`.

```bash
python3 <skill>/scripts/render_app.py <workdir>/state.json -o <workdir>/review.html --open
```

`--open` shows the finished page in the reader's default browser (`open`,
`xdg-open`, or the Windows shell, falling back to Python's `webbrowser`). Where no
browser can be launched it says so on stderr and still leaves the file.

The page is one scrolling column with a section nav on the left:

- **Overview** at the top: what it does, scope, the before/after architecture
  diagrams, the verdict, advantages / disadvantages / risks, cross-cutting
  concerns, the folded bookkeeping list, and a chat box for the whole review.
- **Every change**, in queue order, each in full: briefing, diagrams, the
  old-way/new-way pair, tradeoffs, **the diff with the findings interleaved**, the
  surrounding code, and a chat box. A finding with a `line` sits in a row under the
  last line it covers (`end_line`, else `line`); the covered lines are highlighted.
  A finding with no line, or whose line is outside the diff, is listed above the
  diff.
- **Bookkeeping** at the end, when `summary.routine_diff` is set: the skipped
  changes' diff, in full.

Everything is already in the file, so navigation needs no server; only the chat
does.

## The `state.json` model

A superset of the `review.json` contract that `run-review-lenses` writes
(`run-review-lenses/references/review-json.md`). This skill **adds** the fields
below; it never redefines one the contract already owns. Top level:

| field      | type   | purpose                                                     |
| ---------- | ------ | ----------------------------------------------------------- |
| `title`    | string | shown in the top bar and the tab title                      |
| `generated_at` | string | optional stamp shown in the top bar                     |
| `scope`    | string | e.g. `git diff origin/main...HEAD  (12 files, +340 -88)`    |
| `overview` | object | `{ what, scope_line, verdict, cross_cutting: [string], diagrams: [diagram], tradeoffs }` |
| `summary`  | object | `{ files_changed, additions, deletions, routine: [string], routine_diff }` |
| `full_diff` | string | optional: the whole net diff; the page warns about every changed line that no change and no `routine_diff` shows |
| `changes`  | array  | one entry per reviewable idea (below)                        |

Each `changes[]` entry:

| field       | type   | purpose                                                          |
| ----------- | ------ | ---------------------------------------------------------------- |
| `id`        | string | short, stable, unique (`c1`, `c2`, …); anchors findings           |
| `file`      | string | file or comma-listed files, shown under the change title         |
| `title`     | string | the reviewable idea in a few words                               |
| `kind`      | string | optional tag (`logic`, `interface`, …)                           |
| `diff`      | string | **only this change's hunks**, as a unified diff (`@@` headers)     |
| `diff_all`  | string | optional: every hunk in the change's files; enables "Whole file"  |
| `diff_nows` | string | optional: `diff` via `git diff -w`; enables the WS toggle          |
| `diff_all_nows` | string | optional: `diff_all` via `git diff -w`                        |
| `briefing`  | object | `{ what, why, uses, consumes, tested }` — markdown; omit any     |
| `context`   | array  | `{ label, path, code, collapsed }` blocks, rendered foldable      |
| `boilerplate` | bool or string | optional: this whole change is boilerplate (a string is the reason); it starts collapsed |
| `collapse`  | array  | optional `{ line, end_line?, reason? }` new-file ranges to fold as boilerplate |
| `comments`  | array  | merged findings: `{ severity, line, title, body, source, suggested_fix, evidence? }` |
| `diagrams`  | array  | optional before/after box-and-arrow pairs, drawn above the diff |
| `usage`     | array  | optional "the old way vs. the new way" code pairs, drawn above the diff |
| `tradeoffs` | object | optional `{ advantages, disadvantages, risks }` for this change |

`overview.cross_cutting` is this skill's flat-text rendering of the contract's
`structural[]` findings: one string per entry, severity folded into the wording.
The contract keeps `structural[]` (with `source` and `severity`); the page shows
the derived strings.

`overview.diagrams` (the whole-change architecture pair), `overview.tradeoffs`,
and the three per-change fields above are specified in
`references/diagrams.md` — including **when** a diagram is worth drawing. The
renderer draws them from the spec; never put SVG or HTML in a state field.

The overview renders `overview.diagrams` under **Architecture** and
`overview.tradeoffs` under **Advantages, disadvantages, risks**. A change's
`diagrams` and `usage` render in its section above the diff, and its
`tradeoffs` under them.

`severity` uses the shared vocabulary: `blocker`, `high`, `medium`, `low`, `nit`,
`question`, `praise`. `comments[].line` is a **new-file** line number; the page
turns it into a jump button that scrolls to and flashes that diff line, so it must
match a `+`/context line in `diff`. `source` is the review lens that produced the
finding (e.g. `code-review`, `simplify`), shown as provenance. `suggested_fix`
renders under the finding body.

`end_line` (optional, new-file) extends a finding to a segment: every line from
`line` to `end_line` is highlighted, and the marker sits on the first.

Discussion: every change, every finding, and every diff line the reviewer clicks
has a chat box. Served by `scripts/live_server.py`, a message goes to Claude and the
answer returns in the same thread (`references/live-discussion.md`); the top bar
shows whether Claude is listening or thinking. Opened from the `.html` file, the
boxes keep notes in the browser's localStorage. **Copy replies** puts every thread
on the clipboard as markdown in both modes. Nothing is posted to GitHub.

Markdown support in every text field is inline only: `` `code` ``, `**bold**`,
`*italic*`, and newlines. Fenced blocks do not render — put code in `context`.

## Producing the diffs and the file text

`diff` is **this change's hunks only** — not the whole file. Two files often carry
three unrelated changes; showing all of it in every change's pane is what makes a
review unreadable. Run the widened diff over the change's files, then keep only
the hunks that belong to this queue item:

```bash
git diff -U8 <base> -- <files...>       # read this, keep this change's hunks -> diff
git diff -U8 -w <base> -- <files...>    # same selection, whitespace ignored -> diff_nows
```

Copy whole hunks, headers included (`@@ -a,b +c,d @@`) — the renderer numbers
lines from the header, so a trimmed hunk misnumbers everything under it. When one
hunk genuinely holds two changes, give the same hunk to both and let each
briefing say which lines it owns.

The full output of the same commands goes in `diff_all` / `diff_all_nows`, which
is what the **Whole file** toggle shows. Omit them and the toggle disables itself
— as it also does when `diff_all` came out identical to `diff`, since the change
then owns every hunk in the file and there is nothing more to show.

`summary.routine_diff` is the unified diff of every hunk collapsed into
`summary.routine`. Together, the changes' `diff` fields and `routine_diff` must
cover the net diff. Pass the net diff as `full_diff` and the renderer lists any
changed line that falls through, in the page and on stderr. Fix the queue; do not
ignore the warning.

## Moving between chat boxes

**↓ Chat** and **↑ Chat** in the top bar, `Alt+↓` and `Alt+↑` anywhere, and `]` and `[`
outside a text box, jump to the next or previous chat box in page order and focus it.
Boxes in a closed card, a collapsed change, or a folded run are skipped. The nav in the
sidebar scrolls farther sections faster: a jump takes longer for a longer distance, but
sub-linearly, up to 0.6 seconds.

## Closing chat cards

A finding card and a line discussion each have a ✕ at the top right. Closing hides the
card; the line's marker opens it again. Closing never discards what was typed: unsent
text is kept per thread in the browser's localStorage, comes back on reload, and puts
a ring on the marker of a closed card that still holds a draft. A closed card opens by
itself when Claude replies in it.

## Asking Claude to act

Whatever the reader types in a chat box, Claude reads. A question gets an answer. A
request for an action (apply a change, post a GitHub comment, approve the PR) gets a
**proposal**: a summary of exactly what Claude will do, with **Confirm** and **Cancel**
buttons in the thread. Only a confirmation makes Claude act, and it acts on the
summary it wrote, which the server stores. The page cannot change it. Each proposal
answers once.

The live page is served with a script policy that lets only its own script run, so
text from a reviewed diff cannot add a handler.

## Apply suggested fix

With the live server, a finding that has `suggested_fix` shows an **Apply suggested fix**
button. It posts `/accept`; the server builds the request from `state.json`, not from the
browser, and Claude applies the fix (`references/live-discussion.md`). The button reads
"Fix requested" afterwards. Opened from a file, there is no button.

## Folded boilerplate

A run of lines that needs no judgment folds to one row that says how many lines are
hidden, why, and the `+`/`−` counts; a click shows them. The lines stay on the page,
so the net diff is still covered. The renderer folds, by itself:

- every hunk of a generated or lock file (`package-lock.json`, `Cargo.lock`,
  `Manifest.toml`, `*.min.js`, snapshots, `vendor/`, and similar);
- a run of three or more changed import, include, `using`, or `require` lines.

The skill adds to that with `changes[].collapse`: new-file line ranges of boilerplate
the patterns miss, such as a repeated registration table or a mechanical rename
fan-out, each with a short `reason`. Deleted lines directly above a folded line fold
with it. A run with a finding or a discussion on it never folds, and a run of
context lines never folds.

Each change section collapses to its header: title, file, kind, `+`/`−` counts, and
finding badges. A change is tagged **boilerplate** and starts collapsed when
`boilerplate` is set, or when every one of its changed lines would fold. It stays
open when it has a finding or a discussion. The reader's own open or close choice
survives a re-render, and a jump to a finding inside a collapsed change opens it.

## The toggles (all client-side)

The top bar drives every diff on the page with no server round-trip:

- **Unified / Split** — one column with dual gutters, or old|new side-by-side
  (consecutive delete/insert runs are paired; unmatched rows get a hatched blank).
- **Whole file** — swaps each change's hunks for every hunk in its files, where
  `diff_all` differs from `diff`.
- **Ignore whitespace** — swaps in the `_nows` variant of whichever diff is shown.

Every finding that carries a `line` also puts a **marker** on that line in the
diff: a severity-colored chip at the head of the row. Clicking it scrolls to the
finding's row; the finding's own `L<n>` button scrolls back to the line.

The top bar also carries a light/dark toggle; the page otherwise follows the
reader's system theme.
