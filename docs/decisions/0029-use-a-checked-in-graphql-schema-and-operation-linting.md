# Use a checked-in GraphQL schema with drift check and operation linting

* Status: accepted
* Date: 2027-01-01 (evidence measured 2026-12-09)

## Context and Problem Statement

The app defines eight GraphQL operations as `gql` template literals in three
query modules (`app/src/ServerQueries.tsx`, `ModpackQueries.tsx`,
`VersionQueries.tsx`) and pairs them with hand-written TypeScript interfaces.
Nothing compares those operations or interfaces to the schema the api serves.
The api exports its SDL only to lint it in `test-api` and throw it away:

```sh
uv run strawberry export-schema main | npx graphql-schema-linter -s -e relay-page-info-spec
```

So a typo in a selection, an unknown argument, a wrong value literal or a
removed field is invisible until runtime. Where should the schema live so both
the app and CI can check operations against it, and what should the app lint
against it?

The two gaps are separate:

* **Operations** are GraphQL, and `@graphql-eslint/eslint-plugin` can validate
  them against the schema.
* **Response types** are hand-written TypeScript interfaces. `tsc` and ESLint
  cannot compare them to the schema; only code generation can (the follow-up
  story; the winning route is recorded below so the choice is not lost).

Concrete drift in the app at the time of measurement (2026-12-09):
`ServerData.volume` is typed `VolumeData[]` while the schema field is `volumes`
(so the interface field never arrives and nothing reads it);
`PortData.hostPort` and `ModpackData.thumbnailUrl` are typed non-null while the
schema has nullable `Int` and `String`; `ServerData.created` and `started` are
typed `Date` while `DateTime` arrives over the wire as an ISO string.

## Decision Drivers

* The app lint runs in CI, in editors and in the Docker build, where no api
  process is running and no schema artifact has been published.
* A stale schema silently weakens the linter, so the schema's freshness must be
  checked by CI rather than assumed.
* The schema is already exported from one Strawberry target (`cma.schema`) by
  `api/lint-schema.sh`; CI used `main` instead, so the two could disagree.
* Adding tooling must not change what ships and must stay small enough for this
  repository's size.
* Existing operation names (`GetServers`, `GetServerById`, `GetModpacks`,
  `GetVersions`) are not to be renamed for a linter preset.

## Considered Options

### How the schema reaches the app

| Option | How it works | Failure mode when the api schema changes | Verdict |
|---|---|---|---|
| **(a) Checked-in SDL + drift check** | `api/export-schema.sh` writes `api/schema.graphql`; `test-api` re-exports to a temp file and diffs it; the app lints from the repository copy | Drift fails `test-api` with a readable diff and the fix command | **Chosen** |
| **(b) CI artifact between jobs** | `test-api` exports, uploads an artifact; `test-app` downloads it | Silent: the `app` path filter matches only `app/**` changes, so an app-only PR runs with no schema artifact | Rejected: changes job topology, breaks api/app independence, release job needs it too |
| **(c) Live introspection** | codegen/lint points at `http://localhost:8000/graphql` | Never stale, but only when the api is running; CI's node job has no python service or health check | Rejected for CI (usable as a local convenience) |
| **(d) Published package/asset** | publish a versioned schema from `release`, pin it in the app | Silent staleness by design: the app builds against whichever version it pinned | Rejected: publish step, second package, registry credentials in the Docker build |

Notes that decided (a):

* **Path filter trap.** `image.yml`'s `changes` job filters `app` on `app/**`,
  `package.json` and `package-lock.json` only. A schema-only change touches
  `api/schema.graphql`, which runs `test-api` but would not run `test-app`'s
  lint/build. `api/schema.graphql` must be in the `app` filter.
* **Docker COPY trap.** The `node-deps` stage copies `package.json`,
  `package-lock.json`, `app/package.json` and `app/`, then runs
  `npm run build --workspace app`. `vite-plugin-checker` runs ESLint during the
  build, and ESLint now reads `../api/schema.graphql`; without a `COPY` of the
  schema into that stage the build fails. `COPY api/schema.graphql
  ./api/schema.graphql` was added before the build. (`.dockerignore` currently
  has no leading `*`, so its `!` allowlist excludes nothing; an explicit
  `!api/schema.graphql` was added anyway to document the intent.)
* **Strawberry upgrades.** Exporting the same schema with a newer strawberry can
  change description wrapping or field order. The drift check will fail on
  `strawberry-graphql` bumps until the schema is regenerated and committed;
  that is the check working.
* **No artifact dependency.** The checked-in file works offline in a fresh
  clone, in editors and in the Docker build.

### Operation linting

* **`@graphql-eslint/eslint-plugin` 5.0.0** — validates GraphQL operations
  against an SDL file: unknown field on the type you selected, unknown or
  missing arguments, wrong value literals, undefined/unused variables, unknown
  type/fragment names, duplicate fields, duplicate operation names, deprecated
  fields. It plucks `gql` templates with `@babel/parser` (the app's `urql`
  import is recognised), and works with ESLint 10 via its peer range and the
  `context.getSourceCode` fix in 4.4.1.
* **Operations-recommended preset, with its naming rule off** — the shared
  `flat/operations-recommended` config (32 rules) is used and
  `@graphql-eslint/naming-convention` is turned off: its
  `forbiddenPrefixes: ['Get']` fails four of this app's eight existing
  operation names, and renaming them would add churn for no safety. All other
  preset rules run (31 active), and none flags the existing operations.
  `flat/operations-all` is rejected as noise (alphabetize,
  match-document-filename); `flat/schema-recommended` is used for the schema
  file itself (below).
* **No operation linting** — cheapest, but leaves typos to runtime; rejected.

The shared `flat/operations-recommended` rules are spread into the
`**/*.graphql` config block in `app/eslint.config.js`; only
`@graphql-eslint/naming-convention` is overridden to `off`.

The schema file itself is linted with the shared `flat/schema-recommended`
preset (20 rules) in a `api/schema.graphql` block in `app/eslint.config.js`,
run from the repo root as `npm run lint:schema` and in the `test-app` CI job.
That block excludes the schema file from the app's `**/*.graphql` operations
block and turns `prettier/prettier` off for it. Three schema rules are turned
off because their findings on the existing api schema would need breaking API
renames: `strict-id-in-types` (`Image`, `Port`, `ServerError`, `ServerSuccess`
and `Volume` are value objects without an `id`), `no-typename-prefix` (field
`Port.port`) and `naming-convention` (`StatusEnum`, `TypeEnum`). The remaining
17 rules, including `require-description` and `no-unreachable-types`, pass on
the existing schema. Follow-up bug #3388 tracks fixing these schema names and
removing the three overrides.

### Generated response types (follow-up story, not in this change)

Two codegen routes were measured:

* **Path A — `typescript` + `typescript-operations` (types only): does not
  compile.** With the versions fetched on 2026-12-09, the operations plugin
  re-emits every enum definition, producing `TS2567 Enum declarations can only
  merge with namespace or other enum declarations` / `TS2451 Cannot redeclare
  block-scoped variable 'StatusEnum'`, in every enum mode (default,
  `enumsAsTypes`, `enumsAsConst`) and with or without `typed-document-node`.
* **Path B — `client-preset` with `enumType: 'const'` and `gqlTagName: 'gql'`:
  works, and is the chosen route for the follow-up story.** It generated 4
  files / 279 lines in 1.79 s; enum keys stay `Curseforge` / `Available`;
  `enumType: 'const'` keeps `getEnumKeyByEnumValue` working (`enumsAsTypes`
  breaks it with TS2693); alias migration of the hand-written interfaces to the
  generated types caused exactly four `tsc` errors in three files
  (`ServerAddCurse.tsx`, `ServerDetails.tsx`, `Servers.tsx`), fixed with two
  edits in two files (`ServerAddCurse.tsx`: `thumbnailUrl` nullable into
  `<img src>`, fixed with `?? undefined`; `utils.tsx`: `formatDate` takes
  `string` instead of `Date`), after which `tsc`, `vite build` (18.5 s), 54/54
  tests and lint were clean. Committing `app/src/gql/**` keeps
  the Docker build and fresh clones working without a generation step, with CI
  regenerating and diffing it. Full call-site typed-document migration is a
  separate, larger option (~18–22 h versus ~6–10 h for aliases) and is not
  decided here.

## Decision Outcome

Chosen option: **checked-in `api/schema.graphql` with a drift check, plus
`@graphql-eslint/eslint-plugin` 5.0.0 with the shared `flat/operations-recommended` (operations) and `flat/schema-recommended` (schema) presets.** For the
follow-up codegen story: **commit `app/src/gql/**` generated by `client-preset`
with `enumType: 'const'`**.

Implemented in this change (Story #3380):

* `api/export-schema.sh` exports `cma.schema` and writes `api/schema.graphql`
  atomically (temp file in `api/`, `mv` only after strawberry succeeds, so a
  failed export never truncates the committed schema). It is executable.
* `api/lint-schema.sh` and the `test-api` schema-lint step both use
  `cma.schema` (CI previously used `main`).
* `test-api` has a `check the checked-in schema is current` step: re-export to
  `mktemp`, `diff -u schema.graphql "$tmp"`, print the diff and the
  `api/export-schema.sh` fix command, and fail on drift.
* `api/schema.graphql` is in the `app` filter of the `changes` job in
  `.github/workflows/image.yml`.
* `Dockerfile` `node-deps` stage copies `api/schema.graphql` before
  `npm run build --workspace app`; `.dockerignore` names it explicitly.
* `app/package.json` adds `@graphql-eslint/eslint-plugin` `5.0.0` (exact, like
  the rest of the app's dev dependencies) and the lockfile is updated.
* `app/graphql.config.js` points at `../api/schema.graphql` with
  `documents: 'src/**/*.{ts,tsx}'` (required: the fragment and cross-file
  unique-operation-name rules abort without a documents glob).
* `app/eslint.config.js`: the existing config object is scoped to
  `**/*.{js,jsx,ts,tsx}`; a processor block runs `graphqlPlugin.processor` over
  `src/**/*.{ts,tsx}`; a `**/*.graphql` block (the virtual `document.graphql`
  blocks the processor emits) spreads `graphqlPlugin.configs['flat/operations-recommended'].rules`
  with `@graphql-eslint/naming-convention` turned off.
* `app/eslint.config.js` also has an `api/schema.graphql` block that spreads
  `graphqlPlugin.configs['flat/schema-recommended'].rules`, with
  `naming-convention`, `strict-id-in-types` and `no-typename-prefix` turned
  off (and `prettier/prettier` off for that file). Root script
  `npm run lint:schema` runs ESLint from the repo root with that config, and
  the `test-app` job calls that script after `npm run lint -w app`.
* Operation names were not changed.

### Measured evidence (2026-12-09, repeated on this branch)

* **Schema export:** `uv sync --locked --no-dev` + `strawberry export-schema`
  produced a 221-line schema in 5.5 s on the 2026-12-09 probe; on this branch
  (strawberry-graphql 0.351.0) it is 239 lines and `api/export-schema.sh` takes
  1.1 s in the dev container. `api/lint-schema.sh` reports `0 errors detected`.
* **Install/tool cost:** `npm ci` 25.7 s; adding the plugin with
  `npm install -w app --save-dev` 9.6 s; the plugin pulls `graphql-config` 6,
  `@graphql-tools/*`, `@babel/parser`/`traverse`, `fast-glob` into the app's
  devDependencies.
* **Two `graphql` majors:** the app declares `graphql` 17.x (`17.2.0` on this
  branch), while hoisted root `node_modules/graphql` is 16.16.0 (required by
  `graphql-schema-linter@3.0.1`). The plugin resolves the hoisted 16.16.0;
  harmless because an SDL file is version-agnostic, but do not assume the app's
  major is what tools load.
* **ESLint 10:** graphql-eslint 5.0.0 (published 2026-11-23, node >=22.18.0,
  peers `eslint >=8.44.0`, `graphql ^16 || ^17`) works on the repo's ESLint
  10.17.0; its own development still targets ESLint 9.22.0, so compatibility
  rests on the peer range and the 4.4.1 `getSourceCode` fix.
* **Lint cost:** `eslint src/` went from 5.2 s to 6.1 s (~17%) on the probe host;
  graphql-config is loaded once per process. Lint is clean on the existing
  eight operations.
* **Dec 9 probe planted errors:** a bogus field, an unknown argument, a wrong
  value literal (`page: "0"` where `Int` is expected), a wrong variable type
  passed into an `ID!` argument, an unused variable, a duplicate operation name
  across two `.tsx` files, and a `@deprecated` field were all reported by
  graphql-eslint 5.0.0 on ESLint 10.16.0 and mapped back to the `.tsx` source
  line; `vite-plugin-checker` propagated a planted bogus field into a failing
  `npm run build`.
* **Planted-error proofs on this branch** (each temporary edit reverted after):
  * bogus field `bogusField` added to `GetVersions`: `npm run lint -w app`
    exits 1 with `Cannot query field "bogusField" on type "Query"`
    (`@graphql-eslint/fields-on-correct-type`), and `npm run build -w app`
    exits 1 with the same finding via `vite-plugin-checker`.
  * duplicate `query GetVersions` in a second `.tsx` file: lint exits 1 with
    `Operation named "GetVersions" already defined in: ...`
    (`@graphql-eslint/unique-operation-name`) on both files, and build exits 1
    with the same finding.
  * object field with no selection (`query ZzNoSelection { servers }`): lint
    exits 1 with `Field "servers" of type "[Server!]!" must have a selection of
    subfields` (`@graphql-eslint/scalar-leafs`), and build exits 1 with the
    same finding via `vite-plugin-checker`.
  * unknown directive (`query ZzDirective @nope { versions }`): lint exits 1
    with `Unknown directive "@nope"` (`@graphql-eslint/known-directives`).
  * a changed Python field description without re-export: the re-export+diff
    step exits 1 and prints the one-line diff plus the
    `api/export-schema.sh` fix command; with the tree clean the diff exits 0.
* **Shared presets on this branch:** `flat/operations-recommended` (31 active
  rules after `naming-convention` off) has 0 findings on `npm run lint -w app`,
  and the planted `scalar-leafs` query still fails lint. On the existing
  `api/schema.graphql`, `flat/schema-recommended` alone reports 8 errors from
  the three disabled rules (`strict-id-in-types` on `Image`, `Port`,
  `ServerError`, `ServerSuccess`, `Volume`; `no-typename-prefix` on
  `Port.port`; `naming-convention` on `StatusEnum`, `TypeEnum`); with those
  off, `npm run lint:schema` exits 0. Adding an undocumented, unreachable
  `type ZzProbe { x: String }` to the schema makes `npm run lint:schema` exit 1
  with `@graphql-eslint/no-unreachable-types`.
* **Not verified locally:** the Docker image build (the `release` job's Docker
  and Cypress runs cover it) and GitHub Actions wiring; the Docker `COPY` and
  `paths-filter` changes are reasoned from the workflow and Dockerfile and have
  not been executed in CI here.

## Consequences

Good, because

* Invalid operations fail `npm run lint`, the vite build and editors before
  reaching runtime, against the exact schema the api serves.
* The first `@deprecated` field in the api becomes a lint error instead of a
  surprise.
* Schema drift between the api and the app is visible in `test-api`, and the
  checked-in file works offline in fresh clones, editors and Docker builds.
* `cma.schema` is the single export target for `lint-schema.sh`, CI linting and
  the checked-in artefact.

Bad, because

* Three lint passes touch GraphQL: `graphql-schema-linter` in `test-api`,
  graphql-eslint's `flat/schema-recommended` on `api/schema.graphql`, and
  graphql-eslint's `flat/operations-recommended` on the app's gql literals.
  The schema pass turns three rules off to fit the existing api schema, and
  overlaps `graphql-schema-linter` on some style checks.
* The build's `vite-plugin-checker` and the `npm run lint` command each load
  the schema in their own process (no second schema parse within a process,
  but the two commands do not share one).
* A strawberry-graphql bump that changes exported SDL formatting makes the
  drift check fail until `api/export-schema.sh` is run and the result
  committed.
* Hand-written response interfaces are still unchecked by this change; the
  generated-types story is what closes that gap.
* ESLint 10 compatibility of graphql-eslint is not exercised by the plugin's
  own CI.

## Links

* [ADR-0003](0003-implement-a-graphql-endpoint.md) — Implement a GraphQL endpoint
* [ADR-0008](0008-use-strawberry-as-framework-for-graphql.md) — Use Strawberry as framework for GraphQL
* [ADR-0020](0020-use-urql-as-graphql-client-library-for-app.md) — Use URQL as GraphQL client library for app
* [ADR-0018](0018-use-vite-as-bundler-for-app.md) — Use Vite as bundler for app
* Implementation: `api/export-schema.sh`, `api/schema.graphql`, `api/lint-schema.sh`, `.github/workflows/image.yml`, `Dockerfile`, `app/graphql.config.js`, `app/eslint.config.js`
