# Use react-oidc-context for client-side authentication

* Status: accepted
* Deciders: Bazeia
* Date: 2023-05-23 (recorded 2026-12-09)

## Context and Problem Statement

The app talks to a GraphQL API that can require authentication, so the browser has to sign users in with an OpenID Connect provider and send the resulting token with every request.

We do not want to commit to a single identity provider: the same app is deployed against Auth0, against Microsoft (Azure/Entra ID) and against Google, and a deployment may run with no provider at all for local use.

Which client-side library should implement the sign-in? The first implementation landed in #662; this record was written afterwards.

## Decision Drivers

* Works with any standard OIDC provider — Auth0, Microsoft Entra ID, Google, Keycloak — without provider-specific code.
* Small and unobtrusive: the app is a single-file Vite build and deliberately uses no UI framework (ADR-0024).
* Authentication is optional: a deployment without a provider runs unauthenticated.
* Configuration at runtime, so one image can be deployed against different providers.

## Considered Options

* [MSAL](https://github.com/AzureAD/microsoft-authentication-library-for-js) (`@azure/msal-browser`, `@azure/msal-react`) — Microsoft's client library.
* [Auth0 SPA SDK](https://github.com/auth0/auth0-spa-js) and [`@auth0/auth0-react`](https://github.com/auth0/auth0-react) — Auth0's client library.
* [`react-oidc-context`](https://github.com/authts/react-oidc-context) on top of [`oidc-client-ts`](https://github.com/authts/oidc-client-ts) — a thin React wrapper around a standards-based OIDC client.

## Decision Outcome

Chosen option: "react-oidc-context", because

* it is provider-agnostic: an `authority` and a `client_id` are all it needs, so Auth0, Entra ID and Google are configuration rather than code. MSAL speaks to the Microsoft identity platform and the Auth0 SDK to Auth0 tenants; either would need a second integration to support the others, which is the case this app actually has.
* it is small and has no UI opinions, which matches the app's own stance.
* authentication can be left out: when no `authority` is configured the app skips the provider entirely — `auth.settings.authority` gates both the sign-in redirect and the protected route.
* the token it produces is the one the API already validates: the API reads the provider's `.well-known/openid-configuration`, fetches the JWKS and verifies the token against the configured authority and audience. Front end and back end therefore agree on "any OIDC provider" without either knowing which provider is in use.

### Positive Consequences

* Switching providers is a configuration change: `VITE_CONFIG_ENDPOINT` serves `authority`, `client_id` and `client_secret` at runtime, so the same build works against all of them.
* One wrapper component (`AuthProvider`) and one hook (`useAuth`) cover the route guard, the sign-in redirect and the URQL authorization header.
* The redirect flow returns the user to the page they asked for, carried in `state` and applied in `onSigninCallback`.

### Negative Consequences

* No provider-specific conveniences: MSAL's silent SSO with an existing Microsoft session and its Graph helpers, Auth0's actions and universal-login helpers.
* The app renders nothing until the config endpoint answers, since `AuthProviderWithNavigate` waits for it. That is a start-up dependency on the endpoint by design.
* Sign-in is a full redirect rather than a popup, so routing state has to be round-tripped (`state`, `hasAuthParams()`).
* The runtime configuration carries an optional `client_secret`. A browser cannot keep a secret, so for a public SPA client the provider should use PKCE and no secret; the field exists for providers that insist on one, and should be treated as configuration, not as a protected value. [ADR-0030](0030-harden-the-stateless-oidc-spa-and-api.md) narrows this: public clients use PKCE with no secret, and the field is kept only where a provider requires it (Google is the documented example).
* The `id_token` is used as the bearer token. That works because the API validates it as an OIDC token; an API that wanted an `access_token` with scopes would need a change on both sides.

## Links

* [ADR-0017](0017-use-react-as-framework-for-app.md) — Use React as framework for app
* [ADR-0020](0020-use-urql-as-graphql-client-library-for-app.md) — Use URQL as GraphQL client library for app
* [ADR-0024](0024-do-not-use-ui-framework.md) — Do not use a UI framework
* Implementation: `app/src/main.tsx` (`AuthProviderWithNavigate`, `AuthorizedUrqlProvider`), `app/src/App.tsx` (`ProtectedRoute`), `api/src/auth.py` (token validation against the provider's discovery document and JWKS)
