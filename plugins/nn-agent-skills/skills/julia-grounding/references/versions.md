# Julia Version Differences: 1.6–1.14

Julia's LTS (Long Term Support) line is **1.10** (released December 2023) and
remains the LTS through this range (1.10.14 is current). The series before 1.14 is
**1.13** (1.13.0 on 2026-09-10; 1.13.5 on 2026-12-10).
**1.14** is the newest series.
New packages should target `julia = "1.10"` for LTS support, or `"1.9"`+ for good
package-extension support; targeting `"1.6"` sacrifices access to many improvements.

---

## Julia 1.6 (LTS until 2024)

Released March 2021. Long-term support release; many packages use it as their minimum.

### Key Changes

**Precompilation improvements:** precompile statements dramatically reduce load times. Packages can declare `precompile(f, (ArgTypes...))` to force compilation at package load.

**`Pkg` workspace improvements:** better handling of `develop`ed packages and local path dependencies.

**`Base.Threads.@spawn` stabilized:** creates a `Task` that runs on any available thread. Before 1.6, threading support was experimental.

```julia
t = Threads.@spawn begin
    compute_something()
end
result = fetch(t)
```

**String interpolation in regex:** `Regex("prefix_$(name)_suffix")` works correctly.

**`isless` for `nothing`:** `nothing` is now `isless` than any non-`nothing` value, enabling `sort` on `Union{T, Nothing}` arrays.

### What 1.6 Lacks

- Package extensions (added in 1.9)
- `@lock` macro (added in 1.7)
- Heap-allocated closures optimization (improved in 1.8)
- Native code caching (added in 1.9)

---

## Julia 1.7

Released November 2021.

### Key Changes

**`@lock` macro:**
```julia
lk = ReentrantLock()
@lock lk begin
    # critical section
end
# equivalent to: lock(lk); try ... finally unlock(lk) end
```

**`Base.@kwdef` (stabilized):** generates a keyword-argument constructor for structs:
```julia
Base.@kwdef struct Options
    verbose::Bool = false
    timeout::Int = 30
    name::String = "default"
end

Options()                          # all defaults
Options(verbose=true, timeout=60)  # keyword args
```

**Threaded garbage collection improvements:** reduced GC pause times in multi-threaded programs.

**`Iterators.flatmap`:**
```julia
Iterators.flatmap(x -> [x, x^2], [1, 2, 3])
# [1, 1, 2, 4, 3, 9]
```

**New random number generators:** `Xoshiro` replaces `MersenneTwister` as the default. Xoshiro is faster and has better statistical properties.

---

## Julia 1.8

Released August 2022.

### Key Changes

**`const` fields in mutable structs:**
```julia
mutable struct Config
    const name::String   # cannot be reassigned after construction
    value::Int           # can be reassigned
end
```

**`@inline` and `@noinline` in more positions:** can now annotate calls, not just definitions:
```julia
result = @inline f(x)    # hint to inline this specific call
```

**`ScopedValues` precursor:** groundwork for dynamic scoping features that arrived in 1.11.

**`StyledStrings` (experimental):** annotated strings with styling metadata.

**Better error messages:** more context for `MethodError`, improved display of type signatures.

**`Tuple` allocation improvements:** small tuples avoid heap allocation more reliably.

---

## Julia 1.9

Released May 2023. Major release for package load times.

### Key Changes

**Package image caching (native code):** compiled native code is cached between sessions. Package load times reduced by 10–100× for packages with significant compilation. This is the single biggest quality-of-life improvement in recent Julia history.

**Package extensions (`weakdeps` / `extdeps`):** optional code activated when specific packages are available:
```toml
# Project.toml
[weakdeps]
DataFrames = "a93c6f00-e57d-5684-b466-afe8fa294f37"

[extensions]
MyPkgDataFramesExt = "DataFrames"
```
Replaces `Requires.jl`. Extension modules live in `ext/`.

**`Codeunits` access:** `codeunits(s)` returns a vector-like view of string bytes without copying.

**`@assume_effects`:** allows annotating functions with semantic assumptions for compiler optimization:
```julia
Base.@assume_effects :pure function f(x::Int)
    x * 2   # compiler can constant-fold calls with literal arguments
end
```

Effects: `:pure`, `:foldable`, `:nothrow`, `:terminates_globally`, `:notaskstate`, `:inaccessiblememonly`, `:consistent`, `:effect_free`.

**`Iterators.cycle` with a count:**
```julia
Iterators.cycle([1, 2, 3], 2)   # [1, 2, 3, 1, 2, 3]
```

---

## Julia 1.10 (Current LTS)

Released December 2023. Current long-term support release.

### Key Changes

**Parallel precompilation:** multiple packages precompile in parallel during `Pkg.instantiate()`. Dramatically reduces first-install time.

**`--project=@.` default behavior stabilized:** running `julia --project=@.` uses the closest `Project.toml` found in the current directory or any parent.

**`Base.Threads.@threads :static` and `:dynamic`:**
```julia
@threads :static for i in 1:n   # static: fixed assignment of iterations to threads
    ...
end

@threads :dynamic for i in 1:n  # dynamic: work-stealing scheduler
    ...
end
```
`:dynamic` is generally better for uneven workloads.

**`LazyString`:**
```julia
@warn lazy"Value is $x"   # string is only constructed if the warning is shown
```
Avoids allocating log message strings when the log level is suppressed.

**`pkgversion(M)`:** returns the version of a module's package:
```julia
pkgversion(MyPackage)   # returns VersionNumber
```

**`eachrsplit`:**
```julia
eachrsplit("a.b.c", "."; limit=2)   # ["a.b", "c"] — split from the right
```

### What 1.10 Lacks

- `ScopedValues` (added in 1.11)
- Memory layout improvements for arrays (added in 1.11)

---

## Julia 1.11

Released October 2024.

### Key Changes

**`ScopedValues.jl` (stdlib):** dynamic scoping via a task-local context. Values propagate into spawned tasks.

```julia
using Base.ScopedValues

const REQUEST_ID = ScopedValue{String}()

with(REQUEST_ID => "req-123") do
    # REQUEST_ID[] is "req-123" here and in any tasks spawned inside
    process_request()
end
# REQUEST_ID[] is not set here
```

**New array memory layout:** more efficient internal representation for arrays, especially for small arrays. Programs allocating many small arrays benefit automatically.

**`public` keyword:** marks names as part of a package's public API without exporting them. `using` does not bring them into scope, but they are not considered internal:
```julia
module MyPkg

export foo          # brought into scope by `using MyPkg`
public bar          # public but not auto-imported; access as MyPkg.bar

function foo() ... end
function bar() ... end
function _internal() ... end

end
```

**`Base.Cartesian.@nif`** and related macro improvements for generated code.

**Improved `show` for types:** type display is more compact and consistent.

---

## Julia 1.12

Released October 2025 — the latest stable series. As a minor release it has **no
breaking changes**: only new features, performance work, and a few marginal,
non-disruptive behavior changes (listed under "Behavior changes" below).

### Key Changes

**Redefinable types:** redefining a `struct` (or other type) in an
already-running session is now allowed. This removes the single biggest reason to
restart Julia while iterating on code; Revise.jl hooks into the mechanism.

**`Fix` type:** `Base.Fix` generalizes `Fix1`/`Fix2` — it fixes any single
positional argument of a function ("fix" as in "set", not "repair"), giving
another way to construct a closure.

**Experimental `--trim`:** builds a system image with statically-unreachable code
removed, producing dramatically smaller binaries and faster startup for programs
with known entry points. Experimental — code relying on full runtime dynamism
may not survive trimming.

**Threading:** Julia now starts one *interactive* thread in addition to one
*worker* thread by default; the main task, the REPL, and the libuv IO loop run in
the interactive threadpool. `Threads.@spawn` accepts a `:samepool` argument, and
a new **wall-time profiler** samples tasks regardless of scheduling state (useful
for IO-bound or contended workloads).

**`@atomic` on array elements:** reference-assignment syntax such as
`@atomic :monotonic v[3] += 4` is now supported.

**Other:** `--task-metrics=yes` for per-task timing, Unicode 16, a
syntax-highlighting standard library, and a `gc_safe` argument to `@ccall`.

### Behavior changes

**`getfield` errors throw `FieldError`:** accessing a nonexistent field now
raises the new `FieldError` type instead of a generic `ErrorException`. Code that
caught `ErrorException` for a missing field must catch `FieldError` on 1.12+.

**Trivial infinite loops are defined:** `while true; end` and similar
side-effect-free infinite loops are **no longer undefined behavior** — they run
forever rather than being open to compiler transformation.

**`gcdx(0, 0)` returns `(0, 0, 0)`**, not the previous `(0, 1, 0)`.

---

## Julia 1.13

Released 2026-09-10. Target these features only when the deployment is known to
run 1.13 or later — check `VERSION` first.

### Key Changes

**`@__FUNCTION__`:** a new macro referring to the innermost enclosing function —
useful for recursion in anonymous functions and for introspection.

**`hash` changes:** the `hash` algorithm and its values changed for several types,
most notably `AbstractString`; `hash(::AbstractString)` is now a zero-copy /
zero-cost implementation over `codeunit`/`iterate`. Never persist or compare hash
values across Julia versions — they are not stable, and 1.13 changed them.

**New library functions:** `nth(itr, n)` (n-th element of any iterable),
`ispositive`/`isnegative` for `Real`, `Iterators.findeach` (a lazy `findall`),
`Base.@acquire` (non-closure `Semaphore` acquire), and `Sys.sysimage_target()`.
`fieldindex` is now exported and `Base.donotdelete` is now public.

**`@doc` return value:** `@doc` now returns the documented expression (a
function or type), not a `Docs.Binding`. Code that relied on the `Docs.Binding`
result breaks.

**`macroexpand` and `macroexpand!`:** both take a `legacyscope` keyword that
controls the legacy scope-resolution pass, which will be disabled by default in
a future version. `macroexpand!` defaults it to `false`. Migrate by passing
`legacyscope=false`; callers using `Meta.unescape`/`Meta.reescape` may need fixes.

**`LazyScopedValue`:** a `ScopedValue` whose default is computed lazily by a
`OncePerProcess` callback. `AbstractScopedValue` is the base type of both.

**Other library additions:** `takestring!(::IOBuffer)`, `chopprefix`/`chopsuffix`
accept an `AbstractChar`, `Base.active_manifest()`, `isoweekdate`/`isoyear`/
`weeksinyear` in `Dates`, and `@test_throws ExceptionType pattern expr`.
`sort(keys(::Dict))` and `sort(values(::Dict))` now collect instead of throwing.

**Deprecated:** `merge(combine::Callable, d::AbstractDict...)`; use `mergewith`.

**Command line:** `--trace-eval` shows expressions evaluated at top level;
`--sysimage-native-code=no` is deprecated. On Apple Silicon `Sys.CPU_THREADS`
now counts all cores, which changes the `--threads=auto` default.

**Unicode 17** support, plus a new arrow-precedence operator (U+1F8B2).

**REPL:** syntax highlighting while typing, automatic closing of brackets and
quotes, and a new fuzzy history search. Bracketed paste works on Windows.

**Introspection:** `@code_typed`, `@which`, `@edit` and the other macros accept
`::Type` in place of a value, as in `@which f(1, ::Float64)`. They also handle
broadcast expressions such as `x .+= f(y)`.

**Test:** `JULIA_TEST_VERBOSE=true` prints test set entry and exit with timing.
`@test` failures show the evaluated arguments of every call. The test set stack
uses `ScopedValue`.

**Smaller changes:** `AbstractSpinLock` with `SpinLock` and the new
`PaddedSpinLock`; `mod(x, -Inf)` returns `x` for finite `x`; `fieldoffset`
accepts a field name; `JULIA_CPU_TARGET` accepts a `sysimage` keyword.

---

## Julia 1.14

Target these features only when the deployment is known to run 1.14 or later,
and check `VERSION` first.

### Language

**Editions:** `compat.julia` or `julia.edition` in `Project.toml` selects the
syntax version that parses the package. Pkg records the edition in the manifest.

**`@label` blocks:** `@label name expr` makes a block that `break name [value]`
exits. `continue name` continues a labeled loop. A plain `break` exits the
innermost loop or `@label` block.

```julia
r = @label found begin
    for x in xs
        pred(x) && break found x
    end
    nothing
end
```

**`typegroup`:** defines mutually recursive structs. The block resolves all of
its types together at the end.

**Wrapping operators:** `+%`, `-%`, `*%` mark arithmetic that is meant to wrap.
They behave like `+`, `-`, `*` today.

**Smaller syntax changes:** a macro call inside parentheses can continue on the
next lines. Primitive types can have a width that is not a multiple of 8 bits;
`sizeof` of a primitive type now rounds up to its alignment (`primitive type Int24 24 end`
has size 4). `bitsizeof(x)` gives the declared width in bits.

### Behavior changes that break code

- `A[I...] = X` throws `DimensionMismatch` for shapes that the old code accepted.
  It also accepts right-hand sides with non-1-based axes.
- `Type{T} <: S` holds only when every type `==` to `T` is an instance of `S`.
  `Type{Int} <: DataType` is `false`. Use `Type{Int} <: Union{DataType,UnionAll}`.
  Dispatch on `Type{Int}` stays more specific than on `DataType`.
- `t.result = v` on a `Task` throws. Use `schedule(t, v)` or `yieldto(t, v)`.
  `fetch(::Task)` now infers a precise type.
- Redefining a constant, a type, or a method during incremental precompilation is
  an error, and the package does not precompile. The usual cause is `include`
  of one file twice.
- `isspace` is `true` for U+2028 and U+2029, so `split`, `strip` and `parse` treat them as space.
- `parse` and `tryparse` for `Float16`, `Float32`, `Float64` are written in Julia.
  `tryparse(Float16, "70000")` is `nothing`, not `Inf16`.
- `uuid5` hashes the raw bytes of the name. Names with a backslash give new UUIDs.
- On Windows, project, manifest and source file names must match the case that the code looks up.
- `base/userimg.jl` is not supported. Use PackageCompiler.jl.
- `--trim` is removed. `Compiler.collect_and_infer_code` and JuliaC.jl replace it.
- Syntax lowering uses JuliaLowering, written in Julia. `JULIA_USE_FLISP_LOWERING=1` restores the old one.
  Optimized IR from `code_typed` can contain `Core.BindingPartition` and the new `Core.*global_partition` calls.
- `Threads.Atomic` `a[] = v` is deprecated. Use `@atomic a[] = v`, `@atomic a[] += 1`, or `Threads.atomic_add!`.
- `Mmap.Anonymous` is deprecated for `Mmap.SharedMemory`.

### Libraries and tools

**New functions:** `tap(f)`, `unsplat(f)`, `eachentry`, `readdir(path, DirEntry)`,
`Base.@cpu_supports`, `Base.SignalCondition`, `kill(pid::Integer, signum)`,
`Base.signal_name`, `StringView`, `@methods` in InteractiveUtils,
`Threads.atomic_fence_heavy` and `atomic_fence_light`, `Base.set_binding_visibility!`.

**`Threads.@threads` on comprehensions:** `@threads [f(i) for i in 1:n]`, including
filtered, typed and multi-dimensional forms. `:static` and `:dynamic` keep element
order, and `:greedy` does not.

**Inference:** a branch such as `if !isnothing(x.field)` narrows the field type
for immutable fields and `const` fields. Non-`const` mutable fields still need a local copy.

**Test:** `context` keyword on `@test`; `broken` and `skip` on `@test_throws`,
`@test_warn` and similar macros; `detect_closure_boxes` finds `Core.Box` from captured variables.

**Pkg:**
- A new SAT-based resolver (Resolver.jl) with detailed conflict reports. `JULIA_PKG_RESOLVER=maxsum` selects the old one.
- `[compat-overrides]` in `Project.toml` replaces all compat constraints on a package for the active project.
- `Pkg.add(from=env)`, `lazy=true`, `Pkg.instantiate(update_on_mismatch=true)`.
- `Pkg.why` prints a tree. `forward=true` prints top-down.
- Pkg keeps comments in `Project.toml`. Manifests get `environment_id`, and the format is `"2.2"`.
- `pkg> precompile --monitor`, `--stop`, `--cancel`, `--noskip`, `--force`.

**Command line and environment:** `-P` is short for `--project`. `--code-coverage` records hit or not
by default, and `--code-coverage-mode=count` restores counts. `JULIA_PRECOMPILE_THREADS` sets the precompile thread budget.

**Other:** `lazy"..."c`; docstrings on `@enum` members; `unix2datetime(...; localtime=true)`;
the `n` format code for nanoseconds in `Dates`; `TOML` can round-trip comments;
Markdown follows CommonMark more closely; Unicode 18.

---

## Version Compatibility Matrix

| Feature | 1.6 | 1.7 | 1.8 | 1.9 | 1.10 | 1.11 | 1.12 | 1.13 | 1.14 |
|---------|-----|-----|-----|-----|------|------|------|------|------|
| `@spawn` (stable) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `@lock` | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `@kwdef` (stable) | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `const` struct fields | — | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Package extensions | — | — | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Native code caching | — | — | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Parallel precompilation | — | — | — | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| `@threads :dynamic` | — | — | — | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| `ScopedValues` | — | — | — | — | — | ✓ | ✓ | ✓ | ✓ |
| `public` keyword | — | — | — | — | — | ✓ | ✓ | ✓ | ✓ |
| Redefinable types | — | — | — | — | — | — | ✓ | ✓ | ✓ |
| `Fix` type | — | — | — | — | — | — | ✓ | ✓ | ✓ |
| `FieldError` | — | — | — | — | — | — | ✓ | ✓ | ✓ |
| `--trim` (experimental) | — | — | — | — | — | — | ✓ | ✓ | — |
| `@__FUNCTION__` | — | — | — | — | — | — | — | ✓ | ✓ |
| `nth`, `ispositive`/`isnegative` | — | — | — | — | — | — | — | ✓ | ✓ |
| `@label` / `break name` | — | — | — | — | — | — | — | — | ✓ |
| `typegroup` | — | — | — | — | — | — | — | — | ✓ |
| `@threads` comprehensions | — | — | — | — | — | — | — | — | ✓ |
| `julia.edition` in Project.toml | — | — | — | — | — | — | — | — | ✓ |
| `[compat-overrides]` | — | — | — | — | — | — | — | — | ✓ |

---

## `[compat]` Bounds Guide

The `[compat]` entry in `Project.toml` uses Julia's semver-like bounds. A single version number means "compatible with this minor series":

| Entry | Meaning |
|-------|---------|
| `julia = "1.6"` | `>= 1.6, < 2` |
| `julia = "1.9"` | `>= 1.9, < 2` (enables package extensions) |
| `julia = "1.10"` | `>= 1.10, < 2` (current LTS) |
| `julia = "1.6, 1.7"` | `>= 1.6, < 1.7` OR `>= 1.7, < 2` (unusual) |

For packages:
| Entry | Meaning |
|-------|---------|
| `DataFrames = "1"` | `>= 1.0, < 2` |
| `DataFrames = "0.21"` | `>= 0.21, < 0.22` |
| `DataFrames = "0.21, 1"` | `>= 0.21, < 0.22` OR `>= 1, < 2` |

**0.x packages:** each minor version is a separate compatibility series. `"0.21"` does not include `0.22`.

---

## Migration Notes

### 1.6 → 1.9

- Replace `Requires.jl` conditional loading with package extensions.
- Add `precompile` workload (`PrecompileTools.jl`) to improve load times further.

### 1.9 → 1.10

- Replace bare `@threads for` with `@threads :dynamic for` for uneven workloads.
- Bump `[compat]` to `"1.10"` to use parallel precompilation.

### 1.10 → 1.11

- Consider `ScopedValues` for request-scoped or task-scoped context (replaces thread-local patterns).
- Add `public` annotations for names that are part of the API but should not be auto-imported.

### 1.11 → 1.12

- Catch `FieldError`, not `ErrorException`, when handling missing-field access.
- Consider `--trim` for deployable binaries, but verify the program tolerates trimming.
- No `[compat]` bump is forced — 1.12 introduces no breaking changes.

### 1.12 → 1.13

- Do not persist or compare `hash` values across the upgrade — hashing, notably for
  `AbstractString`, changed.
- Check code that depends on the return value of `@doc` or calls `macroexpand`
  with `Meta.unescape`/`Meta.reescape`.
- Replace `merge(f, d1, d2)` calls with `mergewith(f, d1, d2)`.
- On Apple Silicon, `--threads=auto` now counts all cores, so the default thread count rises.

### 1.13 → 1.14

- Remove `--trim`. It no longer exists.
- Look for code that sets `task.result`, relies on `Type{T} <: DataType`, or assigns `A[I...] = X` with mismatched shapes.
- Remove duplicate `include` calls and any redefinition of a constant or method in a package.
- Replace `a[] = v` on `Threads.Atomic` with `@atomic a[] = v`.
- Check `uuid5` names, `isspace` assumptions, and `tryparse(Float16, ...)` on out-of-range input.
- Packages that inspect optimized IR need to handle `Core.BindingPartition` forms.
- Set `julia.edition` only when the project requires 1.14 or later.

---

## What an Agent May Safely Infer

- Package extensions require Julia 1.9+; code using `weakdeps` will not load on 1.8 or earlier.
- `const` fields in `mutable struct` require Julia 1.8+.
- Native code caching (fast second load) is a 1.9+ feature.
- `@kwdef` is public API from Julia 1.7+.
- Missing-field access raises `FieldError` (not `ErrorException`) from 1.12+; redefinable types and `Base.Fix` are also 1.12+.
- `@__FUNCTION__`, `nth`, `ispositive`/`isnegative`, `Iterators.findeach`, and `LazyScopedValue` are 1.13+.
- `@label` with `break name`, `typegroup`, `tap`, `unsplat`, `+%`/`-%`/`*%`, `@threads` comprehensions, `[compat-overrides]`, and `julia.edition` are 1.14+.
- The LTS is 1.10. 1.13.5 (2026-12-10) is the latest 1.13 patch release.
- `hash` values are not stable across Julia versions — string hashing changed in 1.13.

## What an Agent Must Not Infer Without Evidence

- That a package's `[compat]` bound reflects the minimum actually required — it may be set conservatively.
- That `Requires.jl` is still the right approach — check Julia version before recommending it.
- That `Base.@kwdef` is available on 1.6 — it exists but was `Base.@kwdef` (not re-exported) and is considered internal before 1.7.
- That `Threads.@threads` comprehensions, `tap(f)`, `@label` with `break name`, `typegroup` mutually-recursive types, or the wrapping operators `+%`/`-%`/`*%` exist in 1.13. These are Julia **1.14** features, not 1.13: do not attribute them to 1.13.
- That 1.14 features are available on 1.13. Check `VERSION` before relying on any feature newer than the project's Julia.
- That `--trim` exists on 1.14. It was removed.

## What Requires Whole-Program Analysis

- Whether raising a package's minimum Julia version breaks downstream dependents.
- Whether a package extension would resolve a load-time dependency conflict.
