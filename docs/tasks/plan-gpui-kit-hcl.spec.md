# Spec: HCL/Terraform syntax highlighting in gpui-kit (upstream PR)

Plan: [plan-gpui-kit-hcl.md](plan-gpui-kit-hcl.md)

## Findings (planning research, 2026-11-30, read-only clone at upstream `8bf1977`)
F1. **Wiring of one grammar (Lua as the model):**
- `crates/component/Cargo.toml` has 3 lines:
  - aggregate `tree-sitter-languages` list (line 72);
  - feature line (line 108);
  - optional dep under `[target.'cfg(not(target_family = "wasm"))'.dependencies]` (line 196).
- `crates/kit/Cargo.toml` has 1 forwarding feature (line 67): `tree-sitter-lua = ["component", "gpui-component/tree-sitter-lua"]`. The brief did not list this; Kit is the umbrella crate that applications depend on.
- `crates/component/src/highlighter/languages.rs` has exactly 4 `#[cfg(feature = "tree-sitter-lua")]` sites:
  - the enum variant (~l.44);
  - `name()` (~l.135);
  - `from_name()` aliases (~l.219);
  - `config()` arm (~l.592).
- `injection_languages()` is per-language only for hosts with injections (not needed). Zig adds a 5th site, in the test `test_language_name`.

F2. **Alias resolution:**
- Highlighting: `SyntaxHighlighter::new(name)` → `LanguageRegistry::language(name)` → falls back to `Language::from_name`, which is feature-gated (registry.rs ~l.651).
- Editing defaults: `ComponentLanguages::language_name` → `editing_language_name` → `highlighter::language_name()` in `language_name.rs`. This mapping is not feature-gated, by design.
- The diff view resolves languages through `detected_language` (diff/presentation.rs l.326, an extension list), then through `language_name()`.
- The syntect backend's `find_syntax` tries the raw token first, then the canonical one (syntect_backend.rs l.77-91). Mapping `tf`→`hcl` therefore cannot hide a syntect `tf` syntax.
- Every existing short alias appears in both `from_name` and `language_name.rs` (`py`, `kt`, `md`, `yml`, ...). Decision: `tf`, `tfvars` and `terraform` go in both.

F3. **Highlight names:**
- Captures resolve through `HighlightTheme::style(name)`, which falls back to the prefix (`keyword.repeat` → `keyword`).
- Known names are in `HIGHLIGHT_NAMES` (registry.rs l.18). They include `keyword`, `string`, `comment`, `function`, `type`, `number`, `constant`, `variable`, `variable.special`, `property`, `operator`, `punctuation.bracket`, `punctuation.delimiter`, `punctuation.special`, `boolean` and `string.escape`.

F4. **Precedence:**
- `match_styles` (highlighter.rs ~l.1338) keeps the first name when a capture has the same range as the previous item, so the first matching pattern wins.
- Existing queries rely on this: `lua/highlights.scm` puts the generic `(identifier) @variable` last. The HCL query therefore puts specific patterns first and the generic identifier last. This is the opposite of nvim-treesitter, where the last pattern wins.

F5. **Crate `tree-sitter-hcl` 1.1.0** (downloaded `.crate`, read only):
- `license = "Apache-2.0"` with a LICENSE file. Repository tree-sitter-grammars/tree-sitter-hcl, VCS sha `009def4ae38ec30e5b40beeae26efe93484ab286`.
- Depends on `tree-sitter-language = "0.1"`; the gpui-kit lock already has `tree-sitter-language 0.1.8`. It exports `LANGUAGE: LanguageFn` (same pattern as `tree_sitter_lua::LANGUAGE`) and `NODE_TYPES` only. There is no `HIGHLIGHTS_QUERY`.
- The crate ships **no queries**, and the upstream repo has no `queries/` dir at that sha. `parser.c` has `LANGUAGE_VERSION 15`.
- The Rust binding exposes only the HCL grammar, not the `dialects/terraform` grammar.
- All node names used by the query below exist in its `node-types.json`. Checked: `comment`, `quoted_template_*`, `template_literal`, `template_interpolation_*`, `template_directive_*`, `strip_marker`, `ellipsis`, `heredoc_*`, `numeric_lit`, `bool_lit`, `null_lit`, `function_call`, `body`, `block`, `attribute`, `object_elem` (field `key`), `expression`, `variable_expr`, `get_attr`, and every anonymous token.

F6. **Query source:**
- nvim-treesitter (Apache-2.0, no NOTICE file), `runtime/queries/hcl/highlights.scm` at `d3b72927d068ca6d30a7e2abf2eea660a14414a9` (blob `f2c784f6…`, last changed 2025-05-13).
- zed-extensions/terraform (Apache-2.0) carries an older copy of the same file, so it is not used as the source.
- There is precedent for adapting an nvim query: `kotlin/highlights.scm` has the header "adapted from … (nvim-treesitter) / Remapped to the highlight names used by this project's registry."

F7. **Tests pattern:**
- `languages.rs` tests: `test_language_name`, `test_language_aliases_only_resolve_enabled_features`, and `test_every_language_query_compiles`. The last one iterates `Language::all()`, so it covers HCL automatically.
- `highlighter.rs` has `test_kotlin_highlights_string_templates` (~l.1845), gated `#[cfg(feature = "tree-sitter-languages")]` and using `has_highlight_covering`, which is gated the same way.
- `diff/presentation.rs` has `language_detection_uses_filename` (l.364).

F8. **Precedent PRs** (#2047 Lua, #2011 Kotlin, title form `editor: Add <Lang> syntax highlighting`) touched only:
- Cargo.lock;
- the component Cargo.toml;
- `languages.rs` (+9 lines);
- `languages/<lang>/highlights.scm`;
- a fixture `test.<ext>` (now `examples/fixtures/`, opened by `cargo run -p example-editor` through its file tree by extension).

No open or closed PR or issue mentions hcl or terraform (`gh` search, 2026-11-30).

F9. **No docs or release-note change needed:**
- No page in `website/`, `docs/` or the README lists the grammars; `website/component/editor.md` only names `tree-sitter-rust` and `tree-sitter-markdown` as examples.
- `release-notes.md` is written by maintainers at release time from PR bodies (`.agents/commands/release-notes.md`).
- Repo rules: do not modify `gpui-base` (not touched); `_typos.toml` exists, and CI runs `typos` v1.40.0.
- CI uses `--locked` everywhere, so Cargo.lock must be committed.
- CI test command: `cargo test --workspace --exclude gpui-shell --features gpui-component-story/test-support --locked`. The story enables `gpui-kit/tree-sitter-languages`, so the new tests run in CI.
- CI also runs `cargo clippy --workspace … -- --deny warnings`, `cargo machete` and the no-default-features check.

F10. **This machine:** cargo/rustc 1.93.1 and `cc` are present; mold and clang are not.
- pkg-config **misses** `wayland-client`, `xkbcommon-x11`, `x11-xcb`, `vulkan` and `webkit2gtk-4.1`; it finds fontconfig, alsa, zstd and openssl.
- `script/bootstrap` → `script/install-linux.sh` needs `sudo apt`.
- [UNVERIFIED] whether `cargo check`/`cargo test -p gpui-component` builds here. Checked by P4.

F11. **Public API:**
- `gpui_component::highlighter::Language` is public (`pub mod highlighter`, `pub use languages::*`) and not `#[non_exhaustive]`. A new variant under a new feature is additive.
- Because the feature joins `tree-sitter-languages`, an exhaustive downstream `match` with that aggregate enabled needs a new arm. Lua and Kotlin set the same precedent. [ACK] It is listed as a note under `## Public API`, not as `## Breaking Changes`; maintainers judge.


## Task detail
- Workers do not edit this plan. Each worker returns its probe results and the summary lines of its test runs (pass counts, first error) in its final report. The orchestrator copies them into **Probe results** and ticks the Todo.
- Builds of gpui take a long time (first build likely 10-30 min). Run every `cargo check|test|clippy` with `run_in_background` and wait with Monitor; never use a foreground `sleep`. Each worker's first action, per plan-tasks: `git -C ~/src/gpui-kit rev-parse HEAD` and `git -C ~/src/gpui-kit status --porcelain` (T0: after the clone).
- T1 has 2+ production files, so after it returns the orchestrator runs the plan-tasks diff review (mid, medium, read-only).

### T0: Step 0 (clone and probes)
1. **P0:** `test ! -e ~/src/gpui-kit && echo free`. If the path exists, **STOP** and ask the user; never overwrite or reuse it.
2. **Clone and branch:**
   ```bash
   git clone --filter=blob:none https://github.com/longbridge/gpui-kit.git ~/src/gpui-kit
   ```
   - Then run `git -C ~/src/gpui-kit symbolic-ref --short refs/remotes/origin/HEAD` and expect `origin/main`.
   - Then `git -C ~/src/gpui-kit switch -c feat/hcl-language`, and record `git -C ~/src/gpui-kit rev-parse HEAD` as the **base sha**.
3. **P1, nothing upstream yet:**
   ```bash
   python3 -I -c "import pathlib; t=pathlib.Path.home().joinpath('src/gpui-kit/crates/component/Cargo.toml').read_text(); assert 'tree-sitter-hcl' not in t; print('no hcl upstream')"
   ```
   Then run `gh pr list -R longbridge/gpui-kit --state open --search "hcl OR terraform" --json number,title` and expect `[]`.
4. **P2, wiring unchanged since planning:**
   ```bash
   python3 -I -c "
   import pathlib; r=pathlib.Path.home()/'src/gpui-kit'
   c=lambda p: (r/p).read_text().count('tree-sitter-lua')
   got=(c('crates/component/src/highlighter/languages.rs'), c('crates/component/Cargo.toml'), c('crates/kit/Cargo.toml'))
   print(got); assert got==(4,4,2), got"
   ```
   The component feature line and the kit line each contain the name twice, hence 4 and 2. On a mismatch, apply Pivot 6.
5. **P3, the fork is absent:** `gh repo view "$(gh api user --jq .login)/gpui-kit" --json url` should fail with "Could not resolve". If a fork already exists, record it, so that V13 does not flag it.
6. **P4, can this machine build gpui-component (baseline, before any edit)?**
   ```bash
   cd ~/src/gpui-kit && cargo check -p gpui-component --features tree-sitter-lua --locked
   ```
   Run it in the background and record pass or fail plus the first error line. On a failure that names a missing system library (pkg-config, `wayland`, `xkbcommon`, `x11`, `vulkan`), apply Pivot 1.
7. **P5:** record `df -h ~` (free space; gpui's target dir needs roughly 10-20 GB).

### T1: grammar wiring, query, tests
Insert each line in alphabetical position, next to the matching `graphql`/`html` entries, unless stated otherwise.

1. `crates/component/Cargo.toml`:
   - In `tree-sitter-languages = [...]`, add `"tree-sitter-hcl",` after `"tree-sitter-graphql",`.
   - After the `tree-sitter-graphql = [...]` feature line, add `tree-sitter-hcl = ["tree-sitter", "dep:tree-sitter-hcl"]`.
   - Under `[target.'cfg(not(target_family = "wasm"))'.dependencies]`, after `tree-sitter-graphql`, add `tree-sitter-hcl = { version = "1.1.0", optional = true }`.
2. `crates/kit/Cargo.toml`: after the `tree-sitter-graphql` feature, add `tree-sitter-hcl = ["component", "gpui-component/tree-sitter-hcl"]`.
3. `crates/component/src/highlighter/languages.rs`:
   - Enum, after `GraphQL,`:
     ```rust
         #[cfg(feature = "tree-sitter-hcl")]
         Hcl,
     ```
   - `name()`, after the GraphQL arm: `#[cfg(feature = "tree-sitter-hcl")]` then `Self::Hcl => "hcl",`
   - `from_name()`, after the graphql arm: `#[cfg(feature = "tree-sitter-hcl")]` then `"hcl" | "tf" | "tfvars" | "terraform" => Some(Self::Hcl),`
   - `config()`, immediately after the `Self::Lua => (...)` arm:
     ```rust
                 #[cfg(feature = "tree-sitter-hcl")]
                 Self::Hcl => (
                     tree_sitter_hcl::LANGUAGE,
                     include_str!("languages/hcl/highlights.scm"),
                     "",
                     "",
                 ),
     ```
   - `test_language_name`, after the Ejs assert: `#[cfg(feature = "tree-sitter-hcl")]` then `assert_eq!(Language::Hcl.name(), "hcl");`
   - `test_language_aliases_only_resolve_enabled_features`, before `assert_eq!(Language::from_str("unknown"), Language::Plain);`:
     ```rust
             #[cfg(feature = "tree-sitter-hcl")]
             {
                 for alias in ["hcl", "tf", "tfvars", "terraform"] {
                     assert_eq!(Language::from_name(alias), Some(Language::Hcl));
                 }
             }
             #[cfg(not(feature = "tree-sitter-hcl"))]
             assert_eq!(Language::from_name("tf"), None);
     ```
4. Create `crates/component/src/highlighter/languages/hcl/highlights.scm` with exactly this content:
   ```scheme
   ;; HCL highlights — adapted from nvim-treesitter (Apache-2.0),
   ;; runtime/queries/hcl/highlights.scm at d3b72927d068ca6d30a7e2abf2eea660a14414a9.
   ;; Remapped to the highlight names used by this project's registry. The first
   ;; matching pattern wins here, so specific patterns come before generic ones.

   (comment) @comment

   [
     (quoted_template_start)
     (quoted_template_end)
     (template_literal)
   ] @string

   [
     (template_interpolation_start)
     (template_interpolation_end)
     (template_directive_start)
     (template_directive_end)
     (strip_marker)
     (ellipsis)
     "?"
     "=>"
   ] @punctuation.special

   [
     (heredoc_identifier)
     (heredoc_start)
   ] @punctuation.delimiter

   (numeric_lit) @number
   (bool_lit) @boolean
   (null_lit) @constant

   [
     "for"
     "endfor"
     "in"
     "if"
     "else"
     "endif"
   ] @keyword

   (function_call
     (identifier) @function)

   ; Nested block types, such as `lifecycle` inside a resource
   (body
     (block
       (body
         (block
           (identifier) @type))))

   ; Top-level block types, such as `resource` or `variable`
   (body
     (block
       (identifier) @keyword))

   (attribute
     (identifier) @property)

   ; { key = value }
   (object_elem
     key: (expression
       (variable_expr
         (identifier) @property)))

   ; var.name, local.name, data.x.y
   (expression
     (variable_expr
       (identifier) @variable.special)
     (get_attr
       (identifier) @property))

   [
     "!"
     "*"
     "/"
     "%"
     "+"
     "-"
     ">"
     ">="
     "<"
     "<="
     "=="
     "!="
     "&&"
     "||"
   ] @operator

   [
     "{"
     "}"
     "["
     "]"
     "("
     ")"
   ] @punctuation.bracket

   [
     "."
     ".*"
     ","
     "[*]"
   ] @punctuation.delimiter

   (identifier) @variable
   ```
   Remapping relative to nvim:
   - `@keyword.repeat`/`@keyword.conditional` become `@keyword`.
   - `@variable.member` becomes `@property`.
   - `@variable.builtin` becomes `@variable.special`.
   - `@spell` and the `@none` block (`":"`, `"="`) are dropped.
   - The order is reversed so that specific patterns come first (F4).
5. `crates/component/src/highlighter/highlighter.rs`: directly after `test_kotlin_highlights_string_templates`, add:
   ```rust
       #[test]
       #[cfg(feature = "tree-sitter-languages")]
       fn test_hcl_highlights_terraform() {
           let hcl = "resource \"aws_instance\" \"web\" {\n  count = 2\n  tags = { Name = \"y\" } # comment\n}\n";

           let rope = Rope::from_str(hcl);
           // `tf` resolves to the HCL grammar through its alias.
           let mut highlighter = SyntaxHighlighter::new("tf");
           highlighter.update(None, &rope, None);

           let highlights = highlighter.match_styles(0..hcl.len());

           for (text, name) in [
               ("resource", "keyword"),
               ("aws_instance", "string"),
               ("count", "property"),
               ("2", "number"),
               ("Name", "property"),
               ("# comment", "comment"),
           ] {
               assert!(
                   has_highlight_covering(&highlights, hcl, text, name),
                   "{text:?} should be highlighted as {name}"
               );
           }

           // The block type must win over the generic identifier capture.
           let start = hcl.find("resource").unwrap();
           let block_type = start..start + "resource".len();
           let names: Vec<_> = highlights
               .iter()
               .filter(|item| item.range == block_type)
               .map(|item| item.name.as_ref())
               .collect();
           assert!(
               !names.is_empty() && names.iter().all(|name| *name == "keyword"),
               "block type resolved to {names:?}"
           );
       }
   ```
6. Refresh the lockfile without a build: `cd ~/src/gpui-kit && cargo metadata --format-version 1 >/dev/null`. Then run V2 (lock check). Never run `cargo update` on anything else.
7. Format only the owned Rust files:
   ```bash
   cd ~/src/gpui-kit && rustfmt --edition 2024 crates/component/src/highlighter/languages.rs crates/component/src/highlighter/highlighter.rs
   ```
   Then run V1, V3, V4, V5, V6, V7, V8 and V9, plus V10 and V11 on its own files.

### T2: alias table, diff detection, fixture
1. `crates/component/src/highlighter/language_name.rs`: after `"ex" => "elixir".into(),`, add:
   ```rust
           "terraform" => "hcl".into(),
           "tf" => "hcl".into(),
           "tfvars" => "hcl".into(),
   ```
2. `crates/component/src/diff/presentation.rs`, `detected_language`: in the `extension @ (...)` pattern, add `"hcl"` between `"graphql"` and `"html"`, and `"tf" | "tfvars"` between `"swift"` and `"toml"`. In `language_detection_uses_filename`, add these rows before `("directory.rs/README", "text"),`:
   ```rust
               ("infra/main.tf", "hcl"),
               ("env/prod.tfvars", "hcl"),
               (".terraform.lock.hcl", "hcl"),
   ```
3. Create `examples/fixtures/test.tf` with exactly:
   ```hcl
   /*
     HelloWorld module demonstrating HCL / Terraform syntax highlighting
   */

   terraform {
     required_version = ">= 1.6.0"
   }

   variable "name" {
     type        = string
     default     = "World"
     description = "Who to greet"
   }

   variable "extra_tags" {
     type    = map(string)
     default = {}
   }

   locals {
     enabled = true
     retries = 3
     ratio   = 0.75
     owner   = null
     tags    = { for k, v in var.extra_tags : lower(k) => v if v != "" }
   }

   # A resource with a nested block, a conditional and an interpolated string
   resource "aws_instance" "web" {
     count         = local.enabled ? 2 : 0
     ami           = "ami-${var.name}"
     instance_type = "t3.micro"
     tags          = merge(local.tags, { Name = "hello-${count.index}" })

     lifecycle {
       create_before_destroy = true
     }

     user_data = <<-EOT
       echo "Hello, ${var.name}!"
     EOT
   }

   // Outputs use splat expressions
   output "ids" {
     value = aws_instance.web[*].id
   }
   ```
4. Format with `cd ~/src/gpui-kit && rustfmt --edition 2024 crates/component/src/highlighter/language_name.rs crates/component/src/diff/presentation.rs`. Then run V6, V10 and V11.

### T3: standalone probe (independent of gpui and of P4)
`~/.cache/gpui-kit-hcl/probe/Cargo.toml`:
```toml
[package]
name = "hcl-probe"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
tree-sitter = "=0.26.13"
tree-sitter-hcl = "=1.1.0"
```
`~/.cache/gpui-kit-hcl/probe/src/main.rs`:
```rust
use std::collections::BTreeMap;
use tree_sitter::{Parser, Query, QueryCursor, StreamingIterator};

fn main() {
    let mut args = std::env::args().skip(1);
    let query_path = args.next().expect("usage: hcl-probe <highlights.scm> [files to parse...]");
    let source = std::fs::read_to_string(query_path).unwrap();
    let language: tree_sitter::Language = tree_sitter_hcl::LANGUAGE.into();
    let query = Query::new(&language, &source).expect("query compiles against tree-sitter-hcl");
    let mut parser = Parser::new();
    parser.set_language(&language).expect("grammar ABI accepted by tree-sitter 0.26");

    for path in args {
        let text = std::fs::read_to_string(&path).unwrap();
        let tree = parser.parse(&text, None).unwrap();
        assert!(!tree.root_node().has_error(), "{path} has parse errors");
        println!("parsed without errors: {path}");
    }

    let code = "resource \"aws_instance\" \"web\" {\n  count = 2\n  tags = { Name = \"y\" } # comment\n}\n";
    let tree = parser.parse(code, None).unwrap();
    assert!(!tree.root_node().has_error(), "sample has parse errors");
    // First capture per node range wins, as in gpui-kit's match_styles.
    let mut first: BTreeMap<(usize, usize), &str> = BTreeMap::new();
    let mut cursor = QueryCursor::new();
    let mut matches = cursor.matches(&query, tree.root_node(), code.as_bytes());
    while let Some(m) = matches.next() {
        for cap in m.captures {
            let range = (cap.node.start_byte(), cap.node.end_byte());
            first.entry(range).or_insert(query.capture_names()[cap.index as usize]);
        }
    }
    for ((s, e), name) in &first {
        println!("{s:>3}..{e:<3} {name:<22} {:?}", &code[*s..*e]);
    }
    let s = code.find("resource").unwrap();
    assert_eq!(first.get(&(s, s + 8)).copied(), Some("keyword"), "block type");
    for (text, name) in [("aws_instance", "string"), ("count", "property"), ("2", "number"), ("Name", "property"), ("# comment", "comment")] {
        let s = code.find(text).unwrap();
        let e = s + text.len();
        assert!(first.iter().any(|((a, b), n)| *a <= s && *b >= e && *n == name), "{text:?} should be {name}");
    }
    println!("OK");
}
```
Then run V12. This probe proves three things: ABI compatibility, that the query compiles, and the captures the query produces. It does **not** prove gpui-kit's exact merge behaviour, which only the in-repo test (V5) covers.

### T4: drafts (outside the repo, nothing filed)
`~/.cache/gpui-kit-hcl/pr-description.md`, following `.github/pull_request_template.md`:
- **Title line (first line, as a comment):** `editor: Add HCL syntax highlighting`.
- `## Description`, 3-5 sentences covering:
  - The change adds HCL highlighting, with Terraform `.tf`/`.tfvars` through aliases, behind the new `tree-sitter-hcl` feature, which is included in `tree-sitter-languages`.
  - Grammar: `tree-sitter-hcl` 1.1.0 (tree-sitter-grammars, Apache-2.0). The crate ships no queries, so `highlights.scm` is adapted from nvim-treesitter (Apache-2.0, commit pinned in the file header) and remapped to the registry's highlight names, like the Kotlin query.
  - The diff view detects `.hcl`, `.tf` and `.tfvars`.
  - `examples/fixtures/test.tf` is added for the editor example.
- `## Public API`:
  - `### gpui-component`:
    - Cargo feature `tree-sitter-hcl`: compiles the HCL grammar so `EditorState::language("hcl")` (or `tf`, `tfvars`, `terraform`) highlights HCL and Terraform files; included in `tree-sitter-languages`.
    - `gpui_component::highlighter::Language::Hcl` (with `tree-sitter-hcl`): the built-in language `"hcl"`, also returned by `Language::from_str` for `tf`, `tfvars` and `terraform`.
    - Note: like the Lua (#2047) and Kotlin (#2011) additions, `Language` gains a variant. With `tree-sitter-languages` enabled, an exhaustive `match` on `Language` needs a new arm.
  - `### gpui-kit`:
    - Cargo feature `tree-sitter-hcl`: forwards to `gpui-component/tree-sitter-hcl`.
- No `## Breaking Changes` section (F11 [ACK]).
- `## How to Test`:
  - the exact V5/V6 commands and their pass lines, taken from **Probe results**;
  - `cargo run -p example-editor`, then open `examples/fixtures/test.tf`.
  - State plainly what was not run: the example in a GUI (unless the user ran it and attached a screenshot), macOS/Windows, and anything P4 or Pivot 1 left unrun.
- `## Checklist`: tick only what is true. "Passed `cargo run` for story tests" stays unticked unless the user ran it.
- Remove the `Closes #` line and the Screenshot table unless the user adds one.

`~/.cache/gpui-kit-hcl/herdr-issue.md`, for herdrdev/herdr, **not filed**, with no personal details:
- **Title:** "Terraform/HCL files open without syntax highlighting".
- **Body:**
  - Repro: open a `.tf` file and it is uncoloured; a `.py` file is coloured.
  - Cause: the editor language resolves only gpui-kit built-in grammars, and gpui-kit had no HCL grammar.
  - Upstream: `longbridge/gpui-kit#<PR number>` (placeholder) adds `tree-sitter-hcl`.
  - Ask:
    1. Bump gpui-kit to the first release containing it, and enable `tree-sitter-hcl` (or `tree-sitter-languages`).
    2. If Herdr maps extensions itself, map `.tf`, `.tfvars` and `.hcl` to `hcl`. Passing the extension also works, since `tf`/`tfvars` are aliases.
    3. Optional: let mods register grammars at runtime. gpui-kit already has `LanguageRegistry::register` and `register_parser_factory`.

## Tests
- **T0:** n/a: clone and probes only. P0-P5 have fixed expected outputs.
- **T1:**
  - Happy path:
    - `test_every_language_query_compiles` now compiles the HCL query against the grammar;
    - `test_language_name` (`Hcl.name()=="hcl"`);
    - the alias test (`hcl`/`tf`/`tfvars`/`terraform` → `Hcl`);
    - `test_hcl_highlights_terraform` checks keyword, string, property, number and comment on the sample. It goes through the `tf` alias.
  - Edge cases:
    - With the feature off but tree-sitter on, `from_name("tf")` is `None` (V5b).
    - First-wins precedence: `resource` resolves only to `keyword`, never to `variable`.
- **T2:** `language_detection_uses_filename` gains `infra/main.tf`, `env/prod.tfvars` and `.terraform.lock.hcl` → `hcl` (a dotfile whose extension is the language). Its existing rows (`notes.unknown` → `text`, `directory.rs/README` → `text`) still pass.
- **T3:**
  - Happy path: the query compiles, the grammar loads under tree-sitter 0.26.13, and the expected captures appear.
  - Edge case: the fixture `test.tf` (heredoc, splat, for-expression, conditional, interpolation, three comment styles) parses with no ERROR node.
- **T4:** n/a: prose. Its structure is checked by V14.

## Verification
Each command has an owner, and T5 runs them all. Run cargo commands in the background (they are slow); every other command is quick.

| # | owner | command | expected |
|---|---|---|---|
| V0 | T0 | `git -C ~/src/gpui-kit rev-parse --abbrev-ref HEAD; git -C ~/src/gpui-kit remote get-url origin` | `feat/hcl-language`; `https://github.com/longbridge/gpui-kit.git` |
| V1 | T1 | `cd ~/src/gpui-kit && cargo tree -p gpui-component --features tree-sitter-hcl --locked -e normal -i tree-sitter-language` | one root `tree-sitter-language v0.1.x`; the list contains `tree-sitter-hcl v1.1.0` (one version shared with the other grammars; resolves [UNVERIFIED] U2) |
| V2 | T1 | lock check (below) | prints `lock ok` |
| V3 | T1 | `cd ~/src/gpui-kit && cargo check -p gpui-component --features tree-sitter-hcl --locked` | Finished (resolves U1 compile side) |
| V4 | T1 | `cd ~/src/gpui-kit && cargo tree -p gpui-kit --features tree-sitter-hcl --locked -e features -i tree-sitter-hcl` | shows `gpui-kit feature "tree-sitter-hcl"` → `gpui-component feature "tree-sitter-hcl"` |
| V5 | T1 | `cd ~/src/gpui-kit && cargo test -p gpui-component --lib --features tree-sitter-languages,test-support --locked -- highlighter::` | 0 failed; output lists `test_hcl_highlights_terraform ... ok`, `test_every_language_query_compiles ... ok`, `test_language_aliases_only_resolve_enabled_features ... ok`, `test_language_name ... ok` |
| V5b | T1 | `cd ~/src/gpui-kit && cargo test -p gpui-component --lib --features tree-sitter-lua,test-support --locked -- highlighter::languages::tests` | 0 failed (feature-off branch) |
| V6 | T2 | `cd ~/src/gpui-kit && cargo test -p gpui-component --lib --features tree-sitter-languages,test-support --locked -- diff::presentation::tests::language_detection_uses_filename` | 1 passed |
| V7 | T1 | `cd ~/src/gpui-kit && cargo check -p gpui-component --no-default-features --features gpui-pre --locked` | Finished (CI's no-default-features job) |
| V8 | T1 | `cd ~/src/gpui-kit && cargo clippy -p gpui-component --features tree-sitter-languages --locked -- --deny warnings` | no warnings |
| V9 | T1, T2 | `cd ~/src/gpui-kit && cargo fmt --all -- --check` | no output, exit 0 |
| V10 | T1, T2 | `cd ~/src/gpui-kit && uvx --from typos==1.40.0 typos crates/component/src/highlighter crates/component/src/diff/presentation.rs crates/component/Cargo.toml crates/kit/Cargo.toml examples/fixtures/test.tf` | exit 0. If that PyPI version is missing, use `uvx typos` and say so ([UNVERIFIED] U5) |
| V11 | T1, T2 | scope check (below) | prints the 9 paths and `scope ok` |
| V12 | T3 | `cargo run -q --manifest-path ~/.cache/gpui-kit-hcl/probe/Cargo.toml -- ~/src/gpui-kit/crates/component/src/highlighter/languages/hcl/highlights.scm ~/src/gpui-kit/examples/fixtures/test.tf` | `parsed without errors: …test.tf`, a capture table, `OK`. A fixture parse failure goes back to T2; anything else to T1 |
| V13 | T0 | nothing external (below) | `no fork: ok` (or the fork recorded by P3), remotes = `origin`, no commits ahead of `origin/main`, `/tmp/gk-src/repo` clean if it still exists |
| V14 | T4 | drafts check (below) | prints `drafts ok` |

V2 (lock check):
```bash
python3 -I -c '
import subprocess, os
out = subprocess.run(["git", "-C", os.path.expanduser("~/src/gpui-kit"), "diff", "-U0", "--", "Cargo.lock"], capture_output=True, text=True, check=True).stdout
ch = [l for l in out.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
print(*ch, sep="\n")
assert ch and not [l for l in ch if l.startswith("-")], "existing lock lines changed"
assert [l for l in ch if l.startswith("+name = ")] == ["+name = \"tree-sitter-hcl\""], "only tree-sitter-hcl may be added"
assert len(ch) <= 12, len(ch)
print("lock ok")'
```
V11 (scope check):
```bash
python3 -I -c '
import subprocess, os
r = os.path.expanduser("~/src/gpui-kit")
st = subprocess.run(["git", "-C", r, "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True, check=True).stdout.splitlines()
paths = {l[3:] for l in st}
allowed = {"Cargo.lock", "crates/component/Cargo.toml", "crates/kit/Cargo.toml",
  "crates/component/src/highlighter/languages.rs", "crates/component/src/highlighter/languages/hcl/highlights.scm",
  "crates/component/src/highlighter/highlighter.rs", "crates/component/src/highlighter/language_name.rs",
  "crates/component/src/diff/presentation.rs", "examples/fixtures/test.tf"}
print(*sorted(paths), sep="\n")
assert paths == allowed, (paths - allowed, allowed - paths)
print("scope ok")'
```
V13 (nothing external):
```bash
gh repo view "$(gh api user --jq .login)/gpui-kit" >/dev/null 2>&1 && echo "fork exists (ok only if P3 recorded it)" || echo "no fork: ok"
git -C ~/src/gpui-kit remote
git -C ~/src/gpui-kit log --oneline origin/main..HEAD
test -d /tmp/gk-src/repo && git -C /tmp/gk-src/repo status --porcelain && git -C /tmp/gk-src/repo rev-parse --short HEAD
```
V14 (drafts):
```bash
python3 -I -c '
import pathlib
p = pathlib.Path.home() / ".cache/gpui-kit-hcl"
pr = (p / "pr-description.md").read_text(); iss = (p / "herdr-issue.md").read_text()
for s in ["## Description", "## Public API", "### gpui-component", "### gpui-kit", "tree-sitter-hcl", "Language::Hcl", "## How to Test"]:
    assert s in pr, s
assert "## Breaking Changes" not in pr
for s in ["tree-sitter-hcl", "gpui-kit", ".tf"]:
    assert s in iss, s
print("drafts ok")'
```
**Left to CI (not run locally, said so in the PR):** `cargo machete`, macOS clippy, Windows/macOS tests, the GPUI Fast jobs, and doc tests.

**Not tested live:** the editor example in a GUI, and Herdr itself. Herdr cannot pick this up until it bumps gpui-kit. Manual steps for the user, if wanted:
1. Run `cd ~/src/gpui-kit && cargo run -p example-editor` (needs the bootstrap libs).
2. Open `examples/fixtures/test.tf` in the left tree.
3. Check four things:
   - block types (`resource`, `variable`) are keyword-coloured and `lifecycle` is type-coloured;
   - strings, numbers, `true`/`null` and the three comment styles are coloured;
   - `var.name` inside `${}` is coloured;
   - the editor stays responsive while typing.
4. Take a screenshot for the PR.

## Assumptions
- **U1 [UNVERIFIED]:** tree-sitter-hcl 1.1.0 (ABI 15) compiles and loads under tree-sitter 0.26.13. Checked by V3, V5 and V12.
- **U2 [UNVERIFIED]:** a single `tree-sitter-language` version is shared. Checked by V1.
- **U3 [UNVERIFIED]:** this machine can build gpui-component (F10: four pkg-config libs missing). Checked by P4; see Pivot 1.
- **U4 [UNVERIFIED]:** first-wins precedence for identical ranges (F4, from code reading). Checked by the exact-range assertion in V5, approximated by V12.
- **U5 [UNVERIFIED]:** `typos==1.40.0` is on PyPI. Checked by V10, with a stated fallback.
- **ACK1 [ACK]:** using the HCL grammar (not the Terraform dialect, which has no Rust binding) is good enough for `.tf`. Empirical test: V12 parses the Terraform fixture with no ERROR node.
- **ACK2 [ACK]:** a new `Language` variant under a new feature counts as additive (F11). It is disclosed in the PR; the maintainers decide.

## Pivot rules (STOP, record in Probe results, re-plan; never improvise)
1. **Build impossible here (P4 fails on system libs):** do not run `sudo` or `script/bootstrap` without the user's OK. Continue T1-T3 (edits, V1, V2, V4, V9-V12 need no gpui build), then report the missing packages from `script/install-linux.sh`. Ask the user to choose between two options:
   - (a) run `script/bootstrap`;
   - (b) accept CI as the test runner, with V3/V5/V5b/V6/V7/V8 marked "not run locally" in the PR.
2. **Grammar incompatible** (ABI error such as "Incompatible language version", a duplicate `tree-sitter-language`, or a link error from the C parser): STOP. Do not try other crate versions or git dependencies; re-plan.
3. **License:** if the crate or the query source is not Apache-2.0/MIT-compatible at execution time, STOP.
4. **Query does not compile** (`test_every_language_query_compiles` or V12): edit only `hcl/highlights.scm` and remove the pattern named in the error. Allow at most 2 attempts, then STOP.
5. **Precedence assertion fails** (`resource` is not only `keyword`): delete the final `(identifier) @variable` line (the only allowed fix) and re-run V5/V12. If it still fails, STOP.
6. **Upstream drifted:** either P2's counts differ, or the Lua lines are no longer where F1 says. Re-apply by pattern: add HCL next to every `tree-sitter-lua`/`Lua` site, in the same form. If a new kind of site exists (a new file or list), STOP and re-plan.
7. **Upstream already has HCL** (P1 fails): STOP and report the PR or commit.

## Probe results (orchestrator fills these from worker reports)
| probe | result |
|---|---|
| base sha (T0) | |
| P0 path free | |
| P1 no hcl upstream / no open PR | |
| P2 lua counts (4,4,2) | |
| P3 fork pre-exists? | |
| P4 baseline `cargo check` | |
| P5 free disk | |
| V1-V14 | |

## STOP: gated steps (only after the user's explicit OK; nothing below is run by this plan)
1. Local commit on `feat/hcl-language`: `editor: Add HCL syntax highlighting`.
2. Rebase on the latest `origin/main` and re-run V2, V5 and V11.
3. Fork and push: `gh repo fork longbridge/gpui-kit --remote --remote-name fork`, then `git push -u fork feat/hcl-language`.
4. Open the PR:
   ```bash
   gh pr create -R longbridge/gpui-kit --head "<login>:feat/hcl-language" --title "editor: Add HCL syntax highlighting" --body-file ~/.cache/gpui-kit-hcl/pr-description.md
   ```
   Show the body to the user first.
5. The Herdr issue is filed only after the PR is merged and released, with a separate OK. Fill in the PR number first.

## Todo
- [ ] T0: P0 path free, clone, branch `feat/hcl-language`, P1-P5 recorded
- [ ] T1: Cargo features, dep and lock (V1, V2), `languages.rs` wiring and tests, `hcl/highlights.scm`, HCL highlight test (V3-V5b, V7-V11)
- [ ] T1 diff review (plan-tasks §4)
- [ ] T2: `language_name.rs` aliases, diff detection and its test rows, `examples/fixtures/test.tf` (V6, V9-V11)
- [ ] T3: probe crate, V12 `OK`
- [ ] T4: PR description and Herdr issue drafts (V14)
- [ ] T5: all of V0-V14 run, failures sent back, Probe results filled
- [ ] Report: what passed, what was not run (P4/Pivot 1, left to CI, not tested live), and the manual steps
- [ ] STOP at the gate and wait for the user's OK on each gated step

## Follow-ups
1. **Herdr issue** (draft in `~/.cache/gpui-kit-hcl/herdr-issue.md`): file it after a gpui-kit release contains the PR. It asks Herdr to bump gpui-kit, enable `tree-sitter-hcl` or `tree-sitter-languages`, and map `.tf`/`.tfvars`/`.hcl`.
2. **Terraform refinements PR** (optional, if the maintainers want it): `var`/`local`/`module`/`data` builtins and type keywords from nvim's `terraform/highlights.scm`.
3. **Mod API to register languages in Herdr:** gpui-kit already has `LanguageRegistry::register` and `register_parser_factory`.
4. **Edit toggle in `dg-file-view`** (herdr-mods, separate plan).
5. When merged, archive this plan to `docs/tasks/archive/YYYY-MM-gpui-kit-hcl.md`.
