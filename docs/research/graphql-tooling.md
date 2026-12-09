# GraphQL tooling: linting operations, generating types

**Research note, 2026-12-09.** Not an ADR — if one of the options here gets picked, it becomes
ADR-0028 (see `docs/decisions/template.md`). This branch adds this document only: no app, api, CI
or dependency changes.

The first version of this note was read-only: this repository at `master`, the tools' published
documentation, their source, and npm registry metadata fetched on 2026-12-09. **It has since been
executed** (§6), so corrections where reading turned out to be wrong are marked **Measured**.

**Measured, 2026-12-09 18:43 UTC:** a throwaway worktree of this branch (`ffd5452a`);
`uv sync --locked --no-dev` + `strawberry export-schema` → a 221-line `api/schema.graphql` in 5.5 s;
`npm ci` in 25.7 s; then graphql-eslint 5.0.0 and codegen for real, on a host limited to 2 CPUs.
Two corrections matter: **the §2.4 config crashes ESLint as written**, and **§3.4's path A does not
compile** — the client preset is the route that works (aliasing still only costs four type errors).

---

## TL;DR

- The hole is real, but it is not "the queries are unchecked". It is that **the app's data types
  are assertions, not derivations**: `useQuery<ServerListData>` tells TypeScript to trust a
  hand-written interface, and nothing compares that interface to the schema. `tsc` cannot, ESLint
  cannot, and neither can graphql-eslint, because the interfaces are TypeScript, not GraphQL (§1).
- `@graphql-eslint/eslint-plugin@5.0.0` lints the **operations**: unknown field on the type you
  selected, unknown or missing arguments, wrong value literals, undefined and unused variables,
  deprecated fields. It does not touch the interfaces. Worth having; ~4 h; its recommended preset
  fights four of this repo's operation names out of the box (§2). **Measured:** all eight operations
  are valid, so there is nothing to fix — the work is the SDL artefact, the config and CI.
- `@graphql-codegen/cli@8.0.0` derives the types from the SDL and is the only one of the two that
  fixes the drift — but **`typescript` + `typescript-operations` (path A) does not compile**: it
  emits every enum twice (§3.4, **measured**). The route that works is **`client-preset`** with
  `enumType: 'const'`, aliasing the existing interface names to generated ones: no `gql` literal
  changes, four `tsc` errors in two files to fix, ~6–10 h (§3.5).
- The full `client-preset` migration (one typed `graphql()` tag, no `useQuery<T>` generics) is
  ~18–22 h, touches 7 files plus the wrapper hooks, and buys ergonomics more than safety. Decide it
  separately, later (§3.5).
- Either way the schema must become **a file in the repository**. Check in `api/schema.graphql`,
  drift-check it in the existing `test-api` job, and add that path to the `app` path filter.
  Artifacts between jobs, live introspection and a published package all cost more than they buy
  at this size (§4).

---

## 1. What the app does today, and where the hole is

Facts from `master` (2026-12-09):

- Eight operations in three files: `app/src/ServerQueries.tsx` (2 queries, 4 mutations),
  `ModpackQueries.tsx` (1), `VersionQueries.tsx` (1). All are `gql` template literals imported from
  `urql`, all named.
- Beside them, hand-written types: `ServerData`, `ServerListData`, `ServerInstanceData`,
  `ModpackData`, `ModpackListData`, `VersionListData`, and input types. Seven files reference them.
- They are passed to urql as generics: `useQuery<ServerListData>({ query: GET_SERVERS })`,
  `useMutation<StartServer, ServerIdInput>(START_SERVER)`.
- Meanwhile `app/package.json` has `graphql` 17.1.0, `urql` 5.0.5, `typescript` 6.0.3,
  `eslint` 10.16.0, `typescript-eslint` 8.75.0, `vite` 8.4.2, and `vite-plugin-checker` runs
  `eslint "./src/**/*.{ts,tsx}"` inside `vite dev` and `vite build`.
- The api (`api/cma`, strawberry 0.345.0) exports its SDL **only to lint it**:
  `uv run strawberry export-schema main | npx graphql-schema-linter -s -e relay-page-info-spec`
  (`.github/workflows/image.yml`, `api/lint-schema.sh`). No SDL artefact is kept anywhere.

So the schema is generated in CI, checked for style, and thrown away; and the app's idea of every
response is a hand-written interface that nothing verifies. Concretely, in today's code:

- `ServerData.volume: VolumeData[]` — the schema has `volumes`, not `volume`
  (`api/cma/server/schema.py`). The query asks for `volumes`, no component ever reads it, and the
  interface's `volume` never arrives. Dead, wrong, unnoticed.
- `PortData.hostPort: number` — the schema says `hostPort: Int`, nullable (`Optional[int]` in
  `api/cma/server/port.py`). The app promises a number that may be null; `ServerDetails` survives
  only because it writes `p.hostPort ? ... : ''`.
- `ModpackData.thumbnailUrl: string` — schema says `String`, nullable (`Optional[str]`). It goes
  straight into `<img src={modpack.thumbnailUrl}>` (`ServerAddCurse.tsx`), so a null modpack
  thumbnail renders an `<img>` with no source.
- `ServerData.created: Date` and `started: Date` — `DateTime` arrives as an ISO string;
  `formatDate(date: Date)` is handed a string and works by accident because it does
  `new Date(Date.parse(date.toString()))`.
- Where the types do not fit, the app casts: `items: [{} as ModpackData]` (`ServerAddCurse.tsx`),
  `variables: { serverId } as AnyVariables` (`ServerDetails.tsx`), `data as never`
  (`GraphQLComponents.tsx`). `tsc` checks that a cast is well formed, not that the data matches it.

**Which tool catches what, for these five cases:** graphql-eslint would have caught *none* — the
queries themselves are valid. Codegen makes all five true: two become compile errors
(`thumbnailUrl` in an `img src`, `created`/`started` going into `formatDate(date: Date)`), one gets
an honest `number | null` that the existing `p.hostPort ? … : ''` guard already handles, and one
(`volume`) simply disappears from the derived type because nothing reads it. That asymmetry is the
reason to treat the two tools as separate decisions rather than one bundle.

---

## 2. graphql-eslint

### 2.1 Version, support, dependencies

Fetched 2026-12-09 from `https://registry.npmjs.org/@graphql-eslint/eslint-plugin/latest`:

- **5.0.0**, published 2026-11-23.
- `engines.node >= 22.18.0` (was `>=18` before 5.0.0). CI uses node 26; the Dockerfile uses
  `node:26`. Fine.
- Peers: `eslint >= 8.44.0`, `graphql ^16 || ^17`, optional `@apollo/subgraph ^2.16.0`,
  optional `json-schema-to-ts ^3` (nothing else to install for non-federation use).
- Depends on `graphql-config ^6`, `@graphql-tools/graphql-tag-pluck ^9.0.10`,
  `@graphql-tools/code-file-loader ^9.1.2`, `@graphql-tools/utils ^13.2.2`, `fast-glob`, `debug`.
- 5.0.0 is the "graphql v17 + `@graphql-tools/*` 9/13 + `graphql-config` 6" release. The repo's
  `graphql` 17.1.0 is inside the peer range.

**ESLint 10:** supported by peer range, and the known ESLint 10 crash was fixed in 4.4.1
(2026-08-03: *"Fix `TypeError: context.getSourceCode is not a function` when running with ESLint
v10 … `context.getSourceCode()` was deprecated in ESLint v8.40 and removed in v10"*). One honest
caveat: the plugin's own repository still develops against **eslint 9.22.0** in its root
`devDependencies`, so ESLint 10 compatibility rests on the peer range plus that one fix, not on
their CI. Nothing else in the changelog between 4.4.x and 5.0.0 mentions ESLint 10.

Note the repo already carries two `graphql` majors: `app/node_modules/graphql` 17.1.0 (the app's
direct dependency) and a hoisted `node_modules/graphql` 16.15.0 that exists because
`graphql-schema-linter@3.0.1` peers on `^15 || ^16`. **Measured:** putting the plugin in
`app/package.json` does *not* make it resolve the app's 17 — npm hoists it beside `@graphql-eslint`
at the root, and every tool installed in the probe resolved 16.15.0. No conflict appeared (the
plugin validates against whichever `graphql` it loaded, and an SDL file is version-agnostic), so
this is harmless; the earlier sentence was wrong.

### 2.2 How it finds `gql` in `.tsx` — and why it needs no TypeScript parser

This is the part people get wrong, so it is worth being precise; it is all in the published
tarball (`package/esm/processor.js`, `@graphql-tools/graphql-tag-pluck@9.0.11`):

- You register `processor: graphqlPlugin.processor` for the code files. `preprocess()` takes the
  file's text and runs `gqlPluckFromCodeStringSync` over it.
- The pluck parses with **`@babel/parser`**, not with `@typescript-eslint/parser` — for `.tsx` it
  enables the `typescript` and `jsx` Babel plugins. So the TypeScript parser is irrelevant here;
  the file only has to parse as Babel-TSX, which the app's files do.
- The `urql` module is in pluck's default `modules` list, and `gql`/`graphql` are in
  `globalGqlIdentifierName`, so `import { gql } from 'urql'` is recognised by name and by module.
  (If it were neither, the rule set would silently see zero documents — see the failure modes.)
- Each plucked template becomes a **virtual block literally named `document.graphql`**, with a
  line offset back into the `.tsx`. The processor returns `[...blocks, code]`, so the original file
  is still linted by the normal TypeScript rules. Since the block is named `document.graphql`, the
  `**/*.graphql` config object is what applies to it.

### 2.3 How the schema is provided

In v4 and later, **`parserOptions.schema` and `parserOptions.documents` were removed** — the
parser throws a hard error on those keys:

> `` `parserOptions.schema` was removed in graphql-eslint@4. Use physical graphql-config for setting
> schema and documents or `parserOptions.graphQLConfig` for programmatic usage. ``

(from `packages/plugin/src/parser.js`, `LEGACY_PARSER_OPTIONS_KEYS`). Most blog posts and older
answers show the removed form, so expect that error if you follow them. Three supported routes:

1. A physical **`graphql.config.js`** — found by cosmiconfig from the process CWD. Also read by the
   VS Code GraphQL extension and by graphql-codegen, which is the reason to prefer it.
2. **`parserOptions.graphQLConfig: { schema: '…' }`** — same loaders, no extra file, but the path
   is resolved relative to CWD (in this repo: `app/`, since `npm run lint -w app`, `lint-staged`
   and `vite-plugin-checker` all run there).
3. **`parserOptions.schemaSdl`** — an inline SDL string (added in 4.4.0), e.g.
   `readFileSync(new URL('../api/schema.graphql', import.meta.url), 'utf8')`. No graphql-config
   involved at all; the least machinery if you only ever have one schema.

Schema sources can be a `.graphql` file, a glob, a `.json` introspection result, or a **URL** —
the last one is a trap for CI (see §4c).

### 2.4 What a flat-config addition looks like here

The current `app/eslint.config.js` has exactly one config object and it **has no `files` key**, so
it applies to every file ESLint sees — including the virtual `document.graphql` blocks. Left that
way, the TypeScript, React, a11y and import-x rules in it can run over the GraphQL AST the
processor emits (React and import-x rules expect ESTree shapes; some throw on GraphQL nodes).
Scope the existing object first — it is a one-line change, and it is the fiddly part of the
integration.

**Measured:** it is not required. With the existing object left unscoped, `npm run lint` stayed
clean and a planted bogus field was still caught; the virtual `document.graphql` block does inherit
all 643 rules, including 39 `@typescript-eslint/*` and the React ones (`eslint --print-config` shows
it), and nothing threw. Treat the scoping as preventive, not as a prerequisite.

```js
// app/eslint.config.js — additions only, existing contents unchanged
import graphqlPlugin from '@graphql-eslint/eslint-plugin';

export default defineConfig([
  js.configs.recommended,
  typescriptEslint.configs.recommended,
  // …unchanged: prettier, eslintReact, reactHooks, jsxA11y, importPlugin

  {
    // the existing object, with one line added: it used to match every file,
    // which included the virtual document.graphql blocks below
    files: ['**/*.{js,jsx,ts,tsx}'],
    languageOptions: { /* unchanged: tsParser, globals.browser, jsx */ },
    rules: { /* unchanged */ },
    settings: { /* unchanged */ },
  },

  {
    // pluck gql`` templates out of the app's code files
    // (add '!src/gql/**' once codegen output lands there, §3.4)
    files: ['src/**/*.{ts,tsx}'],
    processor: graphqlPlugin.processor,
  },

  {
    // the virtual blocks are named document.graphql, so **/*.graphql matches them
    files: ['**/*.graphql'],
    languageOptions: { parser: graphqlPlugin.parser },
    plugins: { '@graphql-eslint': graphqlPlugin },
    rules: {
      // graphql-js validation, schema-aware — the core value
      '@graphql-eslint/fields-on-correct-type': 'error',
      '@graphql-eslint/known-argument-names': 'error',
      '@graphql-eslint/provided-required-arguments': 'error',
      '@graphql-eslint/known-type-names': 'error',
      '@graphql-eslint/value-literals-of-correct-type': 'error',
      '@graphql-eslint/variables-are-input-types': 'error',
      '@graphql-eslint/variables-in-allowed-position': 'error',
      '@graphql-eslint/no-undefined-variables': 'error',
      '@graphql-eslint/no-unused-variables': 'error',
      '@graphql-eslint/known-fragment-names': 'error',
      '@graphql-eslint/no-unused-fragments': 'error',
      '@graphql-eslint/no-fragment-cycles': 'error',
      // hygiene that costs nothing here (all 8 operations are named)
      '@graphql-eslint/no-anonymous-operations': 'error',
      '@graphql-eslint/unique-operation-name': 'error',
      '@graphql-eslint/no-duplicate-fields': 'error',
      // pays off the first time the api deprecates something
      '@graphql-eslint/no-deprecated': 'error',
    },
  },
]);
```

and next to it, one new file — the schema pointer (route 1 above):

```js
// app/graphql.config.js
export default {
  schema: '../api/schema.graphql',
  // required: the fragment rules (no-unused-fragments, no-fragment-cycles,
  // known-fragment-names) and cross-file unique-operation-name need a documents
  // glob. Without it ESLint aborts: "Rule no-unused-fragments requires
  // graphql-config 'documents' field to be set and loaded."
  documents: 'src/**/*.{ts,tsx}',
};
```

If you would rather not add the file, drop it and put
`parserOptions: { graphQLConfig: { schema: '../api/schema.graphql' } }` in the `**/*.graphql`
object. Both work; the file is also what the editor extension picks up.

One caveat on the snippet: the shared presets above it (`js.configs.recommended`,
`typescriptEslint.configs.recommended`, the React and import-x configs) may also apply to the virtual
`document.graphql`, depending on whether they carry their own `files` globs. If the first lint run
reports TypeScript or React findings *inside* a `document.graphql` block, that is the symptom — scope
those config objects too, or turn their rules off for `**/*.graphql`.

### 2.5 Rules that pay, rules that are noise

Spreading `graphqlPlugin.configs['flat/operations-recommended'].rules` is the documented starting
point. In *this* repo it immediately fails on four operation names, because that config includes:

```js
'@graphql-eslint/naming-convention': ['error', {
  OperationDefinition: {
    style: 'PascalCase',
    forbiddenPrefixes: ['Query', 'Mutation', 'Subscription', 'Get'],
    forbiddenSuffixes: ['Query', 'Mutation', 'Subscription'],
  },
}]
```

`GetServers`, `GetServerById`, `GetModpacks`, `GetVersions` all start with `Get`. Either rename
them or override the rule (`forbiddenPrefixes: []`); do not take the preset as-is.

- **Worth the noise:** `fields-on-correct-type` (unknown field on a known type — this is the one
  that catches a typo like `volume` *inside a query*), `known-argument-names`,
  `provided-required-arguments`, `value-literals-of-correct-type` (`page: "0"` versus `page: 0`,
  a bad enum literal), `no-undefined-variables` / `no-unused-variables` (a declared `$search` that
  was never wired into the body is silent today), `variables-in-allowed-position`,
  `variables-are-input-types`, `known-type-names`, `no-duplicate-fields`.
- **Dormant until you need them:** `no-deprecated` (the schema has no `@deprecated` yet — this rule
  is the whole reason to have a linter before the first deprecation), `known-fragment-names`,
  `no-unused-fragments`, `no-fragment-cycles` (there are no fragments).
- **Noise here:** `naming-convention` (above), `match-document-filename` and `alphabetize` (from
  `flat/operations-all` — there are no `.graphql` document files and no alphabetical convention;
  pure churn), `selection-set-depth` (`maxDepth: 7` is arbitrary for this app), `no-hashtag-description`,
  and the whole schema-side family (`require-description`, `description-style`, `input-name`,
  `relay-*`). The schema already goes through `graphql-schema-linter` in the api job; running a
  second schema linter in the app will only produce disagreements.

### 2.6 Costs and failure modes

- **Silent no-op.** If plucking throws — an unparseable template, an odd interpolation — the
  processor `console.error`s and returns the plain file: zero findings, no failure, green lint.
  Same if a file contains none of the keywords `gql`, `graphql`, `GraphQL`. Lint output being green
  therefore does not prove the documents were seen; check once by planting a bogus field.
- **Stale schema, false confidence.** The linter is only as right as `api/schema.graphql`. Without
  a drift check (§4a) the app can lint clean against a schema the api no longer serves.
- **The interfaces are still unchecked.** Nothing in this rule set looks at `ServerData`.
  Cross-checking hand-written types against the schema is not what graphql-eslint does.
- **The `files` scoping.** Reported elsewhere as producing bizarre findings (TypeScript rules on
  GraphQL nodes) or crashes; **measured here as unnecessary** — unscoped, the lint was clean and a
  planted error was caught (§2.4). Keep it as insurance, not as a required step.
- **Two linters, two caches.** `npm run lint -w app` and `vite-plugin-checker` both run ESLint, so
  every dev save pays for a pluck + schema load twice. `graphql-config` is loaded once per process
  (module-level memo in the processor), so the schema parse is not repeated; **measured cost:
  `eslint src/` 5.2 s → 6.1 s (+15%)**, not 2×. Generated files need `ignores: ['src/gql/**']`
  or it is ~9 s.
- **Dependency weight.** It pulls `graphql-config`, `@babel/parser`, `@babel/traverse`,
  `@graphql-tools/*` into the app's dev dependencies. Not huge, not nothing.
- **It will not tell you that your *selection* is wrong.** Asking for fewer fields than a component
  reads (or more than it uses, like `volumes`) is invisible to it.

---

## 3. graphql-codegen

### 3.1 Versions

Fetched 2026-12-09:

- `@graphql-codegen/cli` — **8.0.0**, published 2026-11-07. Breaking changes in 8: `graphql` peer
  is now `^16.0.0 || ^17.0.0` (14/15 dropped), node `>= 22.18.0`, `emitLegacyCommonJSImports`
  removed in favour of `importExtension`, `@graphql-tools/*` moved to their 9/13 majors (and
  `code-file-loader@9` now extracts `#graphql`-marked templates by default, which is worth knowing
  — files with such comments can suddenly produce documents). Config is loaded with `jiti`, so
  `codegen.ts` needs no `ts-node`.
- `@graphql-codegen/typescript` — **7.0.1**
- `@graphql-codegen/typescript-operations` — **7.0.4**
- `@graphql-codegen/typed-document-node` — **8.0.0**
- `@graphql-codegen/client-preset` — **7.0.1**
- `@graphql-codegen/typescript-urql` — **6.0.1** (peer `graphql-tag ^2`)

The majors are not aligned (cli 8, typescript 7, typed-document-node 8). That is normal for this
project; pin the exact versions you install and let renovate move them, but expect the generated
files to churn when any of them bump — renovate already automerges minor/patch `npm` updates
`before 6am`, so generated-code churn will land unattended. Consider a `packageRule` that keeps
the codegen packages in one group with automerge off.

### 3.2 Which plugin set

Three shapes, in increasing order of change:

1. **`typescript` + `typescript-operations`** — schema types plus a type per operation
   (`GetServersQuery`, `GetServersQueryVariables`, `StartServerMutation`, …). No runtime change at
   all: you keep `gql` literals and `useQuery<T>` generics, and simply import the generated types.
   **Measured: this pair does not compile** (every enum is emitted twice) — see §3.4.
2. **+ `typed-document-node`** — also emits `GetServersDocument: TypedDocumentNode<GetServersQuery,
   GetServersQueryVariables>`. urql 5 accepts these: `DocumentInput<Result, Variables> = string |
   DocumentNode | TypedDocumentNode<Result, Variables>` and
   `useQuery<Data, Variables extends AnyVariables>(query: DocumentInput<Data, Variables>)`, so
   `useQuery(GetServersDocument)` infers data *and* variables and the explicit generic can go.
3. **`client-preset`** — everything above plus a generated `graphql()` (or `gql()`, see
   `gqlTagName`) function whose overloads are keyed on the **literal source text**:

   ```ts
   export function gql(source: string): unknown;
   export function gql(source: "\n  query GetServers {\n    servers {\n …"): typeof GetServersDocument;
   ```

   It keeps fragment masking (`fragment-masking.ts`), an `Exact<T>` helper and an `index.ts`
   barrel. This is the one that makes the operation literal itself the source of truth.

**`typescript-urql` is not the right tool here.** It generates `useXQuery` hooks in the style of
urql 2/3 and requires `graphql-tag` as an extra peer; this app wraps hooks by hand in
`*Queries.tsx` and passes `UseQueryArgs`, so it would generate code you would then delete.

`client-preset`'s `documentMode` is worth knowing but probably not worth using: the default emits
document ASTs typed as `TypedDocumentNode`; `documentMode: 'string'` emits `TypedDocumentString`
for a smaller bundle (urql accepts a string `DocumentInput`, so it works). The app is a
`vite-plugin-singlefile` build of a small admin UI — measure before caring.

### 3.3 Scalars and enums

**Scalars.** The only custom scalar is `DateTime` (strawberry's mapping for `datetime`, used by
`created` and `started`); `ID`, `String`, `Int` are built-in and map to `string`/`number` as usual.
Three honest choices:

- `scalars: { DateTime: 'string' }` — matches the wire format. `formatDate` must then take
  `string` (one-line change in `app/src/utils.tsx`, and the two call sites keep working). This is
  the truthful mapping.
- `scalars: { DateTime: 'Date' }` — keeps today's types and today's lie; a `Date` that is really a
  string fails the first time someone calls a `Date` method on it.
- A branded `type IsoDateTime = string & { readonly __brand: 'IsoDateTime' }` plus one parse at the
  edge (where the response is consumed) — the smallest honest version, a bit more typing.

**Do** set `strictScalars: true`. The shared visitor already types an unknown scalar as `unknown`
(`defaultScalarType`, documented `@default unknown` in `base-visitor.ts`), which is at least honest —
but `unknown` travels quietly and only falls over where it is consumed. `strictScalars` fails
codegen instead, so the day someone adds `scalar JSON` to the api, the app gets a decision rather
than `unknown` (or `any`, if anyone ever sets `defaultScalarType: 'any'`).

**Enums.** The app hand-writes `ServerType { Curseforge = 'CURSEFORGE', … }` and
`ServerStatus { Available, Unavailable }`. The `typescript` plugin's default output is a native
`enum` whose keys go through `namingConvention.enumValues`, default `change-case-all#pascalCase`
(documented on `base-visitor.ts`, and `naming.ts` imports `pascalCase` as the default converter) —
i.e. `Curseforge = 'CURSEFORGE'`, matching today's file. **Measured:** `Curseforge` / `Available` — this paragraph is right. Three variants worth knowing:

- default (native `enum`) or `namingConvention: { enumValues: 'keep' }` if you would rather see
  `CURSEFORGE = 'CURSEFORGE'`;
- `enumsAsConst: true` (path A) / `enumType: 'const'` (client-preset) — emits
  `const X = { … } as const` plus `type X = typeof X[keyof typeof X]`. This keeps
  `getEnumKeyByEnumValue(ServerStatus, status)` in `utils.tsx` working, because it needs a runtime
  object (`Object.keys`), and it avoids TypeScript `enum` emit. **This is the safest choice for
  this app.**
- `enumsAsTypes: true` — a pure union type. **It breaks `getEnumKeyByEnumValue`** (`ServerStatus`
  would no longer exist at runtime). Do not use it here without rewriting that helper.

### 3.4 Migration, path A — types only (**measured: does not compile**)

> **Measured, 2026-12-09.** Run as written, this config fails. `typescript@7.0.1` +
> `typescript-operations@7.0.4` — with or without `typed-document-node`, and in every enum mode
> (default, `enumsAsTypes`, `enumsAsConst`) — emit each enum **twice**, because the operations
> plugin re-emits the `EnumTypeDefinition` without honouring `onlyOperationTypes`:
> `TS2567 Enum declarations can only merge with namespace or other enum declarations` /
> `TS2451 Cannot redeclare block-scoped variable 'StatusEnum'`. Separate output files for schema
> types and operations, or pinning older plugin versions, would work around it. **The client preset
> (§3.5) does not hit the bug because it never runs the `typescript` plugin — use it instead.**
> Everything else in this section (aliasing, what the compiler then says) was measured *with the
> preset's* types and holds.

Nothing about the app's runtime changes: same `gql` literals, same urql calls, same wrappers. The
hand-written interfaces become one-line aliases of generated types, so all seven files keep
compiling and the compiler starts checking what it was previously told to assume.

```ts
// app/codegen.ts
import type { CodegenConfig } from '@graphql-codegen/cli';

const config: CodegenConfig = {
  schema: '../api/schema.graphql',      // the checked-in artefact from §4a
  documents: ['src/**/*.{ts,tsx}', '!src/gql/**'],
  generates: {
    './src/gql/types.ts': {
      plugins: ['typescript', 'typescript-operations', 'typed-document-node'],
      config: {
        scalars: { DateTime: 'string' },
        strictScalars: true,
        enumsAsConst: true,
        useTypeImports: true,
      },
    },
  },
};

export default config;
```

Then, in `ServerQueries.tsx`, before deleting anything:

```ts
import type { GetServersQuery, GetServerByIdQuery } from './gql/types';

// the components keep importing these names; the shapes are now derived
export type ServerListData = GetServersQuery;
export type ServerInstanceData = GetServerByIdQuery;
export type ServerData = GetServersQuery['servers'][number];
```

That is where the compiler starts telling the truth, and it will complain: `hostPort` becomes
`number | null`, `thumbnailUrl` becomes `string | null`, `created`/`started` become `string`. Each
complaint is a real bug or a real decision — expect a handful of small edits in `Servers.tsx`,
`ServerDetails.tsx`, `ServerAddCurse.tsx` and `utils.tsx`.

**Measured (preset types aliased to these names): exactly four errors, in two files.**
`ServerAddCurse.tsx:168` — `string | null` into `<img src>`, fixed with `?? undefined`;
`ServerDetails.tsx:122`, `:125` and `Servers.tsx:63` — `string` into `formatDate(date: Date)`, fixed
by taking `string`. After those two fixes: `tsc` clean, `vite build` green (18.5 s), 54/54 tests
pass, lint clean. Confirmed drift: `created`/`started` `Date`→`string`; `hostPort` `number|null`
(survives on the existing guard); `thumbnailUrl` `string|null`; `ServerData.volume` simply
disappears (nothing reads it, so nothing complains — drift fixed *silently*); `status`/`type` keys
match. `ServerSuccess`/`ServerError` have no generated counterpart: mutation results become
`{ error: string } | { server: { id: string } }` with no `__typename`, so the union cannot be
narrowed and `GraphQLComponents.tsx` keeps its `as` cast. Today's `exactOptionalPropertyTypes` is off;
turning it on fails a pre-existing cast in `GraphQLComponents.tsx`, not generated code.

What breaks as you go further and delete the interfaces:

- **The `useQuery<T>` generic is the load-bearing lie.** `useQuery<ServerListData>({ query:
  GET_SERVERS })` keeps working *only* while `ServerListData` is an alias of the generated type; at
  that point the generic is redundant but harmless. Delete the alias and every annotation that used
  it (`(data: ServerListData)`, `successRenderer`) has to switch to the inferred type, which means
  touching the wrapper signatures in `*Queries.tsx`, not just their bodies.
- **The wrappers pass `args?: UseQueryArgs` straight through.** `UseQueryArgs` has a required
  `query: DocumentInput<Data, Variables>` (defaults `Data = any`, `Variables = AnyVariables`), so
  `useQuery({ ...args, query: GET_SERVERS })` will *not* infer cleanly. Once the document is typed,
  the wrappers need `args?: Omit<UseQueryArgs, 'query'>` (and probably `Omit<…, 'query' |
  'variables'>`) or they should stop existing. This is the one place where the migration is design
  work rather than mechanical edits.
- **Tests are mostly safe**: `Servers.test.tsx` mocks at the urql `Client` boundary with raw objects
  and casts (`as unknown as Client`), so stricter types do not force test-data rewrites.
- **The build order changes**: codegen has to run before `tsc`. `"prebuild": "npm run codegen"` in
  `app/package.json` covers `npm run build` (and the Dockerfile, which runs
  `npm run build --workspace app` with `--ignore-scripts` only on `npm ci`) — but see §4 for why the
  Docker build cannot read `../api/schema.graphql` today.

Effort: ~8 h including the CI drift check, the nullability fixes and one round of review —
**measured: the alias migration itself is four errors and two fixes, so the hours are the schema
artefact, Docker, `paths-filter`, renovate grouping and review. Via this path (path A) it cannot be
done at all; via the preset it is 6–10 h.**

### 3.5 Migration, path B — typed documents via the client preset

Keeps the literal at the call site and makes it the identity of the operation. `gqlTagName` lets the
tag keep its current name, so the mechanical change per operation is one import line plus wrapping:

```ts
// app/codegen.ts (variant)
generates: {
  './src/gql/': {
    preset: 'client',
    presetConfig: { gqlTagName: 'gql' },   // keeps `gql` — no call-site rename
    config: { scalars: { DateTime: 'string' }, strictScalars: true, enumType: 'const',
              useTypeImports: true },
  },
},
```

```ts
// app/src/ServerQueries.tsx
import { gql } from './gql';   // was: from 'urql'
// … the template literals are unchanged; the generated overloads type them

export const useGetServersQuery = (args?: Omit<UseQueryArgs, 'query'>) =>
  useQuery({ ...args, query: GET_SERVERS });   // no generic: Data and Variables are inferred
```

Costs, honestly: the generated type of a document is keyed on the **exact whitespace and text** of
the template literal, so any reformatting inside a `gql` template invalidates it until codegen runs
again (prettier does not touch template contents, so this is mostly an editor problem); all eight
literals and the wrapper signatures change; and the payoff over path A is ergonomics
(no annotation to keep in sync), not new safety — path A already makes `tsc` check the same things
as soon as the aliases point at generated types.

**Measured:** `client-preset` with `enumType: 'const'` works as described: 1.79 s, 4 files /
279 lines, literal-text-keyed `Documents` map, `gql()` overloads, `Exact<T>`, `index.ts`; enum keys
`Curseforge`/`Available`; `gqlTagName: 'gql'` compiles against the existing literals. The alias
migration above (§3.4) then takes four fixes, not a rewrite. What was *not* done is the call-site
part: the `gql` import swap and the `UseQueryArgs` wrapper rework.

Effort: the alias part plus ~10–14 h of call-site and wrapper work, so ~18–22 h end to end — but the
measured part says the *first* half is far cheaper than estimated, and the second half is the part
nobody can shortcut.

---

## 4. How the schema reaches the app

The app cannot generate or lint against a schema it does not have, and today nothing keeps an SDL.
Four ways to change that. This is the comparison that matters for CI:

| | How it works | Failure mode when the api schema changes | CI complexity | Verdict here |
|---|---|---|---|---|
| **(a) Checked-in SDL + drift check** | `api/export-schema.sh` writes `api/schema.graphql`; the `test-api` job re-exports to a temp file and diffs it; the app lints and generates from the repository copy | Drift fails `test-api` with a readable diff. Nothing silently rots; the app's types are only as fresh as the last merge | 3 lines in an existing job + one line in the `paths-filter` `app` list | **Recommended.** Only option that works offline in the Docker build, in a fresh clone, and in the editor |
| **(b) CI artifact between jobs** | `test-api` exports, `upload-artifact`; `test-app` gains `needs: test-api` and `download-artifact` | Silent: the `app` filter matches `app/**` changes only, so an app-only PR runs with **no** schema artifact; the step fails on a missing file, or worse, uses a cached older one | Highest of the four in this repo: changes job topology, breaks the "api changed / app changed" independence, and the `release` job needs the artifact too | No. It buys freshness you do not have a problem with |
| **(c) Codegen introspects a running api** | `schema: 'http://localhost:8000/graphql'` with the server started by `uv run uvicorn main:app` or the built image | Never stale — but only for people who have the api running; CI needs a python env *and* a live server in the node job, and a broken api fails the app's lint | Medium-high: a service to boot and wait for, a port, a health check, retries; the `app` job would need python/uv or docker | Only as a **local dev convenience** next to (a) |
| **(d) Published, versioned artifact** | Publish `@…/cma-schema` (or a release asset) from the release job; the app pins a version | The app builds against whatever version it pinned — silent staleness by design, and version-bump PRs to make it current | Adds a publish step to `release`, a second package to maintain, and a registry credential to every install path (`npm ci` in CI *and* in the Dockerfile, which has no registry auth today) | No, not at this size |

Notes that decide it:

- **`paths-filter`.** In `image.yml` the filters are `api: [api/**, package.json,
  package-lock.json]` and `app: [app/**, package.json, package-lock.json]`. With (a), a schema
  change touches `api/schema.graphql`, which runs `test-api` only — the app's lint and codegen
  check would not run. Add `api/schema.graphql` to the `app` filter. One line, easy to forget.
- **The Docker build cannot see `api/`.** The `node-deps` stage copies `package.json`,
  `package-lock.json`, `app/package.json`, then `app/`, then runs `npm run build --workspace app`.
  `../api/schema.graphql` does not exist in that stage, so build-time codegen fails there. Either
  `COPY api/schema.graphql ./api/schema.graphql` into the stage, or commit the generated files and
  let the image build consume them (then §4a's drift check in CI is what keeps them honest). The
  second is simpler and keeps `--ignore-scripts` meaningful.
- **The `release` job** (Cypress e2e + docker build + semantic-release) repeats `npm ci` and the
  docker build. Any option that needs the schema at build time needs it present here too; (a) needs
  nothing, because the file is in the checkout.
- **Precedent for artifacts exists** — `test-api` already uploads `api/mutants/` and
  `api/coverage.json` with `actions/upload-artifact@v7.0.2`. That is an argument that artifacts are
  cheap to add, not that they are the right shape for a build input.
- **Introspection is more viable than it looks, and still not worth it in CI.** No token is needed
  to introspect: `CustomContext.server_helper` is a `cached_property` and introspection never
  invokes a resolver, so a token-less `POST /graphql` with `__schema` should work (I did not run it;
  strawberry does not disable introspection by default). The blocker is that the app job has no
  python and no running server, not authentication.
- **A drift check for a *strawberry* upgrade.** Exporting the same schema with a newer strawberry
  can change description wrapping or field ordering, so the check will fail on renovate's
  `strawberry-graphql` bumps until someone regenerates and commits the artefact. That is the check
  working; say so in the script's comment so the PR is not a mystery.

Sketch of (a), three small pieces:

```sh
# api/export-schema.sh  (sibling of lint-schema.sh, same style)
#! /bin/sh
.venv/bin/strawberry export-schema cma.schema > schema.graphql
```

```yaml
# .github/workflows/image.yml — inside test-api, after the existing schema lint
      - name: check the checked-in schema is current
        working-directory: ./api
        # regenerate to a temp file and diff: fails the job with a readable diff
        run: |
          uv run strawberry export-schema main > /tmp/schema.graphql
          diff -u schema.graphql /tmp/schema.graphql
```

```yaml
# .github/workflows/image.yml — changes job: the app's lint and codegen input
          app:
            - 'app/**'
            - 'api/schema.graphql'
            - 'package.json'
            - 'package-lock.json'
```

(With the artefact in place, `api/lint-schema.sh` can also lint the file instead of re-exporting —
`npx graphql-schema-linter -s -e relay-page-info-spec schema.graphql` — so the api lints exactly the
schema the app uses. Not verified; it depends on how the linter takes its file arguments.)

---

## 5. Options, with effort

Effort assumes one developer who knows this codebase, the current 8 operations / 3 query modules /
7 dependent files, and excludes review latency.

**Option 1 — Lint the operations (graphql-eslint + checked-in SDL). ~4 h.**
Changes: `api/schema.graphql` + `api/export-schema.sh`; the drift step and the `paths-filter` line;
`app/graphql.config.js`; the scoped + processor + `.graphql` config blocks; `@graphql-eslint/eslint-plugin@5.0.0`
in `app/package.json`; fix whatever the rules find (expected: nothing in the eight operations, a
handful of naming/fragment decisions if you spread the preset).
Risk: **low**, but the two soft spots are the `files` scoping (a half-done config lints nothing and
says so quietly) and ESLint 10 support, which is a peer range plus one fix rather than tested CI.
Unlocks: queries are checked against the schema on every lint/build, in editors, offline; the first
`@deprecated` in the api becomes a build error instead of a surprise. **Not** the interfaces.

**Option 2 — Derive the types (codegen, via the client preset). ~6–10 h.**
Changes: `app/codegen.ts` with `preset: 'client'` + `enumType: 'const'` (not
`typescript` + `typescript-operations`, which does not compile — §3.4); `@graphql-codegen/cli` +
`client-preset` in `app/package.json`; generated files in `app/src/gql/` (committed) or generated in
`prebuild`; aliases in `ServerQueries.tsx`; the four `tsc` fixes they force; `ignores:
['src/gql/**']`; a CI step that regenerates and diffs the generated file.
Risk: **low-medium**. The compiler will surface two real defects at once and quietly correct two
more, which is the point and also the interruption. The open questions are enum key naming and
whether the wrapper hooks can be tightened without a bigger refactor.
Unlocks: `ServerData` can no longer lie; the `as` casts become visible; adding a field to an
operation and forgetting the type is impossible.

**Option 3 — Typed documents (client-preset, path B). ~18–22 h.**
Changes: everything in option 2, plus replacing the `gql` import in three modules, changing all
eight call sites, reworking the wrapper signatures (`Omit<UseQueryArgs, 'query'>`), adding
`app/src/gql/` to ESLint's ignores (generated code should not be linted) and re-checking the build
with `vite-plugin-checker`.
Risk: **medium**. Larger diff, no new *correctness* over option 2 — the two differ in ergonomics
(nothing to keep in sync) rather than in what `tsc` knows.
Unlocks: variables typed at the call site, no generic to drift, and the typed tag fails to compile
when a literal was edited without regenerating.

**Option 4 — Publish the schema. ~12–20 h, plus permanent release coupling.**
Changes: a package or release asset, a publish step in `release`, a dependency bump in `app`, a
registry credential in the Docker build (which has none today), and a story for "which version is
the app allowed to build against".
Risk: **medium-high** mostly organisational: by construction it lets the app build against an old
schema without noticing.
Unlocks: nothing today — it buys a versioning story for a second consumer that does not exist yet.
Flag: **bigger than it looks.**

Sequencing I would suggest: **1 → 2 → stop and look.** Option 1 is cheap enough to do while
thinking; option 2 is where the actual safety is. Option 3 is a taste decision about the wrapper
hooks, and option 4 should wait until the api has another consumer.

---

## 6. What was unsure, and what running it settled

The first version of this section said nothing here was executed. It was executed on 2026-12-09: a
throwaway worktree of this branch, `uv sync` + `strawberry export-schema`, `npm ci`, then
graphql-eslint and codegen for real, on a 2-CPU-limited host. What that settled:

- **Output shape** — confirmed for `client-preset` (§3.5). Not confirmable for path A, because it
  does not compile (§3.4).
- **Enum key naming** — `Curseforge` / `Available`, as `naming.ts` predicted. `enumsAsTypes` does
  break `getEnumKeyByEnumValue` (TS2693, then `symbol` not assignable to `ReactNode` at both call
  sites); `enumType: 'const'` keeps it alive.
- **graphql-eslint 5.0.0 on ESLint 10.16.0 in this repo** — works: clean run, 0 findings, planted
  errors (`bogusField`, unknown argument, `page: "0"`, `#serverId` into `ID!`, unused variable,
  duplicate operation name across files, `@deprecated`) all caught and mapped back to the `.tsx`
  line. The config in §2.4 as first written crashed; `documents` fixes it.
- **`vite-plugin-checker`** — works: a planted bogus field fails `npm run build`. This was the
  highest-uncertainty item in the note.
- **`enumType: 'const'` through client-preset 7.0.1** — confirmed.
- **`unique-operation-name` across files** — only with the `documents` glob, which is what made the
  crash; with it, a name duplicated across two `.tsx` files is caught.

Still untested:

- **The CI drift step.** Only the local diff (`strawberry export-schema main` against a committed
  file) was run, and it passes; the `test-api` wiring and the `paths-filter` line were not.
- **The Docker build.** Not built. The two edits named below are still reasoned, not verified.
- **`parserOptions.graphQLConfig` without a physical `graphql.config.js`** — not tried; the file
  exists and works.
- **`graphql-schema-linter` taking a file argument** instead of stdin — not checked.
- **`useQuery<GetServersQuery>(document)`** — not exercised; it belongs to the call-site rework of
  path B, which was not done.
- **`no-unused-fragments`** false-positives on a fragment referenced only through `${…}`
  interpolation. Harmless today (no fragments); a decision if fragments are added.

**Flags — things bigger than they look:**

- The wrapper hooks in `*Queries.tsx` (`useGetServersQuery(args?: UseQueryArgs)`) are what turns a
  "type generation" task into a small design change. Any option past 2 touches them.
- The Docker `node-deps` stage cannot read `api/`; build-time codegen needs either a `COPY` there or
  committed generated files. This bites in the first PR, not later.
- `paths-filter` will quietly skip the app's checks for schema-only changes unless the filter list
  is edited.
- Two `graphql` majors already exist in the tree (17.1.0 in the app, 16.15.0 hoisted for
  `graphql-schema-linter`). **Measured:** putting new tooling in `app/package.json` does not make it
  resolve 17 — it hoists and resolves 16.15.0. Harmless in practice, but do not rely on the app's
  major for tool behaviour.
- Renovate automerging minor/patch `npm` bumps will merge generated-file churn unattended unless
  the codegen packages get their own `packageRule`.

---

## 7. Appendix — versions as fetched, 2026-12-09

- `@graphql-eslint/eslint-plugin` **5.0.0** — published 2026-11-23; node `>=22.18.0`;
  peers `eslint >=8.44.0`, `graphql ^16 || ^17`. Earlier: 4.4.2 (2026-10-14), 4.4.1 (2026-08-03,
  the ESLint 10 `getSourceCode` fix).
- `@graphql-tools/graphql-tag-pluck` **9.0.11** (pluck's default `modules` list includes `urql`,
  `@urql/core`, `@urql/preact`, `@urql/vue`; `globalGqlIdentifierName: ['gql', 'graphql']`).
- `@graphql-codegen/cli` **8.0.0** — published 2026-11-07.
- `@graphql-codegen/typescript` **7.0.1**; `typescript-operations` **7.0.4**;
  `typed-document-node` **8.0.0**; `client-preset` **7.0.1**; `typescript-urql` **6.0.1**.
- `graphql-schema-linter` **3.0.1** (peer `graphql ^15 || ^16` — the reason for the second
  `graphql` in the tree).
- In the repo at `master`: `graphql` 17.1.0, `urql` 5.0.5, `eslint` 10.16.0, `typescript` 6.0.3,
  `typescript-eslint` 8.75.0, `vite` 8.4.2, `strawberry-graphql` 0.345.0, Python 3.15, node 26.

To reproduce the version facts:

```sh
curl -s https://registry.npmjs.org/@graphql-eslint/eslint-plugin/latest | jq '{version, engines, peerDependencies}'
curl -s https://registry.npmjs.org/@graphql-codegen/cli/latest | jq '{version, engines, peerDependencies}'
```

The experiment this paragraph used to ask for has been run (§6). What is left to try is the part
that costs real work rather than 30 minutes: the CI drift step, the Docker stage, and the call-site
rework of the client preset.
