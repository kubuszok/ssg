# Landing adapter

`scripts/landing-adapter.py` owns SSG pin parsing and build gates for the generic landing controller. It performs no push, PR update, merge, rebase or commit. Python 3.9 or newer is sufficient. The initial integration run must stop before any push.

Invoke it with one operation argument (`describe`, `version`, `repin`, `gate`, `publish-local`), one schema-version-1 JSON request on stdin, and read one JSON object from stdout. Diagnostics go to stderr; any nonzero exit is a failed operation. Use argument arrays, never shell-evaluate request values.

Every request requires `schema_version: 1`, absolute `checkout`, and `head` equal to that checkout's full current commit. `describe` is read-only and reports dynamic `pins`, `pin_paths`, exact `required_checks`, toolchain, workflows and `version_lock_satisfied`. SSG release publishing runs on master pushes, not PRs; its `Publish Snapshot` check is separate from the PR CI requirements.

The four owned pin keys are `balticporter-engine`, `balticporter-frontend-ts`, `balticporter-runtime`, and `lls`. The first three must use one version; `lls` has its own upstream-consumer version. Their paths are `project/plugins.sbt`, `build.sbt`, and `project/Versions.scala`. Runtime has two explicit declarations which must agree. Parsing refuses missing, duplicated or inconsistent declarations rather than substituting version text globally.

`repin` additionally requires `pins` and `expected_pins` with exactly those four keys, plus `adapter_options: {"runtime_policy": "align"}`. It edits only the named declarations, preserving other dependency versions. The controller signs a commit afterward. A complete pending repin may be reused on retry; unrelated dirty or untracked sources stop it. A partially interrupted repin stops for inspection rather than guessing how to repair the tree.

`gate` and `publish-local` additionally require:

- `mode`: `local` or `central`;
- `dependencies`: configured node IDs mapped to objects with captured full `head` and `version`; both the engine version and independent `lls` version must be represented;
- absolute `artifacts_dir`, outside source paths or under ignored `target/`;
- `sdkman_launcher`: trusted executable argv prefix, supplied by configuration, such as `["/absolute/path/to/sbt-sdkman.sh"]`;
- `adapter_options.runtime_policy`: `align`, and `adapter_options.dependency_nodes`: `{"engine": "<configured producer node ID>", "lls": "<configured base-consumer node ID>"}`; the IDs must be distinct and their captured versions must match the corresponding actual pins;
- `ivy_home`: an absolute isolated Ivy home; local batch proof uses the shared private publication home, while central proof uses a separate empty local-artifact home.

The launcher is called as `prefix + ["--ivy-home", ivy_home, checkout, one_command_string]`. It must source SDKMAN, select the checkout's committed `.sdkmanrc`, scope Ivy selection internally, and execute `sbt --client`. SSG pins `java=25.0.2-zulu`. Memory options belong in `.jvmopts`; the adapter does not inject caller environment prefixes or edit source/build options while running a gate. A conflicting `.jvmopts` Ivy home is rejected. Both modes require a clean captured commit, including untracked sources, and the engine/frontend/runtime version lock. Central mode refuses same-version artifacts in its isolated Ivy home or Maven local instead of accepting local publication as remote proof. Repository override JVM options are rejected. The user's default Ivy home is never selected or modified.

Before each owned version/gate/publication task, the adapter shuts down a surviving server through the same launcher and Ivy flags. A process killed during local proof can otherwise leave a server whose local Ivy state would survive a later Central-mode client. Final `shutdown` remains in a `finally` path, including failure. This operation is authorized only for the configured dedicated owned clone; never point the adapter at an ordinary checkout or another owner's server. The gate runs the full committed `verifyLocal` alias, checks HEAD and cleanliness again, and requires `target/local-verification` to name that head.

Gate evidence includes `platforms: ["jvm", "js", "native"]`, the full log, body census and a test census from fresh platform/module XML reports. It verifies named testcase counts, failures and errors, requires all three TS modules on every platform, and refuses unexplained compiled modules with no fresh report. Native cases are counted only from actual XML testcase entries; suites remain separate. The native alias's intentional untested `ssg` and `ssg-highlight` modules are recorded as exclusions. Legacy cross-platform log/class census attribution is not used.

The body census reads `target/balticporter/<module>/report/` for graphs-commons, KaTeX and JS. It requires the current engine marker, the expected reference denominator, unique member rows, and copies the original reports into evidence. Reference reasons and individual translator-refusal reasons are distinct counts. Safety refusals may lower translated counts; the adapter does not reward a larger count.

`version` is the trusted `version_argv` entry point. It accepts the common checkout/head/SDKMAN fields, requires a clean commit, runs `show ssg/version` for an actual published project, and returns `{head, version}` from normal build-derived dynver output, with optional `artifacts_dir` for its log (default ignored `target/landing-adapter`). The one snapshot version must be explicit and unambiguous. It shuts down its owned server and rechecks source identity. The controller must resolve the consumer version after the final signed repin commit, because that commit changes dynver.

`publish-local` additionally requires that captured `version`. It probes `show ssg/version` again and fails before publishing on mismatch. It then runs the explicit scoped aggregate task `root/publishLocal`, with no version override. The project ID is `root` (`lazy val root` in `build.sbt`), while `ssg-root` is its display name. Consumer dynver versions such as `0.3.0-N-gabcdef-SNAPSHOT` remain distinct from the engine's full-hash snapshot. The operation shuts down its server, checks all 42 published SSG platform coordinates and their exact POM identities, and returns artifact objects containing `group`, `artifact`, `version`, `pom`, and `jar`. It requires the run-private Ivy home and never clears, replaces or publishes to the user's Ivy home. The controller owns private-local versus remote proof and downstream repins.

The exact sbt-kubuszok 0.2.6 source installs per-project GitVersioning with `git.useGitDescribe := true`, while build-scope versioning can return a different SHA form. sbt-git 2.2.0 prefers override, release tag, described version, then commit version; its date fallback means Git version data was unavailable. The adapter probes a published project, preserves that normal version, and does not accept timestamps or apply the engine's private hash override. `ci-release` queues `+publishSigned` without a different CI version algorithm; all POMs must match the captured project version.

Publication atomically saves `ssg-publication.json` under `artifacts_dir` before returning, with the input identity and every POM/JAR digest. A retry validates that receipt, rechecks normal dynver, and reconciles without republishing. Changed hashes or inputs stop it. Before the first publish it claims only absent exact target-version directories in a durable attempt marker. A matching interrupted attempt preserves its partial directories in a unique `ivy_home/landing-archives/` directory before retrying into empty version directories. Archive progress is persisted so an interrupted archive can resume. Foreign or unmarked existing version directories are never moved or overwritten. Use a new evidence directory for a different source/configuration identity.

Configure the generic node's engine dependency binding to the first three pin keys and its base-consumer binding to `lls`. Missing or unsupported upstream proof must stop the run. Configuration must capture the adapter, launcher and final build-option identities. Provisional private-local configuration is not evidence that a different final central-mode commit passed; remove scratch settings, commit intended changes and run the canonical gate again.

Offline tests use temporary git sources and a fake SDKMAN launcher:

```sh
python3 -m unittest discover -s scripts/tests -p test_landing_adapter.py -v
```

They launch no JVMs or network operations. Real artifact resolution, generation and platform builds belong to the subsequent parent-run integration gate.

Windows `setup-scala` explicitly provisions external `unzip` before the unchanged Coursier setup-action 3.0.3 when the runner lacks it. Its [deployed ZIP extraction code](https://github.com/coursier/setup-action/blob/v3.0.3/dist/index.js#L23408-L23415) invokes unzip for both the ordinary Windows launcher and the ARM64 JVM distribution. The shared SGE/LLS step installs the verified [Chocolatey Info-ZIP package](https://community.chocolatey.org/packages/unzip) only when missing, checks the installation exit code, resolves the executable and runs `unzip -v`. Action/JDK/API versions remain unchanged. Actual Windows execution is a refreshed CI requirement; local validation covers workflow lint and YAML structure.
