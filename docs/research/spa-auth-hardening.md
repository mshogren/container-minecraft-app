# Client-side auth hardening: the SPA and its API

**Research note, 2026-12-09.** Companion to ADR-0028 (why `react-oidc-context`) and to the P0 fix in
PR #3307. This note is what to do about the parts ADR-0028 records as costs: the `client_secret` in
the browser, the `id_token` used as the API bearer, where tokens are kept, and how the API validates
them.

Everything below was read from this repository at `master` and, for library behaviour, from the
published source of `oidc-client-ts@3.5.0`. The P0 item was reproduced by running the API.

---

## TL;DR

- **P0 was real and is fixed (#3307):** the SPA catch-all route served any file the process could
  read, unauthenticated. Anything else here is moot if that is open, which is why it went first.
- **P1, short version:** stop sending `client_secret` (PKCE is already on by default, so it buys
  nothing), send an **access token** rather than the `id_token` where the provider can issue one,
  move tokens out of `sessionStorage`, sign out at the provider, and add CSP and the usual headers.
- **P1, honest version:** with three different providers, the arrangement that actually holds up is
  a **backend-for-frontend** — one HttpOnly session cookie for the browser, provider-specific token
  handling on the server. The items above are what to do now, and they are also what makes the BFF
  a smaller change later (§6).
- **P2:** pass an explicit algorithm allowlist to `jwt.decode`, cache the discovery document and
  JWKS (today it is two outbound HTTP requests *per request*), answer 401 instead of 500 on an
  unknown `kid`, and decide whether "signed in" means "*his* tenant".

---

## 1. What is there today

| Where | What it does | Consequence |
|---|---|---|
| `api/main.py:57` `/config.js` | Returns `authority`, `client_id`, and `client_secret` if set, unauthenticated | The "secret" is readable by anyone who can reach the app |
| `api/main.py:70-73` `/{resource:path}` | Serves `FileResponse(join("../app", file_name))` | Was the P0 traversal; fixed in #3307 |
| `app/src/main.tsx:40-42` | `redirect_uri = window.location.origin`, `response_type="code"`, `scope="openid email profile"` | Code flow; no `offline_access`, so no refresh token |
| `app/src/main.tsx:58` | `Authorization: Bearer ${auth.user.id_token}` | The API is authenticated with an **id_token** |
| `app/src/App.tsx:58` | `auth.removeUser()` for sign-out | Local only; the provider session survives |
| `api/cma/auth.py:70-79` | Fetch discovery + JWKS, then `jwt.decode(..., audience=Settings().client_id, issuer=authority)` | Validates the token belongs to the *SPA client*, with no scope check |
| `api/main.py:48-49` | CORS `allow_origins=[ORIGIN]`, `allow_credentials=True` | Credentials are not used (auth is a header), so this is unnecessary |

Library defaults, read from `oidc-client-ts@3.5.0` `dist/esm/oidc-client-ts.js`:

- `userStore` defaults to `new WebStorageStateStore({ store: window.sessionStorage })` (line 2517) —
  tokens live in a JavaScript-readable browser store.
- PKCE is **on by default**: `disablePKCE = false`, and the sign-in request sends
  `code_verifier: !disablePKCE` (lines 1017, 1668), which becomes `code_challenge` + `S256`.
- `automaticSilentRenew = true` (line 2475).

---

## 2. What an attacker gets today

Assume the P0 fix is merged and the deployment is a single browser app plus its API.

1. **Anyone who loads the app** gets the OIDC configuration, including `client_secret` if it is set.
   For a public client that secret is not usable to sign in as the app (PKCE and the registered
   redirect URI are what bind a code to the client), but it is a credential nobody can revoke
   quietly, it is handed to every visitor, and it is the kind of string that ends up in a password
   manager and reused.
2. **Any XSS** — a dependency, a future feature, a mis-set CSP — reads `sessionStorage` and walks
   away with an `id_token`. That token is accepted by the API as a full credential.
3. **Any token holder** can call every GraphQL operation. There are no scopes, because an id_token
   is not scoped to the API: `aud` is the SPA's `client_id`.
4. **On a shared machine**, closing the tab is not signing out: the provider session re-authenticates
   silently on the next visit.

None of these need the P0 hole; they are what is left after it closes.

---

## 3. P0 — the static path traversal (fixed in #3307)

`api/main.py:70-73` decided "is this an SPA route or a file?" with `"." not in resource`, then handed
the request to `FileResponse(join("../app", resource))`. Every traversal path contains a dot (`..`),
so the guard let it through, and `FileResponse` performs no containment check of its own
(`StaticFiles` does; a bare `FileResponse` cannot know what its root is meant to be).

Reproduced against a locally running API before the fix:

```
GET /..%2f..%2f..%2fetc%2fpasswd   ->   200, root:x:0:0:root:/root:/bin/bash...
```

With `APP_PATH = "../app"` and the image's `WORKDIR /project`, that resolves to the container's
filesystem — including a mounted Kubernetes service-account token if the app ever runs in kube mode,
and `/project/api` config files either way.

The fix: resolve the candidate and require it to stay inside the app root.

```python
APP_PATH = Path("../app").resolve()

@app.get('/{resource:path}', include_in_schema=False)
def static(resource: str):
    file_name = "index.html" if "." not in resource else resource
    path = (APP_PATH / file_name).resolve()          # collapses ".." and symlinks
    if not path.is_relative_to(APP_PATH) or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path=path)
```

The test that should have existed: request the route with traversal shapes and assert 404, which
`api/main_test.py` now does.

---

## 4. P1 — the SPA client

### 4.1 Take the client secret out of the browser

`/config.js` should return `authority` and `client_id` only. All three providers support this for a
Single Page Application:

| Provider | Registration | Secret? |
|---|---|---|
| Microsoft Entra ID | App registration → platform **Single-page application** | none |
| Auth0 | Application type **Single Page Application** | none |
| Google | OAuth client, PKCE | none for a token endpoint that requires PKCE |

PKCE is already on in this client (default `disablePKCE = false`), so removing `client_secret` is not
a functional regression: it is deleting a value that is exposed and unused. It costs ~30 minutes plus
a deployment check that no provider configuration relied on it.

The `client_secret` field in `AuthConfig` and the `Settings().client_secret` default can go together,
along with the f-string that builds `/config.js` (use `json.dumps`, §4.6).

### 4.2 The API wants an access token, not the `id_token`

An `id_token` is the client's evidence that a user authenticated. An `access_token` is what a resource
server is meant to accept: it has an audience naming the API and scopes the API can check. Today the
app sends the `id_token` and the API verifies `aud == client_id`, i.e. "this token was issued for the
SPA", which is true of every token the IdP issues to it and carries no authorization beyond "signed
in".

The change is two-sided:

- **Client:** request a token whose audience is the API, and send `auth.user.access_token`.
- **API:** verify `aud` against the **API** identifier (not `client_id`) and require a scope claim.

Per provider, this is not symmetric, and that asymmetry is the important part of this note:

| Provider | API-audience access token | Notes |
|---|---|---|
| Auth0 | yes | Add an **API** with an identifier; request `audience=<identifier>` and scopes; the access token's `aud` is the identifier, `scope` carries names |
| Microsoft Entra ID | yes | Expose an API with `access_as_user`; SPA requests `api://<api-app-id>/access_as_user`; the access token's `aud` is the API app |
| Google | **effectively no** | Google issues access tokens for *Google's* APIs; the app's `id_token` (aud = client) is what you get. An API of yours cannot be the audience of a Google token without a token exchange |

So "any OIDC provider" holds for *sign-in*, and stops holding at *API authorization* the moment Google
is in the list. There are two honest ways out:

1. **Keep `id_token` validation for Google, use access tokens elsewhere** — a per-provider branch in
   the API, which is exactly the provider-specific code the library choice was meant to avoid.
2. **Mint the API's own session** — the API (or a small service) validates the provider token,
   whatever it is, and issues a short-lived token of its own with the API as audience and the scopes
   the app needs. The providers agree at the front door; the API speaks one language. This is the
   BFF in §6, and it is the only shape that scales to more providers.

### 4.3 Where the tokens live

With `sessionStorage` (the default), every XSS is a token theft, and the token is accepted by the API
until it expires. Options, weakest to strongest:

- **As is** — `sessionStorage`. Acceptable only alongside a strict CSP and a short token lifetime.
- **In memory** — `userStore: new InMemoryWebStorage()`; survives reloads only through the IdP
  session (silent renew), so nothing is readable at rest. Cheap, and it removes the "token sitting in
  storage" class of finding. Costs: a reload triggers a silent renew, and silent renew depends on
  third-party cookies being allowed for the IdP (Safari's ITP is the usual casualty).
- **BFF** — the browser holds no token at all; it has an HttpOnly, `SameSite=Lax`/`Strict`, `Secure`
  cookie for the app's own origin. XSS can still act *as the user* while the page is open, but it
  cannot exfiltrate a reusable credential. This is the only option that removes item 2 from §2
  outright.

### 4.4 Signing out

`auth.removeUser()` clears the client's state; the IdP session stays, and the next visit signs in
silently. Use `signoutRedirect()` (RP-initiated logout, `end_session_endpoint` discovered from the
metadata) so that signing out means signing out. If the provider issued a refresh token, revoke it
(`revokeTokenTypes`) — not applicable today, because `scope` has no `offline_access`.

### 4.5 Headers and CSP

The API serves the app, so it is the right place for the headers:

```
Content-Security-Policy: default-src 'self'; script-src <see below>; style-src 'self' 'unsafe-inline';
                         img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

`style-src 'unsafe-inline'` is needed because `vite-plugin-singlefile` inlines CSS. `script-src` is
the awkward one: the same plugin inlines the bundle into `index.html`, so a strict directive needs the
**hash of that one inline script**, computed at build time
(`sha256-…` of the `<script>` body), or `'unsafe-inline'` — which removes most of the XSS value. Two
clean paths:

- compute the hash in the build and inject it (the single-file output makes this tractable: there is
  exactly one script);
- or drop `vite-plugin-singlefile` and serve normal hashed assets with `script-src 'self'`.

Roll it out with `Content-Security-Policy-Report-Only` first, collect a week of violations, then
enforce.

### 4.6 Smaller items

- **`/config.js` builds JSON with f-strings** (`api/main.py:60-66`). A quote or backslash in
  `authority` or `client_id` produces malformed JSON at best. Use `json.dumps`.
- **Post-login `state` is trusted** (`app/src/main.tsx:22`, `navigate(user?.state || …)`). It is
  written by the app itself, but validate it before navigating: same-origin path only
  (`startsWith('/') && !startsWith('//')`).
- **`allow_credentials=True` with a bearer header** is unnecessary (`api/main.py:49`); set it to
  `False`, since nothing relies on cookies.
- **`redirect_uri` is `window.location.origin`** — correct for a single deployment, but register the
  exact URI per environment at the provider and avoid wildcards.

---

## 5. P2 — token validation in `api/cma/auth.py`

Small, cheap, and independent of the client work:

- **Algorithm allowlist.** `jwt.decode(...)` is called without `algorithms=`. python-jose is pinned
  at 3.5.0 (past CVE-2024-33663/33664), but an explicit `algorithms=["RS256"]` (or the provider's)
  removes the class rather than relying on a library default.
- **Cache the metadata.** `get_openid_configuration()` and `get_keys()` run on **every request** —
  two outbound HTTP calls per GraphQL call. `cachetools` is already a dependency: a TTL cache keyed
  by `authority`, refreshed on a `kid` miss, keeps latency low and stops an IdP outage from being an
  API outage.
- **Unknown `kid`** raises `StopIteration` out of `select_key` (line 66) → a 500. It should be a 401,
  and a token with no `kid` should be refused.
- **Tenant.** `issuer=authority` accepts any token that provider issued, for any of its clients, as
  long as the audience matches. If "signed in" is meant to mean "one of Bazeia's accounts", add an
  `iss`/tenant check or a verified-domain/`azp` check.
- **`verify_at_hash: False`** is correct for a code flow where the client checks `at_hash` itself
  (the library does); leave it as is, but note it so nobody "fixes" it later.

---

## 6. The architecture question: BFF

If the app only ever had one provider, the SPA flow above would be enough. With three, the BFF
removes the whole class of problems at once:

```
browser ──(session cookie, HttpOnly)──▶ api ──(provider tokens, server-side)──▶ IdP
                                            └──▶ GraphQL (in-process)
```

- The browser never holds a token: no `sessionStorage`, no `Authorization` header, no CORS
  credentials question.
- The IdP callback lands on the server, which is a **confidential client** and can legitimately hold
  a secret and use the code exchange the way it was designed.
- API authorization becomes the app's own session: one audience, one scope model, independent of the
  provider. Google's lack of an API-audience token (§4.2) stops mattering.
- Sign-out is a server session drop plus the provider's `end_session`.

Costs: a server-side session store, CSRF protection on state-changing calls (double-submit token or
`SameSite=Strict` for the app's own origin), an OIDC client per provider on the server (or
`authlib`), and the app can no longer be a static-file-only deployment. That is the real trade: the
current shape is a static bundle plus a stateless API; the BFF makes the API stateful.

---

## 7. Effort and sequence

| Step | Effort | Why first |
|---|---|---|
| P0 traversal (#3307) | ~30 min + test | It is an open door; everything else is about what is behind it |
| Remove `client_secret` from `/config.js` and the client | ~30 min | Deletes a public credential and an unused field |
| CSP + headers, report-only first | 1–2 h | Blunts the XSS path that makes §4.3 matter |
| Access token + scopes (§4.2), assuming no Google-only deployment | ~half a day both sides | The actual authorization fix |
| Logout at the provider (§4.4) | ~1 h | Cheap, and it is the shared-machine case |
| In-memory token store (§4.3) | ~2 h | Cheap mitigation while the BFF is decided |
| P2 validation hardening (§5) | ~3 h, independent | Lower latency and fewer 500s even without the rest |
| BFF (§6) | 1–2 days, changes the deployment shape | The end state if three providers are permanent |

Sequence: P0 → P2 → secret → headers → access token → BFF. P2 before the client work because it is
independent, small, and makes the API survivable while the client is being changed.

## 8. How to know it worked

- `/config.js` returns no secret; a grep of the built `index.html` finds no secret either.
- `Authorization: Bearer <id_token>` against the API returns 401 once the API validates an API
  audience; `<access_token>` returns 200 and an unentitled scope returns 403 (or a GraphQL error,
  given the current permission model).
- CSP enforced with no violations for a week of normal use.
- After sign-out, the next visit requires the provider's login page, not a silent redirect.
- `sessionStorage` contains no token after the in-memory change (or nothing at all after the BFF).

## 9. Where I am unsure

- **How the app is deployed today.** The traversal's reach depends on it (kube mode with an
  auto-mounted service account is the worst case). I verified the code path, not the deployment.
- **Whether any provider's app registration currently requires a client secret.** Entra/Auth0 do not
  for an SPA; a Google "Web application" client may, depending on how it was created, which is one
  more reason the access-token route ends at a BFF.
- **`vite-plugin-singlefile` + realistic CSP.** The hash route should work; it was not built or
  measured, and it changes the build.
- **Silent renew under third-party-cookie restrictions.** With no `offline_access`, renewal depends on
  the provider session; in Safari this is where a session quietly ends.
- **The permission model.** Today `IsPermitted` is all-or-nothing; scopes only become meaningful once
  GraphQL fields or operations are mapped to them, which is a separate design question.
