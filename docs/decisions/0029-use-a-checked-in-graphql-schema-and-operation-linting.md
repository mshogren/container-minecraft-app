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
* Operation names should satisfy the shared lint preset's naming convention
  rather than requiring a permanent override. Four `Get*` operations were
  initially exempted from the rule and renamed in #3389 so the override could
  be removed.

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
* **Operations-recommended preset, naming rule on** — the shared
  `flat/operations-recommended` config (32 rules) is used. Its
  `@graphql-eslint/naming-convention` forbids the `Get` prefix, which
  initially failed four of the eight operation names; those four were renamed
  in #3389 and the override was removed, so all 32 preset rules are active.
  `flat/operations-all` is rejected as noise (alphabetize,
  match-document-filename); `flat/schema-recommended` is used for the schema
  file itself (below).
* **No operation linting** — cheapest, but leaves typos to runtime; rejected.

The shared `flat/operations-recommended` rules are spread into the
`**/*.graphql` config block in `app/eslint.config.js` with no overrides; all
32 rules, including `@graphql-eslint/naming-convention`, are active.

The schema file itself is linted with the shared `flat/schema-recommended`
preset (20 rules) in a `api/schema.graphql` block in `app/eslint.config.js`,
run from the repo root as `npm run lint:schema` and in the `test-app` CI job.
That block excludes the schema file from the app's `**/*.graphql` operations
block and turns `prettier/prettier` off for it. One schema rule remains
turned off: `strict-id-in-types` (`Image`, `Port`, `ServerError`, `ServerSuccess`
and `Volume` are value objects without an `id`). #3388 resolved the other two:
`naming-convention` by renaming the GraphQL enums `StatusEnum`/`TypeEnum` to
`Status`/`Type`, and `no-typename-prefix` by renaming `Port.port` to
`Port.containerPort`. The remaining 19 rules, including `require-description`
and `no-unreachable-types`, pass on the existing schema.

### Generated response types (implemented in Story #3382)

Two codegen routes were measured:

* **Path A — `typescript` + `typescript-operations` (types only): does not
  compile.** With the versions fetched on 2026-12-09, the operations plugin
  re-emits every enum definition, producing `TS2567 Enum declarations can only
  merge with namespace or other enum declarations` / `TS2451 Cannot redeclare
  block-scoped variable 'StatusEnum'`, in every enum mode (default,
  `enumsAsTypes`, `enumsAsConst`) and with or without `typed-document-node`.
* **Path B — `client-preset` with `enumType: 'const'` and `gqlTagName: 'gql'`:
  works and is the chosen route.** On the 2026-12-09 probe it generated 4 files /
  279 lines in 1.79 s (on this branch, with `@graphql-codegen/cli` 8.0.1 and
  `@graphql-codegen/client-preset` 7.0.1, it generates 4 files / 291 lines in
  1.79 s); enum keys stay `Curseforge` / `Available`;
  `enumType: 'const'` keeps `getEnumKeyByEnumValue` working (`enumsAsTypes`
  breaks it with TS2693); alias migration of the hand-written interfaces to the
  generated types caused exactly four `tsc` errors in three files
  (`ServerAddCurse.tsx`, `ServerDetails.tsx`, `Servers.tsx`), fixed with two
  edits in two files (`ServerAddCurse.tsx`: `thumbnailUrl` nullable into
  `<img src>`, fixed with `?? undefined`; `utils.tsx`: `formatDate` takes
  `string` instead of `Date`), after which `tsc`, `vite build` (18.5 s), 54/54
  tests and lint were clean. Committing `app/src/gql/**` keeps
  the Docker build and fresh clones working without a generation step, with CI
  regenerating and diffing it. Full call-site typed-document migration was
  deferred as a larger option (~18–22 h versus ~6–10 h for aliases) and later
  implemented in #3384 (below).

## Decision Outcome

Chosen option: **checked-in `api/schema.graphql` with a drift check, plus
`@graphql-eslint/eslint-plugin` 5.0.0 with the shared `flat/operations-recommended` (operations) and `flat/schema-recommended` (schema) presets.** Also
**commit `app/src/gql/**` generated by `client-preset` with `enumType: 'const'`**
(Story #3382).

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
  blocks the processor emits) spreads `graphqlPlugin.configs['flat/operations-recommended'].rules`;
  the `naming-convention` override that was initially needed was removed in
  #3389 after renaming the four `Get*` operations.
* `app/eslint.config.js` also has an `api/schema.graphql` block that spreads
  `graphqlPlugin.configs['flat/schema-recommended'].rules`; initially
  `naming-convention`, `strict-id-in-types` and `no-typename-prefix` were
  turned off (and `prettier/prettier` off for that file). #3388 removed the
  first and third overrides, leaving only `strict-id-in-types` off. Root script
  `npm run lint:schema` runs ESLint from the repo root with that config, and
  the `test-app` job calls that script after `npm run lint -w app`.
* Operation names were left unchanged at this point (`GetServers`,
  `GetServerById`, `GetModpacks`, `GetVersions` were renamed in #3389).

Implemented in Story #3382:

* `app/package.json` adds `@graphql-codegen/cli` `8.0.1`,
  `@graphql-codegen/client-preset` `7.0.1` (exact versions, latest on npm at
  implementation time) and `@graphql-typed-document-node/core` `3.3.0` (imported
  directly by the generated files, so declared rather than left transitive);
  `npm run codegen -w app` runs `graphql-codegen --config codegen.ts`.
* `app/codegen.ts`: schema `../api/schema.graphql`, documents
  `['src/**/*.{ts,tsx}', '!src/gql/**']`, output `./src/gql/` with the `client`
  preset, `presetConfig: { gqlTagName: 'gql' }`, and `scalars:
  { DateTime: 'string' }`, `strictScalars: true`, `enumType: 'const'`,
  `useTypeImports: true`.
* `app/src/gql/**` is committed (4 files: `fragment-masking.ts`, `gql.ts`,
  `graphql.ts`, `index.ts`) and is not yet imported by app code.
* `test-app` has a `check generated graphql types are current` step: it removes
  `app/src/gql`, runs `npm run codegen -w app`, and fails if
  `git status --porcelain -- app/src/gql` is non-empty, printing the status, the
  diff and the `npm run codegen -w app` fix command. Removing the directory
  first is what makes a committed file the generator no longer emits show as a
  deletion; a generated file that was never committed shows as untracked.
* Exclusions for `src/gql/**`: global ESLint ignores in `app/eslint.config.js`
  (the `api/schema.graphql` schema block and the operations block still run),
  `!src/gql/**` in `app/graphql.config.js` documents and `app/codegen.ts`,
  `!src/gql/**` in `app/stryker.conf.json`, a generated-path exclusion in
  `app/scripts/mutation-diff.ts` with a unit test in
  `mutation-diff.test.ts`, `src/gql/**` in `app/vite.config.ts` coverage exclude,
  `app/src/gql/**` in `codecov.yml` `ignore`, `src/gql/` in
  `app/.prettierignore` (so Prettier/lint-staged leaves generated output
  unchanged), and `app/src/gql/** linguist-generated=true` in `.gitattributes`.
* `renovate.json` groups `@graphql-codegen/*` packages in a `graphql-codegen`
  group under the existing npm rule; automerge behaviour is unchanged (Bazeia
  decision: grouped bumps keep automerge, and if a bump changes generated
  output the drift check holds the PR until regenerated by hand).
* `app/README.md` (new) documents running codegen, fixing drift, and not
  hand-editing `app/src/gql/`; `api/README.md` keeps only the schema-export
  note and top-level `README.md` is unchanged (Bazeia decision).

Implemented in Story #3383:

* `app/src/ServerQueries.tsx`, `ModpackQueries.tsx` and `VersionQueries.tsx`
  now alias generated response and mutation-variable types imported with
  `import type` from `./gql/graphql`; exported names used by components are
  unchanged, `ServerData.volume` and `ModpackInstanceData` are gone, and
  `AddVanillaServerInput`, `AddCurseforgeServerInput` and `ServerIdInput` alias
  the generated `...MutationVariables` types.
* `ServerType` and `ServerStatus` re-export the generated `TypeEnum` and
  `StatusEnum` const objects from `./gql/graphql` (renamed to `Type`/`Status`
  in #3388); this adds the six server
  types from #3355 (Folia, Neoforge, Paper, Purpur, Quilt, Spigot) so
  `ServerDetails` labels all 10 types instead of rendering blank for them.
* Occurrences of the generated `DateTime` strings are converted at the call
  sites with `formatDate(new Date(x))` in `Servers.tsx` and
  `ServerDetails.tsx`. `app/src/utils.tsx` `formatDate` now returns
  `date.toLocaleString('en-CA')` directly instead of round-tripping through
  `Date.parse(date.toString())`, which turned year 0001 into 2001 (Bazeia
  review overrode the earlier constraint to leave `utils.tsx` unchanged).
  `ModpackData.thumbnailUrl` is now `string | null` and `ServerAddCurse`
  renders no `<img>` when it is absent. Tests cover a modpack with and without
  a thumbnail; the ServerDetails/Servers test fixtures were left unchanged
  (they are passed as `unknown` mocks). Per review, the year-0001 call-site
  tests and the 10-server-type `it.each` label test were removed, and no tests
  were added to lift the mutation score; the threshold is not lowered. No
  generated `gql()` tag or typed document was imported at this point; the urql
  `gql` literals were later moved to `.graphql` sources in #3384.
* `app/scripts/mutation-diff.ts` now filters Stryker's report `files` to the
  changed-files list before summarising, so entries restored from main's
  incremental cache in `reports/stryker-incremental.json` cannot dilute the
  changed-file score; a unit test covers a low-scoring cached file alongside
  the changed file.
* Measured on this branch: 80/80 tests pass; coverage 93.93% statements
  (325/346) and 94.83% lines (312/329); fresh scoped Stryker on the seven
  changed hand-written files (`ServerQueries`, `ModpackQueries`,
  `VersionQueries`, `ServerAddCurse`, `ServerDetails`, `Servers`, `utils`)
  scored 133/233 detected (57.08%: ServerQueries 8/14, ModpackQueries 0/3,
  VersionQueries 2/3, ServerAddCurse 57/86, ServerDetails 34/42, Servers 9/11,
  utils 23/74), below the 60% mutation gate because newly included `utils`
  scores 31.1%; the gate was not lowered and tests were not added to lift it
  (Bazeia decision to merge with the gate red). `npm run build -w app` and
  `npm run lint -w app` pass.

Implemented in #3389:

* Renamed the four non-compliant operations: `GetServers` -> `Servers`,
  `GetServerById` -> `ServerById`, `GetModpacks` -> `Modpacks`, `GetVersions` ->
  `Versions`. Mutation names were already compliant and unchanged, as were the
  `useGet*` hook names. `npm run codegen -w app` regenerated `app/src/gql/**`
  with `ServersQuery`/`ServersDocument`, `ServerByIdQuery`/`ServerByIdDocument`,
  `ModpacksQuery`/`ModpacksDocument` and `VersionsQuery`/`VersionsDocument`;
  the three query modules import the new type names.
* Removed `@graphql-eslint/naming-convention: 'off'` from the operations
  `**/*.graphql` block in `app/eslint.config.js`; the `api/schema.graphql`
  block's override was resolved separately in #3388. All 32
  `operations-recommended` rules are active and `npm run lint -w app` and
  `npm run lint:schema` pass.
* Planted `query GetBad { versions }` in a temporary `.tsx` file makes
  `npm run lint -w app` exit 1 with `Query "GetBad" should not have "Get"
  prefix` (`@graphql-eslint/naming-convention`); removed after the proof.
* Measured: 80/80 tests pass, coverage 93.93% statements (325/346) and 94.83%
  lines (312/329), `npm run build -w app` (21.30 s) passes, and fresh scoped
  Stryker on the three changed query modules scored 10/20 detected (50.00%:
  ServerQueries 8/14, ModpackQueries 0/3, VersionQueries 2/3), below the 60%
  mutation gate (unchanged, no tests added to lift it per Bazeia).

Implemented in #3384 (option B):

* The eight operation source definitions moved out of the TS `gql` literals
  into `app/src/ServerQueries.graphql`, `ModpackQueries.graphql` and
  `VersionQueries.graphql`; `app/codegen.ts` and `app/graphql.config.js`
  documents now point at `src/**/*.graphql`. The operations block in
  `app/eslint.config.js` lints those files directly, and the now-unneeded
  `graphqlPlugin.processor` block for `src/**/*.{ts,tsx}` was removed. A
  planted `query ZzBad { bogusField }` `.graphql` file fails
  `npm run lint -w app` with `@graphql-eslint/fields-on-correct-type`,
  confirming directory linting covers `.graphql` files.
* The eight wrapper hooks and `GET_*` constants were removed, and all three
  query modules were deleted: `ServerQueries.tsx`, `ModpackQueries.tsx` and
  `VersionQueries.tsx`. What remained was moved to where it is used:
  `ServerStatus`/`ServerType` are imported as `StatusEnum`/`TypeEnum` aliases
  from `./gql/graphql` in `Servers.tsx` and `ServerDetails.tsx` (renamed to
  `Status`/`Type` in #3388), `ModpackData`
  lives in `ServerAddCurse.tsx`, `ServerError` is derived in
  `GraphQLComponents.tsx`, and the mutation data/variable aliases are the
  generated `...Mutation`/`...MutationVariables` types imported directly by
  `ServerDetails.tsx`, `ServerAddVanilla.tsx` and `ServerAddCurse.tsx`.
  Components call urql directly with generated named documents
  (`ServersDocument`, `ServerByIdDocument`, `ModpacksDocument`,
  `VersionsDocument`, `AddVanillaServerDocument`,
  `AddCurseforgeServerDocument`, `StartServerDocument`, `StopServerDocument`)
  imported from `./gql/graphql`; nothing imports the `./gql` barrel or calls the
  generated `gql()` function. Query call-site `as UseQueryArgs` /
  `as AnyVariables` / `as ServerIdInput` casts were removed, missing route
  `serverId` is handled as `serverId ?? ''`, and `GraphQLComponent` callers use
  the concrete generated query and variables types. Result-state
  `UseMutationState` casts and `GraphQLComponents.tsx` behaviour are unchanged
  (its only edit is the local `ServerError` type and its type import).
* `npm run codegen -w app` regenerated only `app/src/gql/gql.ts` (its literal
  key is now per `.graphql` source); `graphql.ts` documents and types are
  unchanged.
* Bundle: baseline `index-*.js` 395.51 kB (gzip 120.92 kB, map 2015.05 kB),
  after 402.23 kB (gzip 121.06 kB, map 2018.20 kB): +6.72 kB raw (+1.70%),
  +0.14 kB gzip. The bundle contains the eight used operation ASTs and none of
  the `gql.ts` literal documents map or generated `gql()` function.
* Measured: 80/80 tests pass; coverage 93.80% statements (303/323) and 94.77%
  lines (290/306), slightly below the previous 93.93%/94.83% because the
  removed, fully covered wrapper lines left the denominator; `npm run lint -w app`,
  `npm run lint:schema` and `npm run build -w app` (20.86 s) pass. Fresh scoped
  Stryker on the five changed hand-written files scored 193/267 detected
  (72.28%: ServerAddCurse 57/84, ServerAddVanilla 29/47, ServerDetails 35/53,
  Servers 10/13, GraphQLComponents 62/70; the three query modules are deleted),
  above the 60% gate.

Implemented in #3388:

Renaming the schema types/fields is a breaking API change; the app is the only
consumer and is updated in the same change.

* `api/cma/server/model.py` changes the Strawberry enum names `TypeEnum` ->
  `Type` and `StatusEnum` -> `Status` (Python class names and the unrelated
  pydantic `TypeEnum` in `version/model.py` are unchanged).
  `api/cma/server/port.py` exposes the field as `containerPort` (the Python
  attribute stays `port`, descriptions kept); its declaration was moved ahead
  of `hostPort` so `graphql-schema-linter`'s `type-fields-sorted-alphabetically`
  rule passes.
* `app/src/ServerQueries.graphql` selects `hostPort containerPort` in both
  port selections; `Servers.tsx` imports `Status as ServerStatus`, and
  `ServerDetails.tsx` imports `Status as ServerStatus` and `Type as ServerType`.
* `api/export-schema.sh` regenerated `api/schema.graphql` (Port field rename and
  reorder, Status/Type enum renames; 4 changed hunks, no other formatting) and
  `npm run codegen -w app` regenerated `app/src/gql/gql.ts` and `graphql.ts`
  (`Status`/`Type` consts and `containerPort`); both regenerations are
  idempotent. `api/lint-schema.sh` reports 0 errors.
* `app/eslint.config.js` `api/schema.graphql` block now turns off only
  `strict-id-in-types` (plus `prettier/prettier`); `naming-convention` and
  `no-typename-prefix` overrides were removed and `npm run lint:schema` exits
  0.
* Measured: api `uv run pytest -q` 74 passed, 2 skipped; app 91/91 tests pass;
  coverage 94.33% statements (300/318) and 95.34% lines (287/301);
  `npm run lint -w app` and `npm run build -w app` (21.69 s) pass; fresh scoped
  Stryker on the changed mutable app files scored 45/66 detected (68.18%:
  Servers 10/13, ServerDetails 35/53), above the 60% gate.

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
  * bogus field `bogusField` added to `Versions` (then named `GetVersions`):
    `npm run lint -w app` exits 1 with `Cannot query field "bogusField" on
    type "Query"` (`@graphql-eslint/fields-on-correct-type`), and
    `npm run build -w app` exits 1 with the same finding via
    `vite-plugin-checker`.
  * duplicate `query Versions` (then `GetVersions`) in a second `.tsx` file:
    lint exits 1 with `Operation named "Versions" already defined in: ...`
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
* **Shared presets on this branch:** `flat/operations-recommended` (all 32
  rules active after #3389 removed the `naming-convention` override) has 0
  findings on `npm run lint -w app`, and the planted `scalar-leafs` query still
  fails lint. On the existing
  `api/schema.graphql`, `flat/schema-recommended` alone reported 8 errors from
  the three then-disabled rules (`strict-id-in-types` on `Image`, `Port`,
  `ServerError`, `ServerSuccess`, `Volume`; `no-typename-prefix` on
  `Port.port`; `naming-convention` on `StatusEnum`, `TypeEnum`); #3388 removed
  the `no-typename-prefix` and `naming-convention` findings by renaming, leaving
  only `strict-id-in-types` off, and `npm run lint:schema` exits 0. Adding an
  undocumented, unreachable
  `type ZzProbe { x: String }` to the schema makes `npm run lint:schema` exit 1
  with `@graphql-eslint/no-unreachable-types`.
* **Codegen on this branch:** with `@graphql-codegen/cli` 8.0.1 and
  `@graphql-codegen/client-preset` 7.0.1, `npm run codegen -w app` exits 0 in
  1.79 s and writes 4 files / 291 lines to `app/src/gql/`. Output checks:
  `DateTime` maps to `string` (`created`/`started`), `hostPort` is
  `number | null`, `thumbnailUrl` is `string | null`, `Status` and `Type`
  (formerly `StatusEnum`/`TypeEnum`) are `as const` objects with
  `Curseforge`/`Available` keys, and the
  `gql()` overloads are keyed on the literal operation text. Regenerating leaves
  the working tree unchanged (SHA-256 of all four files identical); `tsc` and
  `npm run build -w app` pass with the generated files included but unimported
  (`tsc` includes `./src`), `npm run lint -w app` and `npm run lint:schema` exit
  0, and `npm run test:coverage -w app` passes 73/73 tests with coverage still
  reporting the hand-written 352 statements (generated files excluded).
* **Drift-check proofs on this branch** (each reverted): modifying a committed
  generated file, adding a generated file that was never committed, and leaving
  a committed generated file that codegen did not re-emit each make the
  `rm -rf app/src/gql && npm run codegen -w app && git status --porcelain --
  app/src/gql` step non-empty and fail with the fix command; with the tree
  clean it exits 0. `mutableFiles` drops `app/src/gql/*` (unit test covers
  `graphql.ts` and `fragment-masking.ts`).
* **Not verified locally:** the Docker image build (the `release` job's Docker
  and Cypress runs cover it) and GitHub Actions wiring; the Docker `COPY`,
  `paths-filter`, codegen-drift step and `renovate.json` grouping are reasoned
  from the workflow/config and have not been executed in CI here.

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
* Response types are derived from the checked-in schema and committed, so
  editors, fresh clones and the Docker build see the exact generated types
  without a generation step, and a schema/operation change that would alter them
  fails the `test-app` drift check.

Bad, because

* Three lint passes touch GraphQL: `graphql-schema-linter` in `test-api`,
  graphql-eslint's `flat/schema-recommended` on `api/schema.graphql`, and
  graphql-eslint's `flat/operations-recommended` on the app's `.graphql`
  operations.
  The schema pass turns only `strict-id-in-types` off (plus `prettier/prettier`
  for the file) to fit the existing api schema, and overlaps
  `graphql-schema-linter` on some style checks.
* The build's `vite-plugin-checker` and the `npm run lint` command each load
  the schema in their own process (no second schema parse within a process,
  but the two commands do not share one).
* A strawberry-graphql bump that changes exported SDL formatting makes the
  drift check fail until `api/export-schema.sh` is run and the result
  committed.
* Generated `app/src/gql/**` files are excluded from ESLint, Prettier, Stryker,
  mutation-diff, coverage and Codecov, so changes to generator versions can
  churn committed output without affecting the quality gates; the drift check is
  what keeps that output honest.
* A renovate bump that changes generated output (including lockfile maintenance)
  leaves the PR red until someone runs `npm run codegen -w app` by hand; mnbot
  does not push to renovate branches.
* ESLint 10 compatibility of graphql-eslint is not exercised by the plugin's
  own CI.

## Links

* [ADR-0003](0003-implement-a-graphql-endpoint.md) — Implement a GraphQL endpoint
* [ADR-0008](0008-use-strawberry-as-framework-for-graphql.md) — Use Strawberry as framework for GraphQL
* [ADR-0020](0020-use-urql-as-graphql-client-library-for-app.md) — Use URQL as GraphQL client library for app
* [ADR-0018](0018-use-vite-as-bundler-for-app.md) — Use Vite as bundler for app
* Implementation: `api/export-schema.sh`, `api/schema.graphql`, `api/lint-schema.sh`, `.github/workflows/image.yml`, `Dockerfile`, `app/graphql.config.js`, `app/eslint.config.js`
