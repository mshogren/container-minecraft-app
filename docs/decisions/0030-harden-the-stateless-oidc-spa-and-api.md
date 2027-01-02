# Harden the stateless OIDC SPA and API

* Status: accepted
* Deciders: Bazeia
* Date: 2027-01-02 (evidence measured 2026-12-09 and 2027-01-02)

## Context and Problem Statement

CMA signs users in with an OpenID Connect SPA on top of `react-oidc-context`
(ADR-0028) and validates the bearer token in a stateless API. ADR-0028 chose
the library and listed the costs it accepted: an optional `client_secret` in
the runtime configuration, the `id_token` used as the API bearer token, tokens
in JavaScript-readable storage, a local-only sign-out, and an `id_token` whose
audience is the SPA client rather than the API.

The P0 path traversal found during the 2026-12-09 review was fixed in #3307
and `/config.js` is now built as JSON rather than by string concatenation
(#3304). What remains is the policy question: how should the SPA and its API
be hardened without giving up provider portability (Auth0, Microsoft Entra ID,
Google, Keycloak/Authelia, or no provider at all)?

This record settles that policy. The four open questions of epic #3371 were
answered by Bazeia on 2027-01-02:

| Question | Decision (Bazeia, 2027-01-02) |
|---|---|
| Which providers are deployed, and does any registration need `client_secret`? | Test mainly with Authelia (public client, no secret); document Google as the one exception and keep the optional `client_secret` for providers that require it; no BFF |
| Should all signed-in users see every server, or only their own? | All signed-in users see every server; only the owner may start or stop one |
| May anyone the provider authenticates use CMA, including creating servers? | Yes; limiting who may sign in is the IdP's job |
| Who may start or stop servers without owner labels when authentication is on? | Nobody until they are labelled |

The evidence is measured from this repository at `main` (2026-12-09 and
2027-01-02). The record is self-contained and does not depend on an unmerged
research note.

### Current state at 2027-01-02

| Where | What it does today | Consequence |
|---|---|---|
| `api/main.py` `/config.js` | Returns `authority`, `client_id`, and `client_secret` when set, unauthenticated, as JSON (#3304) | A configured secret is readable by anyone who can reach the app |
| `api/main.py` static route | Resolves the path and returns 404 unless it is inside the app root; `StaticFiles` was already mounted (#3307 added the containment check) | The traversal is closed |
| `api/cma/auth.py` | Fetches discovery and JWKS on **every request**; `select_key` raises `StopIteration` for an unknown `kid`; `jwt.decode` has no explicit algorithm allowlist; tokens missing `aud` or `exp` are not rejected; `verify_at_hash: False` | Two outbound IdP calls per request that resolves a server operation; an unknown `kid` becomes an HTTP 200 GraphQL error (`An unknown error occurred.`) because validation runs inside the context, not as HTTP rejection |
| `api/main.py` `CustomContext` | Gets the user payload when `Settings().authority` is set; builds `KubernetesServer(user)` or `DockerServer(user)` | Queries that do not touch `server_helper` (`modpacks`, `modpack`, `versions`) are not authenticated |
| `api/cma/auth.py` `IsPermitted` | Defined but not attached to any field or resolver | Dead code |
| `api/cma/server/` | `add_server` writes `container-minecraft-app.owner.{name,iss,aud,sub}` labels; `start_server`/`stop_server` call `check_owner` (compares `iss`, `aud` and `sub`); `get_server`/`get_servers` do not check ownership | `aud` is part of identity; an unlabelled server is rejected for a signed-in user (no labels match) and allowed when no user is present, with no stated policy |
| `api/main.py` CORS | `allow_credentials=True` when `allowed_origin` is set | Unnecessary: authentication is a bearer header, not a cookie |
| `app/src/main.tsx` | `response_type="code"`, PKCE on by default, `scope="openid email profile"`, sends `id_token` as bearer; `state` used for post-login navigation without validation | No `offline_access` in scope, so refresh tokens only where the provider issues one anyway; `state` is trusted |
| `app/src/App.tsx` | Sign-out calls `auth.removeUser()` only | The provider session survives |
| `oidc-client-ts` 3.5.0 defaults | `userStore` is `sessionStorage`; `automaticSilentRenew` is on | Tokens are readable by any XSS |

## Threat summary

1. **Public configuration.** Anyone who loads the app receives the OIDC
   configuration, including `client_secret` when one is set. For a public
   client that secret cannot by itself bind a code to the client (PKCE and the
   registered redirect URI do that), but it is a credential every visitor
   receives and nobody can revoke quietly.
2. **XSS token theft.** Any XSS reads `sessionStorage` and takes an `id_token`
   the API accepts as a full credential until it expires.
3. **Unscoped bearer tokens.** The API checks the signature and that `aud`
   names the SPA client, so every token issued to the SPA is accepted for every
   GraphQL operation; there are no scopes, and a token missing `aud` or `exp`
   is not rejected today.
4. **Surviving IdP sessions.** Closing the tab or calling `removeUser()` clears
   local state only; on a shared machine the provider session re-authenticates
   silently on the next visit.

## Decision Drivers

* Provider portability: Auth0, Entra ID, Google, Keycloak/Authelia, or no
  provider, with no provider-specific code paths.
* Keep the deployment shape: a static SPA (built by Vite, CSS inlined,
  JavaScript under `/assets/`) plus a stateless API.
* Reject invalid tokens cleanly and keep the API working through an IdP outage.
* Make every authorization rule explicit and tested.
* Do not publish credentials that buy nothing.

## Considered Options

### Architecture: SPA or BFF

| Option | How it works | Trade-off | Verdict |
|---|---|---|---|
| **(a) Harden the stateless SPA and API** | Keep the code flow with PKCE in the browser; the API validates the `id_token`; no server session | Browser holds a token; XSS mitigation rests on CSP and short lifetimes | **Chosen** |
| **(b) Backend-for-frontend now** | Browser holds an HttpOnly session cookie; the API is a confidential OIDC client and holds provider tokens server-side | Removes browser token storage, allows an API-audience session and scopes, and fixes Google's lack of an API-audience token — at the cost of a session store, CSRF protection, server-side OIDC clients and a stateful API | Deferred; triggers below |

### Token presented to the API: `id_token` or access token

| Option | Verdict |
|---|---|
| **(a) Keep `id_token` validation** | **Chosen**: works for every provider; proves identity, not permission |
| **(b) API-audience access token with scopes** | Rejected for now: Auth0 and Entra can issue one, Google cannot (its access tokens are for Google's own APIs), so it forces a provider-specific branch in the API or a BFF |

### `client_secret` in the browser

| Option | Verdict |
|---|---|
| **(a) Keep it optional, for providers that require it only** | **Chosen**: public clients (Authelia, Entra SPA, Auth0 SPA, Keycloak public) use PKCE without a secret; Google's Web application client needs one, so it stays as a documented exception |
| **(b) Remove the field unconditionally** | Rejected: breaks a Google deployment, which is one of the providers ADR-0028 names |
| **(c) Bring the BFF forward to avoid the exception** | Rejected: the exception costs nothing security-wise (the value is served in `/config.js` anyway) and a BFF is a larger change |

### Token storage

| Option | Verdict |
|---|---|
| **(a) Keep `sessionStorage`** | **Chosen**: survives reloads without relying on silent renew; acceptable alongside the CSP |
| **(b) In-memory storage** | Rejected: reloads depend on silent renew, which third-party-cookie blocking breaks, and it does not stop active XSS |

### Sign-out

| Option | Verdict |
|---|---|
| **(a) RP-initiated logout where advertised, honest local fallback elsewhere** | **Chosen** |
| **(b) `removeUser()` only** | Rejected: the provider session re-authenticates silently |

### CSP and the build output

The current build uses `vite-plugin-singlefile` with `inlinePattern:
['**/*.css']`: CSS is inlined in `index.html`, and the JavaScript is a hashed
module script under `/assets/` (measured in a build of the current config).
There is no inline script to hash.

| Option | Verdict |
|---|---|
| **(a) Keep the current build, `script-src 'self'`** | **Chosen**: strict without `'unsafe-inline'`; a hash is added only if an inline script ever appears |
| **(b) `script-src 'unsafe-inline'`** | Rejected: removes most of the XSS value |
| **(c) Inline the script and hash it** | Rejected: no benefit over `'self'`; the current build does not inline it |

### Ownership versus scopes

| Option | Verdict |
|---|---|
| **(a) Ownership policy now** | **Chosen**: owner metadata on the server (annotation on Kubernetes, label on Docker), matched by `iss` + `sub`; no permission model needed |
| **(b) Scopes and roles now** | Rejected: needs a separate permission design; `id_token` has no API scopes anyway |

## Decision Outcome

Chosen option: **harden the stateless OIDC SPA and API** — keep the SPA with
`react-oidc-context`, the stateless API, `id_token` validation, `sessionStorage`,
and the current Vite build; record and enforce an ownership policy; verify
public-client sign-in with Authelia; keep `client_secret` only as the
documented Google exception; and add security headers and a switchable CSP.
A BFF stays deferred.

The behaviour changes are implemented and tested in separate stories of epic
#3371; this ADR records the policy they follow.

### Token validation and provider metadata caching

* Only **RS256** is accepted; the token header never selects the allowed
  algorithm.
* Missing, malformed, expired, wrongly signed, wrong-issuer or wrong-audience
  tokens return 401, as do tokens missing `kid`, `exp`, `iss`, `aud` or `sub`.
* Setting `authority` without `client_id` fails at startup.
* Discovery and JWKS are cached per authority with a **300 s TTL**; repeated
  valid requests make no further IdP calls. Concurrent requests on a cold or
  expired entry share one fetch per authority (single-flight). Requests with
  usable cached keys or discovery are served without waiting for an in-flight
  refresh; a cold cache or an entry past the stale bound waits for the fetch. A
  failed fetch is retried at most once per **30 s cooldown**.
* An unknown `kid` triggers at most one refresh per **30 s cooldown** window,
  then returns 401.
* Outbound calls have a **5 s socket timeout** (per socket read, not a bound on
  the whole fetch, so a provider trickling bytes can still hold a fetch open).
  During an outage cached keys work for a bounded stale period of **3600 s
  measured from the last successful fetch**, so an API idle past that bound has
  no stale grace and returns 503; with no usable keys the API returns 503.
* Discovery documents are validated before caching (a dict with a string
  `jwks_uri`), and JWKS entries are limited to RSA signing keys (`use` absent or
  `sig`, `alg` absent or `RS256`) that PyJWT can build; unusable entries are
  ignored and a JWKS with no usable keys is treated as unavailable.
* Validation uses **PyJWT** (`pyjwt[crypto]`), replacing python-jose:
  `jwt.decode` is called with `algorithms=["RS256"]`,
  `options={"require": ["exp", "iss", "aud", "sub"]}`, a required `kid` header
  and a 30 s `leeway` applied in both directions: a token expired up to 30 s
  ago is accepted, and a provider clock up to 30 s ahead is tolerated. The
  metadata cache is our own per-authority cache rather than
  `PyJWKClient`: `PyJWKClient` has no bounded stale fallback, and the refresh
  cooldown, outage throttle and single-flight fetch must cover both the
  discovery document and the JWKS.
* `at_hash` is not checked. The API receives only the `id_token`: `at_hash` can
  only be checked against an access token, which the API never receives
  (`oidc-client-ts` 3.5.0 does not check it either), and PyJWT does not verify
  `at_hash`; python-jose raised when an `id_token` carried an `at_hash` claim
  unless told not to.
* Validation produces an **HTTP 401 before the resolvers run**; previously an
  invalid token became an HTTP 200 GraphQL error because validation happened
  inside the resolver context. This applies to every `/graphql` request,
  including GraphiQL's `GET /graphql`, when a provider is configured. WebSocket
  connections authenticate during the connect handshake and the token is not
  re-checked for individual messages on the open connection.

Rejected: fetching discovery and JWKS per request; a TTL cache without a
refresh cooldown; relying on the JWT library's default algorithm selection.

### Token type, storage and identity

* The API keeps validating the **`id_token`** (see the options above).
* Tokens stay in **`sessionStorage`**; the BFF triggers below are how that
  changes later.
* Ownership identity is **`iss` + `sub`**. A changed `aud` (for example a new
  `client_id`) does not by itself remove ownership of existing servers; the
  owner name label is kept for display only.

### `client_secret` and the Google exception

Decided by Bazeia on 2027-01-02.

* Public clients need no secret: the SPA sends PKCE, which is on by default.
* `client_secret` stays an optional setting in `Settings`, `/config.js` and the
  SPA, used only where a provider's token endpoint requires it. It is
  configuration, not a protected value.
* **Google is the documented exception:** a Google "Web application" OAuth
  client requires `client_secret` at its token endpoint even with PKCE. Google's
  secret-less flows are for native/installed apps or its own JavaScript library,
  which this client does not use.
* Authelia public client (for the homelab tests): `public: true` with a blank
  `client_secret` (Authelia requires it to be blank), `token_endpoint_auth_method`
  defaults to `none`, and `require_pkce: true` with
  `pkce_challenge_method: S256`.
* Authelia compatibility notes checked on 2026-12-30 from its documentation,
  source and configuration (to be handled in Stories 1 and 4): Authelia sends
  `aud` as a list while the API's user model expects a string; its default
  `id_token` omits `name`, which the API requires (add a `claims_policies` entry
  with `id_token: [name]` for the client, or make `name` optional); and the
  SPA's token-endpoint CORS request needs the token endpoint listed under
  `identity_providers.oidc.cors.endpoints` in Authelia's configuration.

### Sign-out and post-login navigation

* If the provider advertises `end_session_endpoint`, sign-out uses
  RP-initiated logout with a registered return URI.
* Otherwise, or if logout cannot start, local state is cleared and a
  signed-out view appears. That view never starts sign-in automatically and
  states that the provider session may still be active.
* Post-login navigation accepts only same-origin relative paths; external,
  `//` and backslash variants fall back to `/`.

### Security headers and CSP

* Responses include `X-Content-Type-Options: nosniff` and
  `Referrer-Policy: no-referrer`.
* CSP mode is configurable as off, report-only or enforce, defaulting to
  report-only.
* `script-src` is `'self'` (the built app loads its JavaScript from a hashed
  file under `/assets/`), with no `'unsafe-inline'`. If an inline script ever
  appears in the served HTML, its hash is added and a test fails while the
  served HTML and the allowed hashes disagree.
  `style-src` keeps `'unsafe-inline'` because the build inlines CSS.
* `connect-src` and `frame-src` cover the origins in the provider's discovery
  metadata (so providers with origins other than the issuer, such as Google,
  work); `frame-ancestors` is `'self'` so silent renew is not blocked.
* Failure to load metadata does not stop the app from being served.
* CORS credentials are disabled when `allowed_origin` is set.
* Enforcement is enabled per deployment only after sign-in, renewal, GraphQL
  and sign-out show no violations.
* HSTS is out of scope: it belongs to whatever terminates TLS.

### Ownership and visibility policy

Bazeia's decisions (2027-01-02):

* All signed-in users see every server; only the owner may start or stop one.
* Anyone the provider authenticates may use CMA, including creating servers.
* With authentication on, nobody may start or stop a server without owner
  labels.

| Caller | `server` / `servers` | `addVanillaServer` / `addCurseforgeServer` | `startServer` / `stopServer` |
|---|---|---|---|
| Auth on, owner (`iss` + `sub` match) | Sees all | Allowed; caller becomes owner | Allowed |
| Auth on, signed-in non-owner | Sees all | Allowed; caller becomes owner | Rejected, server state unchanged |
| Auth on, unlabelled server | Sees all | — | Rejected for everyone |
| Auth on, no or invalid token | 401 | 401 | 401 |
| Auth off (no provider configured) | Allowed | Allowed; no owner labels written | Current local behaviour unchanged: unlabelled servers may be started and stopped; a server carrying owner labels does not match the absent user |

Authentication is enforced at context level for **every** GraphQL operation
when a provider is configured; the unused `IsPermitted` permission is removed.

Owner identity is stored with the server: on Docker as labels (arbitrary
strings), and on Kubernetes as **annotations** (`container-minecraft-app.owner.*`),
because Kubernetes label values are limited to 63 characters of letters,
digits, `-`, `_` and `.` — an issuer URL or a name with a space is not a valid
label value. Today `kube_server.add_server` writes those values as labels, so
authenticated creation on Kubernetes fails validation with any provider.

Consequence to accept: a server without owner metadata cannot be started or
stopped once authentication is on, and the app has no way to add owner
metadata to an existing server. On Kubernetes an administrator can annotate
it by hand; a Docker container's labels cannot be changed after creation.

### Sign-in eligibility

Any user the OIDC provider authenticates may use CMA, including creating
servers. CMA keeps no user or tenant allowlist. Limiting who may sign in is the
IdP's job — for example an Authelia authorization policy or an allowed group.
Audience validation checks that a token was issued for this app, not which
people may sign in.

### Positive Consequences

* One policy covers every provider and the no-provider mode, so a deployment
  remains configuration, not a code branch.
* Invalid tokens are rejected before any resolver runs, and the API stays up
  through an IdP outage with cached keys.
* Ownership and visibility are explicit, tested rules instead of incidental
  behaviour.
* The app stays a static bundle plus a stateless API; no session store is
  introduced.
* The CSP can be turned on report-only first and enforced per deployment.

### Negative Consequences

* Tokens stay in `sessionStorage`: an XSS still steals a usable credential, so
  the CSP and short token lifetimes carry that risk.
* Sign-out is local where the provider has no `end_session_endpoint`
  (Authelia 4.39.28 and Google do not), leaving the provider session active.
* `client_secret` remains in `/config.js` for Google deployments, where it is
  public by design.
* The `id_token` proves identity, not permission; scopes and an API audience
  need a BFF or provider-specific handling.
* A BFF decision later will change the deployment shape and supersede this
  record.

## Provider matrix

"Verified" means checked against the repository or the provider's published
configuration reference for the version in use. "Assumed" entries come from
the providers' documentation and must be confirmed before a deployment relies
on them. No provider has been exercised end-to-end through CMA yet.

| Provider | Public client (no secret) | API-audience access token | Logout (`end_session_endpoint`) | Endpoint origins | Status |
|---|---|---|---|---|---|
| **Authelia 4.39.28** (homelab) | Yes: `public: true` (blank secret), `token_endpoint_auth_method: none`, `require_pkce: true` / S256 | Not relied on (assumed) | **No**: RP-initiated logout is not implemented in 4.39.28 and discovery omits the field (verified) | Assumed single issuer origin | Public-client support verified from Authelia's configuration reference; logout verified absent; end-to-end sign-in gated on Story 4 (#3409) |
| **Auth0** | Assumed yes (Single Page Application type) | Assumed yes (API identifier audience) | Assumed yes | Assumed tenant and Auth0 origins | Assumed |
| **Microsoft Entra ID** | Assumed yes (Single-page application platform) | Assumed yes (`access_as_user`, API app audience) | Assumed yes | Assumed `login.microsoftonline.com` and related origins | Assumed |
| **Google** | **No** for a Web application client: `client_secret` required even with PKCE; secret-less flows are native/GIS (assumed) | Effectively no: access tokens are for Google's APIs (assumed) | **No**: the discovery document has no `end_session_endpoint` (verified 2027-01-02) | Assumed `accounts.google.com`, `oauth2.googleapis.com`, `www.googleapis.com` | Logout verified absent; the reason for the `client_secret` exception |
| **Keycloak** | Assumed yes (public client) | Assumed yes (audience mapper) | Assumed yes | Assumed issuer origin | Assumed |

### Observed results of secretless sign-in

Not yet observed. Signing in through CMA against an Authelia public client
without `client_secret` is the acceptance criterion of Story 4 (#3409); its PR
records the result and this table is updated from it. Until then, the Authelia
row rests on the provider's configuration reference, not on a completed
sign-in.

## Residual risks

* Headers set by the API do not protect an SPA hosted on a different origin;
  that host needs its own headers.
* Entra ID's `sub` is specific to a client registration, so replacing the
  registration can orphan servers even with `iss` + `sub` matching; prefer
  changing the existing registration.
* Stale keys delay recognition of a revoked signing key; keep the stale period
  short.
* SPA behaviour on a 401 after token expiry was checked in Story 1 (#3406):
  urql turns the non-2xx JSON response into a `CombinedError` (`Unauthorized`
  or `No Content`, depending on the server status text), and the existing
  `GraphQLComponent` renders its error view with an OK button; the app does not
  automatically sign in again.
* A report-only CSP without a collector appears only in browser consoles;
  rollout needs deliberate manual checks.
* Tokens in `sessionStorage` can still be stolen by XSS; the CSP and short
  token lifetimes reduce that risk but do not remove it.
* Where a provider has no `end_session_endpoint`, local sign-out leaves the
  provider session active; the signed-out view says so.
* Google's `client_secret` is public in `/config.js`; it is required by the
  provider and is not treated as confidential.

## BFF triggers

Revisit the architecture — with a new ADR that supersedes this one — when any
of these becomes true:

* a required provider cannot be used as a public client (a confidential
  client is needed);
* API scopes or a real permission model become necessary;
* browser-held tokens become unacceptable;
* the sign-in eligibility policy can no longer be enforced at the IdP.

## Links

* [ADR-0028](0028-use-react-oidc-context-for-client-side-auth.md) —
  Use react-oidc-context for client-side authentication (its `client_secret`
  consequence is narrowed here: kept only where a provider requires it, with
  Google as the documented example)
* [ADR-0024](0024-do-not-use-ui-framework.md) — Do not use a UI framework
* [ADR-0018](0018-use-vite-as-bundler-for-app.md) — Use Vite as bundler for app
* Epic #3371; #662 Authentication
* Implementation: `api/cma/auth.py`, `api/main.py`, `api/cma/server/__init__.py`,
  `api/cma/server/docker_server.py`, `api/cma/server/kube_server.py`,
  `app/src/main.tsx`, `app/src/App.tsx`
