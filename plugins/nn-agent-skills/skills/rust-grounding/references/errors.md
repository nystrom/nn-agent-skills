# Messages and error codes

Search this page for the error code (`E0382`) or a few plain words of what you see. Quoted names in a message (variables, types) are not in the table. The most common come first. `rustc --explain E0382` prints the long form of any code.

| Seen | Cause | Write |
|---|---|---|
| `E0382: borrow of moved value`, `use of moved value` | A non-`Copy` value moved into a call, a `let`, a closure, or a `for` loop. | Borrow: `f(&x)`. Or `x.clone()` when a copy is cheap. For loops: `for a in &xs`. A `move` closure takes ownership of what it names. |
| `E0502: cannot borrow x as mutable because it is also borrowed as immutable` | A shared borrow is alive at the point of a mutable use. A borrow lasts to its last use, not to the end of the block. | Finish with the shared borrow first. Copy out the value you need (`let n = v.len();`). Index instead of holding a reference. Split the struct into fields that borrow separately. |
| `E0499: cannot borrow x as mutable more than once at a time` | Two live `&mut` to one place. Common in a loop that stores `&mut` from `get_mut` or `iter_mut`. | Store indices, not references. `split_at_mut`, `iter_mut`, or `mem::take`. For a map: `entry(k).or_insert_with(...)`. |
| `E0505: cannot move out of x because it is borrowed` | A move while a borrow is live. | End the borrow before the move, or clone. |
| `E0507: cannot move out of x which is behind a shared reference` (also `of index of Vec`, `of borrowed content`) | Taking ownership through `&`, such as `self.name` or `v[0]` for a non-`Copy` type. | `&self.name`, `self.name.clone()`, `std::mem::take(&mut self.name)`, `Option::take()`. |
| `E0106: missing lifetime specifier` | A returned reference has no single input to borrow from, or a struct holds a reference. | Add `'a` to the struct and the impl. For a function with two inputs, annotate the one the result borrows from: `fn f<'a>(a: &'a str, b: &str) -> &'a str`. If the result is owned, return `String`. |
| `E0597: x does not live long enough`, `E0515: cannot return reference to local variable` | A reference outlives the owner. | Return the owned value. Move the owner to the caller. |
| `E0373: closure may outlive the current function, but it borrows` | A thread or a returned closure borrows locals. | the `move` keyword on the closure. For threads, `Arc` for shared data. Or `std::thread::scope`. |
| `E0308: mismatched types` | The expected and found types differ. `expected &str, found String`, `expected i32, found usize`, `expected (), found i32` from a trailing `;`. | `&s` or `s.as_str()`. `as` casts, or `usize::try_from(x)?`. Remove the final `;` of a block that returns a value. No implicit numeric widening exists. |
| `E0277: the trait bound X: Y is not satisfied` | A generic needs a trait the type lacks. | `#[derive(Debug, Clone, PartialEq)]`, or `impl Y for X`. For `Send`: use `Arc`, not `Rc`, and `Mutex`, not `RefCell`. |
| `E0277: the size for values of type str cannot be known at compilation time` | A bare `str`, `[T]`, or `dyn Trait` as a value. | `&str`, `Box<str>`, `&[T]`, `Box<dyn Trait>`. |
| `E0277: the ? operator can only be used in a function that returns Result or Option` | `?` in `main` without a return type, or in a closure. | `fn main() -> Result<(), Box<dyn Error>>`. |
| `E0277: ? couldn't convert the error to X` | The error type has no `From` impl for the function's error type. | `.map_err(...)`, `impl From<E> for MyError`, or `anyhow::Result` in applications. |
| `E0599: no method named x found for struct Y` | Wrong name, a missing trait import, an unmet bound, or the type is a `Vec<T>` needing `iter()`. Method names follow Rust, not Java or Python. | `use std::io::Write;` (or the trait that owns the method). `push` not `add`, `len()` not `length`, `.to_string()`, `.contains`. Check the `help:` lines. |
| `E0425: cannot find value x in this scope`, `E0433: failed to resolve: use of undeclared crate or module` | A missing `use`, a typo, or an absent dependency. | `use` the path. `cargo add name`. In 2018+ editions, paths in `use` start at a crate name, `crate::`, `self::` or `super::`. |
| `E0432: unresolved import` | A wrong path, a private item, or a feature flag that is off. | Check `pub`, `mod` declarations, and `Cargo.toml` features. |
| `E0603: function x is private`, `E0616: field x is private` | Visibility. Items are private to their module. | `pub`, `pub(crate)`, or a getter. |
| `E0004: non-exhaustive patterns` | A `match` misses variants. | Add the arms, or `_ =>` for a deliberate catch-all. A new enum variant should break the build, so avoid `_` on your own enums. |
| `E0384: cannot assign twice to immutable variable` | Bindings are immutable. | `let mut x`. |
| `E0596: cannot borrow x as mutable, as it is not declared as mutable` | A `&mut` use of a non-`mut` binding or `&` parameter. | `let mut x`, or take `&mut T` in the signature. |
| `E0282: type annotations needed`; `E0283` | The type cannot be inferred. Often `collect()`, `parse()`, `Default::default()`, `into()`. | `let v: Vec<_> = ...collect();` or `.collect::<Vec<_>>()`, `s.parse::<i32>()`. |
| `E0061: this function takes 2 arguments but 1 argument was supplied` | Arity. Rust has no default or keyword arguments. | Pass all arguments. Use a builder or `Option` parameter for optional ones. |
| `E0369: binary operation + cannot be applied to type String` (also `==` for a struct) | No operator impl. `String + &str` works, `&str + &str` does not. | `format!("{a}{b}")`, `a + &b`, `#[derive(PartialEq)]`. |
| `E0608: cannot index into a value of type X` | `Vec` indexes by `usize` only. A `String` cannot be indexed. | `v[i as usize]`. `s.chars().nth(i)`, `&s[a..b]` (byte offsets), `s.as_bytes()[i]`. |
| `E0038: the trait X is not dyn compatible` (older: `object safe`) | The trait has a generic method, or returns `Self`, or has no `where Self: Sized` on that method. | Make it generic (`fn f<T: X>`), add `where Self: Sized` to the method, or use an enum. |
| `E0034: multiple applicable items in scope`; `E0119: conflicting implementations` | Two traits supply one name, or two blanket impls overlap. | `<T as Trait>::method(&x)`. Remove the blanket impl or use a newtype. |
| `E0117: only traits defined in the current crate can be implemented for types defined outside` | The orphan rule. | A newtype wrapper: `struct W(Vec<T>); impl Display for W`. |
| `E0658: use of unstable library feature`, `#![feature]` may not be used on the stable release channel | A nightly API. | Use the stable equivalent, or pin a nightly toolchain in `rust-toolchain.toml`. Check `versions.md` for the stabilization version. |
| `error: package requires rustc 1.XX or newer` | The API or dependency needs a newer toolchain. | `rustup update`, or pin an older dependency version with `cargo update -p x --precise`. |
| `feature edition2024 is required`, `unknown edition` in Cargo.toml | The toolchain is older than the edition in `Cargo.toml`. | `rustup update`. |
| `thread 'main' panicked at ... called Option::unwrap() on a None value`, `called Result::unwrap() on an Err value` | A runtime panic from `unwrap` or `expect`. | Handle the case with `match`, `if let`, `?`, `unwrap_or`, or `ok_or`. Keep `expect("reason")` for true invariants. |
| `panicked at ... index out of bounds: the len is 3 but the index is 3` | Indexing is bounds checked at runtime. | `v.get(i)`, an iterator, or fix the off-by-one. |
| `panicked at ... attempt to add with overflow` (debug builds only) | Release builds wrap silently. | `checked_add`, `wrapping_add`, `saturating_add`, or a wider type. |
| `panicked at ... already borrowed: BorrowMutError`, `already mutably borrowed` | `RefCell` enforces borrow rules at runtime. | Shorten borrows with a block. Do not hold `borrow()` across a call that borrows again. |
| `panicked at ... byte index 1 is not a char boundary` | Slicing a `str` inside a multi-byte character. | `s.chars()`, `char_indices()`, or `s.get(a..b)`. |
| `error: linking with cc failed`, `undefined reference`, `cannot find -lx` | A missing system library or a wrong `-sys` crate setup. | Install the dev package (`libssl-dev`, `pkg-config`). Read the lines above the linker error. |
| `warning: unused Result that must be used` | A `Result` was dropped. | `?`, `let _ = ...` when ignoring is deliberate, or handle it. |
| `error: cannot find macro x in this scope` | A missing crate feature or import. | `use crate::x;`, `#[macro_use]`, or a feature flag in `Cargo.toml`. |
| `E0015: cannot call non-const function in constants` | A `const` or `static` initializer calls a non-`const fn`. | `std::sync::LazyLock` or `OnceLock` (stable since 1.80 and 1.70). |
| `async` errors: `E0728: await is only allowed inside async functions`; `future cannot be sent between threads safely` | `.await` outside `async`. A non-`Send` value is held across an `.await`. | Make the caller `async`. Drop the `Rc`, `RefCell` guard, or `MutexGuard` (`std`) before the `.await`. |
