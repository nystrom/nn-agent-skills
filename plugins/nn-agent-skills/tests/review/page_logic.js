// Checks page functions that need no browser: they run in a VM with a stub
// document. Usage: node page_logic.js <page.html>
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const page = fs.readFileSync(process.argv[2], "utf8");
const script = page.slice(page.lastIndexOf("<script>") + "<script>".length, page.lastIndexOf("</script>"));
// Definitions only: the statements from the theme toggle on draw the page.
const source = script.slice(0, script.indexOf("// theme toggle"));

const context = vm.createContext({});
vm.runInContext(`${source}\nthis.api = { esc, parseDiff, jumpToLine, view };`, context);
const { esc, parseDiff, jumpToLine, view } = context.api;
const plain = (value) => JSON.parse(JSON.stringify(value));

const diff = [
  "diff --git a/q.sql b/q.sql", "index 1..2 100644", "--- a/q.sql", "+++ b/q.sql",
  "@@ -10,3 +10,3 @@", " keep", "--- old comment", "-gone", "+++ x", "+new",
  "diff --git a/r.sql b/r.sql", "--- a/r.sql", "+++ b/r.sql", "@@ -1 +1 @@", "-a", "+b",
].join("\n");
const files = plain(parseDiff(diff));
assert.deepEqual(files.map((f) => f.name), ["q.sql", "r.sql"]);
assert.deepEqual(files[0].hunks[0].lines.map((l) => [l.type, l.old, l.new, l.text]), [
  ["ctx", 10, 10, "keep"], ["del", 11, null, "-- old comment"], ["del", 12, null, "gone"],
  ["add", null, 11, "++ x"], ["add", null, 12, "new"],
]);

assert.equal(esc(`"a" 'b' <c> &`), "&quot;a&quot; &#39;b&#39; &lt;c&gt; &amp;");

// The line exists only when both sides are drawn.
let flashed = false;
const row = { scrollIntoView() { flashed = true; }, classList: { remove() {}, add() {} } };
context.document = { getElementById: () => (view.side === "both" ? row : null) };
vm.runInContext("renderCenter = () => {};", context);
view.side = "old";
jumpToLine({}, "c1-L20");
assert.equal(view.side, "both");
assert.ok(flashed);
