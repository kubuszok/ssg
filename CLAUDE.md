# CLAUDE.md

SSG (Scala Static Site Generator) is a cross-platform Scala 3 project porting
several libraries to create a Jekyll-like static site generator targeting JVM,
Scala.js, and Scala Native — without external binary dependencies.

## Libraries Being Ported

| Source Library | Language | SSG Module | Purpose |
|---------------|----------|------------|---------|
| flexmark-java | Java | `ssg-md` | Markdown engine |
| liqp | Java | `ssg-liquid` | Liquid template engine |
| dart-sass | Dart | `ssg-sass` | SASS/SCSS compiler |
| jekyll-minifier | Ruby | `ssg-minify` | HTML/JS/CSS/JSON minification |
| terser | JavaScript | `ssg-js` | JavaScript compiler/minifier |
| KaTeX | TypeScript | `ssg-katex` | Math typesetting engine |
| Mermaid | TypeScript | `ssg-mermaid` | Diagramming engine (31 diagram types) |
| tree-sitter | C/Rust | `ssg-highlight` | Syntax highlighting (73 grammars) |
| Graphviz DOT | — | `ssg-graphviz` | DOT graph rendering (4 layout engines) |

## Build Rules

- Scala **3.9.0**, compiler flags: `-deprecation -feature -no-indent -Werror`
- **Linter flags**: `-Wimplausible-patterns -Wrecurse-with-default -Wenum-comment-discard -Wunused:imports,privates,locals,patvars,nowarn`
- **Braces required** (`-no-indent`): `{}` for all `trait`, `class`, `enum`, method defs
- **Split packages**: `package ssg` / `package md` / `package core` (never flat)
- **No `return`**: use `scala.util.boundary`/`break`
- **No `null`**: use `Nullable[A]` opaque type (from `lowlevel.Nullable` in lls). **Never use `orNull`** except at Java interop boundaries (requires `@nowarn` + comment)
- **No comment removal**: preserve all original comments
- **No `scala.Enumeration`**: use Scala 3 `enum`, preferably `extends java.lang.Enum`
- **Case classes must be `final`**: all `case class` declarations require `final`
- **No Java-style getters/setters**: no-logic `getX()`/`setX(v)` → public `var x`; with-logic → `def x: T` + `def x_=(v: T): Unit`
- **Fix bugs, don't work around them**: when a test reveals a pre-existing bug, fix it in source
- **Porting is binary — 100% or not done**: There is no such thing as "diminishing returns" in porting. Every method, every branch, every edge case in the original must be ported. The question is never "is this worth the effort" — it is always "what remains to reach 100%". A file at 74% coverage is not "mostly done" — it is incomplete. Do not rationalize partial work as acceptable. Do not describe missing logic as "low priority" or "diminishing returns". If the original has it, the port must have it.
- **All 3 platforms are baseline**: JVM, JS, Native — changes must be non-regressing on all
- Use `re-scale` commands or `sbt --client` — never bare `sbt` (avoids the JVM startup tax on every invocation)
- **sbt server stuck?** kill with `re-scale proc kill --kind sbt --dir .`, fix the cause, retry
- The `sbt` plugin (kubuszok/agent-skills, enabled in `.claude/settings.json`) refuses bare/batch `sbt` and
  multi-argument `sbt --client`, and shuts the worktree's sbt server down when a session or subagent ends;
  its `sbt-server` / `sbt-gotchas` skills cover the server and sbt 2 caching. The `metals` plugin provides
  the `metals` MCP server (compile, search, inspect, format; one `metals-mcp` per worktree, see its
  `metals-mcp` skill)

## Project Structure

| Directory | Purpose |
|-----------|---------|
| `ssg-commons/` | Shared cross-platform utilities. Depends on [lls](https://github.com/kubuszok/lls) for `lowlevel.*` types (Nullable, MkArray, ArrayView, collections). |
| `ssg-data-commons/` | Shared data view abstractions |
| `ssg-graphs-commons/` | Shared graph layout + SVG infrastructure (dagre, spring, circular, radial) |
| `ssg-md/` | Markdown engine (flexmark-java port) |
| `ssg-liquid/` | Liquid template engine (liqp port) |
| `ssg-sass/` | SASS/SCSS compiler (dart-sass port) |
| `ssg-minify/` | HTML/JS/CSS/JSON minification (jekyll-minifier port) |
| `ssg-js/` | JavaScript compiler/minifier (Terser port) |
| `ssg-katex/` | Math typesetting engine (KaTeX port) |
| `ssg-mermaid/` | Diagramming engine (Mermaid port) |
| `ssg-graphviz/` | Graphviz DOT renderer (4 layout engines) |
| `ssg-highlight/` | Syntax highlighting (tree-sitter, 73 grammars) |
| `ssg-site/` | Site pipeline (SSG-native glue) |
| `ssg/` | Aggregator module (depends on all above) |
| `.rescale/` | Per-project re-scale config + data |
| `.rescale/data/` | TSV databases (migration, issues, audit, skip-policy, sass-spec-baseline, port-tasks) |
| `.rescale/claude-hooks.yaml` | (optional) per-project hook overrides |
| `.rescale/doctor.yaml` | (optional) dev-environment bootstrap steps |
| `.rescale/runners.yaml` | (optional) test-runner adapters (e.g. sass-spec) |
| `original-src/` | Reference sources (git submodules, not compiled) |
| `original-src/flexmark-java/` | Local flexmark-java reference |
| `original-src/liqp/` | Local liqp reference |
| `original-src/dart-sass/` | Local dart-sass reference |
| `original-src/jekyll-minifier/` | Local jekyll-minifier reference |
| `original-src/terser/` | Local terser reference |
| `original-src/katex/` | Local KaTeX reference |
| `original-src/mermaid/` | Local Mermaid reference |
| `docs/` | Architecture, conversion guides |
| `project/` | sbt build configuration |

## Generated Code (Baltic Porter)

Some modules have code generated by [Baltic Porter](https://github.com/kubuszok/balticporter),
a Java→Scala 3 porting engine extended with non-Java frontends for TS/JS and Dart.

### Java ports (ssg-liquid, ssg-md)

`sourceGenerators` in `build.sbt` call `BalticPorterGen` (`project/BalticPorterGen.scala`), which
runs the porting engine at build time from the PUBLISHED artifacts pinned in `project/plugins.sbt`
(`balticporter-engine`, `balticporter-frontend-ts`, resolved from Maven Central's snapshot
repository). The engine is generic; HOW liqp and flexmark are ported is this repository's own:
the port configurations, the hand-written files they inject and the per-platform rows live in
`ssg-liquid/port/` and `ssg-md/port/`, and `project/LiqpParserClasspath.scala` prepares liqp's
ANTLR parser as a classpath input. A change to any of them regenerates; no engine release is needed.

- Output: `target/balticporter/<port>/src_managed/{main,test}/scala` (+ `resources`). For the
  markdown ports the TEST source set is flexmark's own JUnit suites ported to MUnit — they, not a
  compile, decide whether the port behaves.
- Requirements: the upstream submodules (`original-src/flexmark-java`, `original-src/liqp`), liqp's
  ANTLR output (`cd original-src/liqp && ./mvnw -q generate-sources -pl .`, untracked upstream) and
  JDK 25 for the sbt server (the generated code depends on the JDK major).
- The tree is reused while `target/balticporter/.generated-marker` matches the engine pin, the
  submodule commits, the port directories, the generator source and the JDK major. CI generates it
  once (the `generate` job) and every other job restores it — those jobs have no submodule.
- `sbt --client generatePort` runs the generation alone.

### Non-Java ports (ssg-katex, ssg-graphs-commons, ssg-mermaid, ssg-js, ssg-sass)

Each module has a hand-written reference Scala tree (`<module>/reference/scala/`); parity-derive
interleaves RAST-translated method bodies where they compile, and keeps the reference body otherwise.

**ssg-katex** exports its own RAST from `original-src/katex` with the engine's TS exporter (shipped
in the frontend-ts jar) and Node, cached under `target/balticporter-rast/katex` on the submodule
commit and the exporter version. The KaTeX builder (`project/KaTeXBuilder.scala`) supplies a
`NonJavaBodies.Library` value with the full policy: reference indices, type oracle and
`memberRenames` from the reference Scala tree feed return types, parameter types, callees, members,
constructors and enums to the body translator; no uncompilable pattern or per-member exclusion is
needed (the translator refuses every body it cannot render faithfully); `referenceOnly` classifies 200 members whose
reference body must stay (Scala-specific members). Its `JsConventions` name the parse-node tag
(`type`, spelled `nodeType` in the reference): a tag test compares the string and narrows to the one
node class declaring that tag, and a tagged object literal builds that class. `apiLookup` names
`symbols.ts`'s export `Symbols`, whose `apply(mode)` the translator reads `symbols[mode]` through.
`bodies.tsv` records translated 101/496, reference by reason: translator-refusal=146,
reference-only=210, skeleton-cannot-offer=28, recorded-divergence=4, no-translated-body=4,
occurrence-out-of-range=3.

A reference member that differs from upstream ON PURPOSE is listed once, in
`.rescale/data/recorded-divergences.tsv` (module, reference file, member, overload's parameter
types, the tracker issue recording the decision), and keeps its reference body in every non-Java
port whatever the translator offers (`project/RecordedDivergences.scala`; `bodies.tsv` reason
`recorded-divergence:<issue>`). A row whose issue is not a `divergence`/`pit-of-success` tracker row,
or that names no reference member any more, stops the generation. Record a deliberate divergence
there in the commit that makes it — a faithful translation would otherwise undo it silently.

All three builders read a file's functions through the engine's `RastFunctions.of`, which names the
class declaring each method so the translator reads `this` as that class, and the names each
function's enclosing functions bind. `ReferenceOwners.classOf` names the reference class a body is
emitted into (`enclosingClass`): a name the enclosing JS function binds resolves to that class's
member, as where the reference made terser's `parse`/`OutputStream` closures into classes.
Each builder also passes the reference method's parameter names in order (`paramNames`): a
parameter the reference renamed (`val` -> `value`) is read under the reference's name by position.
`ReferenceNames.of` gives each body the names its target reference file writes itself (the engine's
`ReferenceDeclarations.namesIn`): the body may write that file's type names as type arguments and
ascriptions (a JS array local typed `Point[]` becomes a buffer of `Point`) and read its
package-level values bare (rough.js's `NOS`).

Every non-Java report directory also holds `bodies-translations.txt`: the translated text of each
member, emitted or declined, headed by its `bodies.tsv` row and one `-- refused <reason> <file>:<line>:<column>`
line per refusal, naming the upstream source line it arose at — read it to see what a refusal refused.

**ssg-graphs-commons** exports RAST from five upstream submodules (roughjs, path-data-parser,
points-on-curve, points-on-path, hachure-fill) with the engine's TS exporter and Node, cached
under `target/balticporter-rast/<name>` per submodule commit and exporter version. The builder
(`project/RoughBuilder.scala`) supplies a `NonJavaBodies.Library` value with `memberRenames`,
reference indices, the class declaring each method (the translator reads `this` as that class), and
`referenceOnly` entries for 19 Scala-specific members (helpers, comparators, get-accessors,
platform-inapplicable); names keep their leading underscore, so no aliases are needed, and no
uncompilable pattern is needed. Its `JsConventions.tupleRecords` say rough.js's `[x, y]` points and
`[p1, p2]` lines are the reference's `Point`/`Line` case classes, field by position. `bodies.tsv`
records translated 58/126, reference by reason: translator-refusal=38, reference-only=19,
skeleton-cannot-offer=11.

**ssg-js** exports RAST from `original-src/terser` with the engine's TS exporter (`allowJs`, no
`checkJs`) and a committed `ast.d.ts` (under `ssg-js/port/`) declaring the AST class hierarchy so
the checker can resolve field accesses. The builder (`project/TerserBuilder.scala`) supplies a
`NonJavaBodies.Library` value with the module table (28 exported files mapped to 51 reference
files), `memberRenames`, reference indices, and a FILE-SCOPED reference-only table,
`ssg-js/port/reference-only.tsv` (reference file, member, reason: DEFMETHOD/OPT callbacks the
reference restructured, Scala-specific helpers, the ssg glue), so a name kept in one file never
keeps its namesake in another; a row naming no member stops the generation. No uncompilable pattern
is needed (the translator refuses every body it cannot render faithfully); a body naming a private member of
another object is refused by the engine itself, given the declaring object (`project/ReferenceOwners.scala`).
terser's own JS conventions (`AST_X` classes, the `TYPE` tag, `make_node`, helpers moved into
`AstSize`, `CompressorFlags`) are the builder's `JsConventions` value and `apiLookup` entries.
`bodies.tsv` records translated 41/1066, reference by reason: reference-only=619,
skeleton-cannot-offer=160, translator-refusal=242, no-translated-body=4.

**ssg-mermaid, ssg-sass** derive from reference only with no RAST
export yet; every body is `reference` with reason `no-translated-body`. Each will get its own
export when its upstream submodule is wired into the build.

### Rules

- **Never edit a generated file** — change the reference file or the RAST input, then regenerate.
- `src/main/scala/` holds code that compiles as-is and is not derivable (platform glue, `package.scala`).
- `reference/scala/` is hand-written and audited; `src_managed/` is a build product.
- Regenerate with `-Dbalticporter.forceRegen=true` or by deleting the `.generated-marker`.
- A defect in generated code is fixed in the engine or in the port's policy (the balticporter
  repository), never by patching generated text in this build and never by ignoring, stubbing or
  editing a test to fit it.
- Before any push: commit, then `sbt --client verifyLocal` (JVM, Scala.js and Scala Native tests; it
  records the verified commit in `target/local-verification`). A hook refuses the push otherwise.
- The procedures — tracing a generated defect to the rule that produced it, bumping the engine pin,
  driving sbt 2, what CI does with the generated tree — are skills of the `baltic-porter` Claude Code
  plugin (kubuszok/agent-skills) this repository enables (`.claude/settings.json`):
  `baltic-porter-generated-code`, `baltic-porter-root-cause-port`, `baltic-porter-consumer-ci`,
  `baltic-porter-sbt2-client`, `baltic-porter-cross-platform-port`.

## CLI Toolkit: `re-scale`

**Use `re-scale` commands for all development tasks.** The PreToolUse hook
(the `baltic-porter` plugin's guard) refuses a few commands — if denied,
use the suggested alternative.

Source repo: <https://github.com/kubuszok/re-scale>. Installed
automatically by the `re-scale-porting` plugin's SessionStart hook — it
installs the pinned version with Coursier into
`~/.local/share/re-scale/<VERSION>/bin` and adds it to PATH for the session.

| Command | Purpose |
|---------|---------|
| `re-scale build compile [--module M] [--jvm/--js/--native/--all] [--errors-only]` | Compile via `sbt --client` |
| `re-scale build compile-fmt` | Run scalafmt then compile |
| `re-scale build fmt` | Run `scalafmtAll` |
| `re-scale build publish-local [--module M] [--jvm/--js/--native/--all]` | Publish to local Maven |
| `re-scale build kill-sbt` | Shut down the sbt server |
| `re-scale test unit [--module M] [--jvm/--js/--native/--all] [--only SUITE]` | Run unit tests |
| `re-scale test verify` | Compile every module on every platform (JVM × JS × Native) |
| `re-scale enforce shortcuts [--src DIRS] [--file F] [--covenanted]` | Scan for shortcut/stub markers |
| `re-scale enforce stale-stubs [--src DIRS]` | Two-pass scan for stale "not yet ported" comments |
| `re-scale enforce verify --file <path> \| --all` | Re-verify covenanted file(s) |
| `re-scale enforce skip-policy [list \| add <path> <tool>]` | Manage the skip-policy allow list |
| `re-scale enforce compare --port <scala> --source <java\|dart> [--strict]` | Cross-language method-set + body comparison |
| `re-scale git status/diff/log/blame/branch/tags` | Git read-only |
| `re-scale git stage/commit/push` | Git write |
| `re-scale git gh pr list/view/diff/checks` | GitHub PR operations |
| `re-scale git gh issue list/view` | GitHub issues |
| `re-scale db migration list/get/set/stats` | Migration database |
| `re-scale db issues list/add/resolve/stats` | Issues database |
| `re-scale db audit list/get/set/stats` | Audit database |
| `re-scale db merge --target <tsv> --source <tsv> [--strategy ...]` | Cross-branch TSV reconciliation |
| `re-scale proc list [--kind sbt\|java\|metals] [--dir DIR]` | List sbt/java/metals processes with cwd |
| `re-scale proc kill --pid N \| --kind ... --dir DIR` | Targeted process termination |
| `re-scale doctor [--ci]` | Run `.rescale/doctor.yaml` bootstrap steps |
| `re-scale runner <name> [--mode MODE] [args...]` | Dispatch a runner from `.rescale/runners.yaml` |

Use `re-scale db` for all migration/issues/audit queries — never read TSVs by hand.

## Bash Restrictions

These are conventions; the `re-scale-hooks` plugin that would enforce them
is not enabled here, because its default rules deny `git rebase`, `rm` and
pipes the rebase-only workflow needs. Only `re-scale`, `sbt --client`,
`git`, `cargo`, `npm`, `npx`, and `scala-cli` are used directly. All other
commands are avoided or replaced by dedicated tools:

- **Denied**: `python`/`python3`, `kill`/`pkill`, `rm -rf`, `sbt` (without `--client`)
- **Redirected to tools**: `grep`→Grep, `find`/`ls`→Glob, `cat`/`head`/`tail`→Read, `sed`/`awk`→Edit
- **Use `re-scale`** for builds, tests, git, process management, enforcement, and database queries
- **Use dedicated tools** (`Grep`, `Glob`, `Read`, `Edit`) for code search and file operations

Per-project rule overrides for that hook live at `.rescale/claude-hooks.yaml`.

## Skill Dispatch Rules

Load the relevant skill when working on specific areas:

| Context | Skill to load |
|---------|---------------|
| Converting a Java/Dart/Ruby file to Scala | `/re-scale-porting:re-scale-porting-guide-conversion`, then `/guide-conversion` (SSG rules) |
| Code style, license headers, formatting | `/re-scale-porting:re-scale-porting-guide-code-style` + `docs/contributing/code-style.md` |
| Replacing return/break/continue | `/re-scale-porting:re-scale-porting-guide-control-flow` |
| Nullable patterns, null safety | `/re-scale-porting:re-scale-porting-guide-nullable` + `docs/contributing/nullable-guide.md` |
| Source→SSG class/package renames | `/guide-type-mappings` |
| Post-conversion verification | `/re-scale-porting:re-scale-porting-guide-verification` + `docs/contributing/verification-checklist.md` |
| sbt build config, projectMatrix | `/arch-build` |
| Cross-platform settings | `/arch-cross-platform` |
| Regex cross-platform (re2/JS) | `/guide-regex` |
| Auditing a file | `/re-scale-porting:re-scale-porting-audit-file <path>` |
| Auditing a package | `/re-scale-porting:re-scale-porting-audit-package <pkg>` |
| Migration progress | `/re-scale-porting:re-scale-porting-check-progress` |
| Finding code issues | `/re-scale-porting:re-scale-porting-find-issues` |

## Conversion Guides

- [Java conversion rules](docs/contributing/conversion-rules-java.md) — Java→Scala 3 (flexmark, liqp)
- [Dart conversion rules](docs/contributing/conversion-rules-dart.md) — Dart→Scala 3 (dart-sass)
- [Ruby conversion rules](docs/contributing/conversion-rules-ruby.md) — Ruby→Scala 3 (jekyll-minifier)
- [Type mappings](docs/contributing/type-mappings.md) — package/class renames per library
- [Code style](docs/contributing/code-style.md) — license header template, formatting
- [Nullable guide](docs/contributing/nullable-guide.md) — `Nullable[A]` opaque type
- [Control flow guide](docs/contributing/control-flow-guide.md) — `boundary`/`break` patterns
- [Verification checklist](docs/contributing/verification-checklist.md) — post-conversion checks
- [Cross-platform regex](docs/contributing/cross-platform-regex.md) — re2/JS regex limitations and workarounds

## Source Reference

Path mappings for each library:

| Library | Original Path | SSG Path |
|---------|--------------|----------|
| flexmark-java | `original-src/flexmark-java/<module>/src/main/java/com/vladsch/flexmark/` | `ssg-md/src/main/scala/ssg/md/` |
| liqp | `original-src/liqp/src/main/java/liqp/` | `ssg-liquid/src/main/scala/ssg/liquid/` |
| dart-sass | `original-src/dart-sass/lib/src/` | `ssg-sass/src/main/scala/ssg/sass/` |
| jekyll-minifier | `original-src/jekyll-minifier/lib/` | `ssg-minify/src/main/scala/ssg/minify/` |
| terser | `original-src/terser/lib/` | `ssg-js/src/main/scala/ssg/js/` |
| KaTeX | `original-src/katex/src/` | `ssg-katex/src/main/scala/ssg/katex/` |
| Mermaid | `original-src/mermaid/packages/mermaid/src/` | `ssg-mermaid/src/main/scala/ssg/mermaid/` |
| rough.js | `original-src/roughjs/src/` | `ssg-graphs-commons/src/main/scala/ssg/graphs/commons/rough/` |
| path-data-parser | `original-src/path-data-parser/src/` | `ssg-graphs-commons/src/main/scala/ssg/graphs/commons/rough/pathdata/` |
| points-on-curve | `original-src/points-on-curve/src/` | `ssg-graphs-commons/src/main/scala/ssg/graphs/commons/rough/curve/` |
| points-on-path | `original-src/points-on-path/src/` | `ssg-graphs-commons/src/main/scala/ssg/graphs/commons/rough/curve/` |
| hachure-fill | `original-src/hachure-fill/src/` | `ssg-graphs-commons/src/main/scala/ssg/graphs/commons/rough/fillers/` |

`ssg-highlight` wraps tree-sitter via FFI (not a source-level port) and has
no original-src mapping. `ssg-commons` contains SSG-native shared utilities.
`ssg-graphs-commons` contains graph layout algorithms (dagre, spring, circular,
radial) and SVG infrastructure extracted from ssg-mermaid, shared by ssg-mermaid
and ssg-graphviz; it also hosts the rough.js port (`commons/rough/`, vendored at
`original-src/roughjs` v4.6.6) that powers Mermaid's `look=handDrawn` sketch
rendering (ISS-1204). `ssg-graphviz` implements DOT language parsing and rendering
(not a port of an external library — original SSG implementation).

**Never fetch from GitHub** — always use the local submodule copies.

## Audit System

Per-file audit trail comparing every SSG Scala file against its original source.
Each audited file gets a `Migration notes:` block in its header comment.

- **Commands**: `/re-scale-porting:re-scale-porting-audit-file <path>`, `/re-scale-porting:re-scale-porting-audit-package <pkg>`, `/re-scale-porting:re-scale-porting-audit-status`
- **Database**: `re-scale db audit stats`, `re-scale db audit list --package <pkg>`
- **Statuses**: `pass`, `minor_issues`, `major_issues`
- **In-file notes**: `Renames`, `Convention`, `Idiom`, `Audited` date

## Porting Workflow: Implementer + Auditor Loop

All porting work MUST use the **implement → audit → fix → re-audit** loop.
Never consider porting work "done" after a single implementation pass.
Use the `re-scale-porting:port-implementer` and `re-scale-porting:port-auditor`
agents (from the `re-scale-porting` plugin) to execute this workflow.

### The loop

```
1. IMPLEMENTER: Port the file/module
   → Compile, test, report metrics

2. AUDITOR: Compare original vs port
   → Produce findings report with specific action items
   → Create/reopen issues for each discrepancy

3. ORCHESTRATOR (you): Review auditor report
   → If verdict is PASS: done, commit
   → If verdict is FAIL/NEEDS REWORK: send findings to implementer

4. IMPLEMENTER: Address each finding (mandatory, not suggestions)
   → Compile, test, report what changed

5. AUDITOR: Re-audit (verify findings were actually fixed)
   → Repeat until PASS
```

### When to use this workflow

- Porting a new file from original source
- Filling gaps in a partially-ported file
- Any task where the deliverable is "make the Scala code match the original"

### When NOT to use this workflow

- Bug fixes in already-ported code
- Adding tests
- Build/config changes
- Documentation

## Documentation

| Path | Content |
|------|---------|
| `docs/contributing/` | Conversion guides per language, code style, tooling |
| `docs/architecture/` | Build structure, cross-platform settings, module design |
| `.rescale/data/` | TSV databases (migration, issues, audit, skip-policy, sass-spec-baseline, port-tasks) |
