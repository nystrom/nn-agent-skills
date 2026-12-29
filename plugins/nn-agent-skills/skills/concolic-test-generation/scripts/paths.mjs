// The execution tree: paths the suite takes, and the paths one decision away
// from them.
//
// A path is the ordered sequence of branch decisions a single test makes
// through the module under test. Flipping the k-th decision of a known path,
// keeping the first k-1 unchanged, names a new path that is one step off a
// feasible prefix: the same move a concolic engine makes when it negates the
// last conjunct of a path condition and re-solves. Here an LLM plays the part
// of the solver.
//
// Exhaustive path coverage is infinite once loops are involved, so exploration
// is bounded by depth and by how many times one branch may repeat in a prefix.

/**
 * A decision is `[branchId, arm]`. The last entry of a target prefix can be
 * `[branchId, arm, false]`: the path does anything there except take that arm.
 * This is the wire form of both.
 */
function decisionKey([branchId, arm, taken = true]) {
  return `${branchId}:${taken ? "" : "!"}${arm}`;
}

/** Whether a recorded decision (undefined past the end) is what a prefix wants. */
function satisfies(decision, [branchId, arm, taken = true]) {
  const same = decision?.[0] === branchId && decision[1] === arm;
  return same === taken;
}

function pathKey(decisions) {
  return decisions.map(decisionKey).join(",");
}

export function hasPrefix(decisions, prefix) {
  return prefix.every((wanted, i) => satisfies(decisions[i], wanted));
}

/** How many leading entries of `prefix` a path follows. Picks the nearest seed. */
export function commonPrefixLength(decisions, prefix) {
  let n = 0;
  while (
    n < decisions.length &&
    n < prefix.length &&
    satisfies(decisions[n], prefix[n])
  ) {
    n++;
  }
  return n;
}

/**
 * The one flip at operand `arm` of a short-circuit expression.
 *
 * Istanbul records an operand when it is evaluated, always left to right, so
 * operands are not alternatives: the choice after operand `arm` is whether
 * operand `arm + 1` is evaluated. Decisions recorded inside operand `arm` sit
 * between the two.
 *
 * shortcut: when `arm + 1` was skipped, the target puts it straight after
 * `arm`, which no input reaches if operand `arm` itself branches in the same
 * module; upgrade when a tracer records where an operand ends.
 */
function operandFlip(trace, k) {
  const [branchId, arm] = trace[k];
  const next = arm + 1;
  const after = trace.findIndex((d, i) => i > k && d[0] === branchId);
  return after !== -1 && trace[after][1] === next
    ? [...trace.slice(0, after), [branchId, next, false]]
    : [...trace.slice(0, k + 1), [branchId, next]];
}

/**
 * Every path one flipped decision away from `trace`.
 *
 * `maxVisits` stops treating a branch as a flip point once it has already
 * appeared that many times in the prefix. In a loop that keeps the candidate
 * count proportional to the branches in the module rather than to the iteration
 * count. `maxDepth` is the hard bound on prefix length.
 */
function divergences(trace, branchMap, { maxDepth, maxVisits }) {
  const out = [];
  const limit = Math.min(trace.length, maxDepth);
  for (let k = 0; k < limit; k++) {
    const [branchId, arm] = trace[k];
    const meta = branchMap[branchId];
    if (meta === undefined) continue;

    const prefix = trace.slice(0, k);
    // One evaluation of a short-circuit expression records several operands.
    const isOperand = meta.type === "binary-expr";
    const visits = prefix.filter(
      (d) => d[0] === branchId && (!isOperand || d[1] === arm)
    ).length;
    if (visits >= maxVisits) continue;

    if (isOperand) {
      const target = operandFlip(trace, k);
      if (arm + 1 < meta.locations.length && target.length <= maxDepth) {
        out.push({
          prefix: target,
          branchId,
          arm: arm + 1,
          depth: target.length - 1,
          loc: meta.loc,
          armLoc: meta.locations[arm + 1],
          type: meta.type,
        });
      }
      continue;
    }

    for (let alt = 0; alt < meta.locations.length; alt++) {
      if (alt === arm) continue;
      out.push({
        prefix: [...prefix, [branchId, alt]],
        branchId,
        arm: alt,
        depth: k,
        loc: meta.loc,
        armLoc: meta.locations[alt],
        type: meta.type,
      });
    }
  }
  return out;
}

/**
 * The frontier: divergences from every known path that no known path already
 * realizes, de-duplicated, shortest first.
 *
 * Shortest-first spreads exploration across the tree instead of driving one
 * deep spine, which matters when each step costs an LLM call rather than a
 * solver query.
 */
export function frontier(traces, branchMap, bounds) {
  const known = traces.map((t) => t.decisions);
  const seen = new Set();
  const out = [];
  for (const trace of known) {
    for (const candidate of divergences(trace, branchMap, bounds)) {
      const key = pathKey(candidate.prefix);
      if (seen.has(key)) continue;
      seen.add(key);
      if (known.some((k) => hasPrefix(k, candidate.prefix))) continue;
      out.push({ ...candidate, key });
    }
  }
  out.sort(
    (a, b) =>
      a.prefix.length - b.prefix.length ||
      a.loc.start.line - b.loc.start.line ||
      a.arm - b.arm
  );
  return out;
}

/**
 * The known test whose path shares the most with `prefix`.
 *
 * Ties break toward the shorter path. At depth 0 every trace shares nothing, so
 * without a tie-break the first test of the first file alphabetically would seed
 * every shallow target; the shortest path is the one doing least besides the
 * decision in question, which makes it the easiest to adapt.
 */
export function nearestTrace(traces, prefix) {
  let best = null;
  let bestShared = 0;
  for (const trace of traces) {
    const shared = commonPrefixLength(trace.decisions, prefix);
    const better =
      best === null ||
      shared > bestShared ||
      (shared === bestShared && trace.decisions.length < best.decisions.length);
    if (better) {
      best = trace;
      bestShared = shared;
    }
  }
  return best === null ? null : { trace: best, shared: bestShared };
}

/** Distinct paths, for reporting. */
export function distinctPaths(traces) {
  return new Set(traces.map((t) => pathKey(t.decisions))).size;
}
