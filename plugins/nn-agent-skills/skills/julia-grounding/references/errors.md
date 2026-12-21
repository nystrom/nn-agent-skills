# Messages and exceptions

Search this page for a few plain words of what you see. Quoted names in a message (functions, types, variables) are not in the table, so search the fixed words. The most common come first.

| Seen | Cause | Write |
|---|---|---|
| `MethodError: no method matching f(::String, ::Int64)` with `Closest candidates are` | No method accepts those argument types. The candidates list shows what exists. | Compare the `::T` list with the candidates. Convert an argument (`parse(Int, s)`, `Float64(x)`), or add a method. |
| `MethodError: no method matching +(::String, ::String)` | `+` is not string concatenation. | `a * b`, `string(a, b)`, or `"$a$b"`. |
| `MethodError: no method matching +(::Vector{Int64}, ::Int64)`, same for `-`, `*`, `^`, `<` | Scalar and array operators do not broadcast. | `v .+ 1`, `v .< 3`. A dot applies the operator per element. |
| `MethodError: no method matching length(::Int64)`, `iterate(::Int64)`, `getindex(::Int64, ::Int64)` | A scalar went where a collection goes. A function returned a number and the caller expected a vector. | Check the return type of the callee. Wrap a scalar with `[x]` or `(x,)`. Use `Ref(x)` to broadcast over a scalar. |
| `MethodError: Cannot convert an object of type String to an object of type Int64`; also `Cannot convert an object of type Float64 to an object of type Int64` | A struct field, a typed array element, or a `::T` assignment needs an implicit `convert`. | `parse(Int, s)` for strings. `round(Int, x)` for floats. Or widen the field type. |
| `MethodError: no method matching Foo(::Int64)` for your own struct | The constructor takes different arguments, or a type parameter cannot be inferred. | Check the field count and order. For `struct P{T}`, write `P{Int}(1)` or give the constructor an argument for `T`. |
| `MethodError: f(::Int64, ::Int64) is ambiguous` | Two methods match and neither is more specific. | Add `f(::Int, ::Int)`, the method for the intersection. |
| `MethodError: no method matching f(::Int64; x=1)` | The method does not take that keyword. Keywords do not take part in dispatch. | Add the keyword to the method, or drop it from the call. |
| `MethodError: objects of type Foo are not callable` | A struct was called like a function. | Define `(f::Foo)(args...) = ...`, or call the field: `f.fn(x)`. |
| `UndefVarError: x not defined` (Julia 1.11 and later: `` `x` not defined in `Main` ``) | Typo, a missing `using`, a name not exported, or a variable that is local to a block. | `Module.x` or `using Module: x`. Check for `export`. For a loop variable, assign it before the loop and use `global x` at top level when you assign inside. See `semantics.md`. |
| `UndefVarError` for a variable assigned inside a top-level `for` in a script, but the same code works in the REPL | The REPL uses soft scope. A script uses hard scope: an assignment in a loop makes a new local. | `global x = ...` inside the loop, or put the code in a function. |
| `UndefVarError: x not defined` for a variable that is later assigned in the same function | An assignment later in the function makes `x` local for the whole function body. | Assign before use, or rename. |
| `ERROR: ArgumentError: Package X not found in current path` | The package is not in the active environment. | `] add X` (`using Pkg; Pkg.add("X")`). Check `Pkg.status()` and `Base.active_project()`. |
| `ArgumentError: Package X does not have Y in its dependencies` | A package or script uses `Y` without listing it in its Project.toml. | `Pkg.add("Y")` in that package's environment. |
| `BoundsError: attempt to access 3-element Vector{Int64} at index [0]` (or `[4]`) | Arrays start at 1. `v[0]` always fails. `v[-1]` does not wrap. | `v[1]`, `v[end]`, `v[end-1]`. Use `eachindex(v)` or `for x in v`. For offset indices, `firstindex(v)`. |
| `BoundsError` on a tuple, string, or `Pair` | Same rule. A string is indexed by byte, not by character. | `first(s, n)`, `collect(s)[i]`, or `nextind(s, i)`. |
| `StringIndexError: invalid index [2], valid nearby indices [1]/[3]` | A byte index points into the middle of a multi-byte character. | `eachindex(s)`, `nextind(s, i)`, or `collect(s)`. |
| `KeyError: key "c" not found` | A missing `Dict` key. | `get(d, k, default)`, `get!(d, k, default)`, `haskey(d, k)`. |
| `InexactError: Int64(3.7)` | `Int(x)` converts only exact values. | `round(Int, x)`, `floor(Int, x)`, `ceil(Int, x)`, `trunc(Int, x)`. |
| `InexactError: trunc(Int8, 200)`, `UInt8(-1)` | The value does not fit the narrower or unsigned type. | Use a wider type, or `x % UInt8` to wrap on purpose. |
| `DomainError with -1.0: sqrt was called with a negative real argument` | Real `sqrt`, `log`, `acos` and the like reject values outside their domain. | `sqrt(complex(x))`. Or test the domain first. |
| `DomainError` from `0^-1` or `Int ^ negative Int` | Integer power with a negative exponent is not defined. | `float(x)^n`, or `x^-1.0`. |
| `OverflowError: ... is too big for Int64`, `Int64(2^70)`; also `parse` of a long literal | Only conversions, `parse`, and `Base.checked_*` throw. Plain `+`, `-`, `*` wrap silently. | `big(x)`, `BigInt`, `Int128`. `Base.checked_add(a, b)` to detect overflow. A wrong-looking negative number means a silent wrap. |
| `TypeError: non-boolean (Int64) used in boolean context` | `if` needs a `Bool`. Integers and `nothing` are not truthy. | `if x != 0`, `if !isnothing(x)`, `if !isempty(xs)`. |
| `TypeError: in typeassert, expected Float64, got a value of type Int64` | A `::T` annotation on a local or return value, or `x::T` in code, failed. | Convert before the assert: `Float64(x)`. Remove `::T` on locals unless needed. |
| `ArgumentError: reducing over an empty collection is not allowed` | `minimum`, `maximum` and `reduce` need a nonempty collection or an initial value. | `maximum(xs; init=0)`, `reduce(+, xs; init=0)`. |
| `ArgumentError: collection must be non-empty` from `first`, `last`, `argmax` | The collection is empty. | Test `isempty`. |
| `DimensionMismatch: dimensions must match: a has dims (3,), b has dims (4,)`; `arrays could not be broadcast to a common size` | Shapes differ in `.+`, `*`, `\`, or `hcat`. | Print `size(a)` and `size(b)`. For matrix products, the inner dimensions must match. |
| `DimensionMismatch: matrix A has dimensions (3,4), matrix B has dimensions (3,4)` | `A * B` is the matrix product, not elementwise. | `A .* B` for elementwise. `A' * B` for transpose. |
| `LoadError: ... caused by:` or `Error while loading expression starting at file.jl:10` | `include`, `using` or `import` wraps the inner error. | Read the `caused by` line. The outer error carries no cause. |
| `Precompiling X ... ERROR: Failed to precompile X` | An error in the package or in a dependency during load. | Read the first error under it. Try `] update`, `] resolve`, then `] precompile`. |
| `ERROR: LoadError: Unsatisfiable requirements detected for package X`, `Unsatisfiable requirements ... restricted by compat` | `[compat]` bounds conflict. | `] why X`. Relax a `[compat]` entry or update the conflicting package. |
| `WARNING: replacing module X`, `WARNING: Method definition f(...) overwritten`, `invalid redefinition of constant X` | A second definition in one session. A `const` or a struct cannot change in place before Julia 1.12. | Restart Julia or use `Revise`. Avoid redefining structs interactively. See `versions.md` for 1.12. |
| `ERROR: LoadError: ... Precompiling ... Error: redefinition of constant` or `overwriting method` while a package precompiles (1.14 and later) | Redefining a constant, type, or method during incremental precompilation is an error. A file that is `include`d twice does this. | Include each file once. Use `Base.delete_binding` first only when a redefinition is intended. |
| `DimensionMismatch` from `A[i, :] = x` or `A[I...] = X` that worked before (1.14 and later) | Indexed assignment now checks the shape of `X` against the indexed region. | Make the shapes match, `reshape(X, ...)`, or `A[i, :] .= x` to broadcast. |
| An error from `t.result = v` on a `Task` (1.14 and later) | A task result comes from the task's own code. | `schedule(t, v)` or `yieldto(t, v)` to send a value to a suspended task. |
| `ERROR: syntax: ... "=" is not a valid function argument name`, `unexpected ")"`, `extra token after end of expression` | Syntax error. Common cause: Python or C syntax, `elif`, `&&` without parentheses in a condition, `x++`. | `elseif`, `end` to close blocks, `x += 1`. Julia has no `++` and no `{}` blocks. |
| `UndefKeywordError: keyword argument x not assigned` | A required keyword argument was not passed. | `f(; x=...)`. |
| `UndefRefError: access to undefined reference` | A struct field or array slot was never set (`Vector{String}(undef, n)` holds unset references). | Initialize: `fill("", n)`, or `Vector{String}()` with `push!`. |
| `StackOverflowError` | Unbounded recursion. A method that calls itself with the same types never reaches a base case. | Add a base case. Check that the recursive call hits a different method. |
| `ERROR: type X has no field y`, `FieldError: type X has no field y` (1.12 and later) | A wrong field name, or the object is a different type than expected. | `fieldnames(typeof(x))`, `propertynames(x)`. |
| `ERROR: cannot assign a value to imported variable X.y from module Main` | A name imported with `using` or `import` is read-only in the importer. | `X.y = ...` is also not allowed. Use a `Ref` or a setter function in `X`. |
| `ERROR: setfield!: immutable struct of type X cannot be changed` | Structs are immutable by default. | `mutable struct X`, or create a new value: `X(a, new_b)`. Prefer `Accessors.@set`. |
| `ArgumentError: invalid base 10 digit 'x' in "..."`, `ArgumentError: cannot parse "" as Int64` | `parse` rejects non-numeric text, an empty string, and surrounding junk. | `tryparse(Int, s)` returns `nothing` on failure. |
| `AssertionError: x > 0` | `@assert` failed. Julia never strips `@assert`. | `throw(ArgumentError(...))` for input validation, since `@assert` messages describe bugs. |
| `catch e` receives something that is not an `Exception` | `throw` accepts any value. | `e isa SomeError`. Call `rethrow()` for errors you do not handle. |
