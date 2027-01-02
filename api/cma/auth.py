import json
from dataclasses import dataclass
from time import monotonic
from threading import Lock
from typing import Any, List, Optional
from urllib.request import urlopen

import jwt
import strawberry
from jwt import PyJWK
from strawberry.types import Info

from .settings import Settings

CACHE_TTL_SECONDS = 300
MAX_STALE_SECONDS = 3600
REFRESH_COOLDOWN_SECONDS = 30
HTTP_TIMEOUT_SECONDS = 5

METADATA_UNAVAILABLE = {
    "code": "metadata_unavailable",
    "description": "OpenID provider metadata could not be retrieved",
}


class AuthError(Exception):
    def __init__(self, error, status_code):
        super().__init__(error)
        self.error = error
        self.status_code = status_code


class _MetadataUnavailable(Exception):
    pass


@dataclass
class _AuthorityCache:
    discovery: Optional[Any] = None
    discovery_at: float = 0.0
    keys: Optional[List[dict]] = None
    keys_at: float = 0.0
    last_keys_attempt_at: Optional[float] = None
    last_kid_refresh_at: Optional[float] = None


_cache: dict[str, _AuthorityCache] = {}
_cache_lock = Lock()


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _get_cache(authority: str) -> _AuthorityCache:
    with _cache_lock:
        return _cache.setdefault(authority, _AuthorityCache())


def get_token(auth: str | None) -> str:
    if not auth:
        raise AuthError({"code": "authorization_header_missing",
                        "description":
                            "Authorization header is expected"}, 401)

    parts = auth.split()

    if parts[0].lower() != "bearer":
        raise AuthError({"code": "invalid_header",
                        "description":
                            "Authorization header must start with"
                            " Bearer"}, 401)
    if len(parts) == 1:
        raise AuthError({"code": "invalid_header",
                        "description": "Token not found"}, 401)
    if len(parts) > 2:
        raise AuthError({"code": "invalid_header",
                        "description":
                            "Authorization header must be"
                            " Bearer token"}, 401)
    return parts[1]


def discovery_url(authority: str) -> str:
    return f"{authority.rstrip('/')}/.well-known/openid-configuration"


def _fetch_json(uri: str) -> Any:
    try:
        with urlopen(uri, timeout=HTTP_TIMEOUT_SECONDS) as response:
            return json.loads(response.read())
    except (OSError, ValueError) as error:
        raise _MetadataUnavailable(str(error)) from error


def get_openid_configuration(authority: str) -> Any:
    cache = _get_cache(authority)
    now = monotonic()
    with _cache_lock:
        if (cache.discovery is not None
                and now - cache.discovery_at < CACHE_TTL_SECONDS):
            return cache.discovery
    try:
        discovery = _fetch_json(discovery_url(authority))
    except _MetadataUnavailable as error:
        with _cache_lock:
            stale = cache.discovery
            discovered_at = cache.discovery_at
        if stale is not None and now - discovered_at < MAX_STALE_SECONDS:
            return stale
        raise AuthError(METADATA_UNAVAILABLE, 503) from error
    with _cache_lock:
        cache.discovery = discovery
        cache.discovery_at = now
    return discovery


def _fetch_keys(authority: str) -> List[dict]:
    discovery = get_openid_configuration(authority)
    data = _fetch_json(discovery["jwks_uri"])
    keys = data["keys"]
    if not isinstance(keys, list) or not keys:
        raise _MetadataUnavailable("JWKS contained no keys")
    return keys


def get_keys(authority: str) -> List[dict]:
    cache = _get_cache(authority)
    now = monotonic()
    with _cache_lock:
        if cache.keys is not None and now - cache.keys_at < CACHE_TTL_SECONDS:
            return cache.keys
        cooling_down = (
            cache.last_keys_attempt_at is not None
            and now - cache.last_keys_attempt_at < REFRESH_COOLDOWN_SECONDS
        )
        if cooling_down and cache.keys is None:
            raise AuthError(METADATA_UNAVAILABLE, 503)
        if (cooling_down
                and now - cache.keys_at < MAX_STALE_SECONDS):
            return cache.keys
        cache.last_keys_attempt_at = now
    try:
        keys = _fetch_keys(authority)
    except (AuthError, _MetadataUnavailable, KeyError, TypeError) as error:
        with _cache_lock:
            stale = cache.keys
            fetched_at = cache.keys_at
        if stale is not None and now - fetched_at < MAX_STALE_SECONDS:
            return stale
        if isinstance(error, AuthError):
            raise
        raise AuthError(METADATA_UNAVAILABLE, 503) from error
    with _cache_lock:
        cache.keys = keys
        cache.keys_at = now
    return keys


def select_key(keys: List[dict], kid: str) -> Optional[dict]:
    return next((key for key in keys if key.get("kid") == kid), None)


def _refresh_unknown_kid(authority: str, kid: str) -> dict:
    cache = _get_cache(authority)
    now = monotonic()
    with _cache_lock:
        if (cache.last_kid_refresh_at is not None
                and now - cache.last_kid_refresh_at < REFRESH_COOLDOWN_SECONDS):
            raise AuthError({"code": "invalid_token",
                             "description": f"Unknown signing key: {kid}"}, 401)
        cache.last_kid_refresh_at = now
    try:
        keys = _fetch_keys(authority)
    except (AuthError, _MetadataUnavailable, KeyError, TypeError) as error:
        raise AuthError({"code": "invalid_token",
                         "description": f"Unknown signing key: {kid}"}, 401) from error
    with _cache_lock:
        cache.keys = keys
        cache.keys_at = now
    key = select_key(keys, kid)
    if key is None:
        raise AuthError({"code": "invalid_token",
                         "description": f"Unknown signing key: {kid}"}, 401)
    return key


def get_signing_key(authority: str, kid: str) -> Any:
    key = select_key(get_keys(authority), kid)
    if key is None:
        key = _refresh_unknown_kid(authority, kid)
    return PyJWK.from_dict(key).key


def get_payload(token: str, authority: str, audience: str) -> Any:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as error:
        raise AuthError(
            {"code": "invalid_token",
             "description": "Unable to parse authentication token."},
            401) from error
    kid = header.get("kid")
    if not isinstance(kid, str) or not kid:
        raise AuthError({"code": "invalid_token",
                         "description": "Token header has no kid"}, 401)
    key = get_signing_key(authority, kid)
    try:
        # PyJWT does not verify at_hash, and it cannot be checked here anyway:
        # the API receives only the id_token, not the access token it hashes.
        payload = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=audience,
            issuer=authority,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.ExpiredSignatureError as error:
        raise AuthError(
            {"code": "token_expired",
             "description": "token is expired"},
            401) from error
    except jwt.PyJWTError as error:
        raise AuthError(
            {"code": "invalid_claims",
             "description": "Unable to validate authentication token."},
            401) from error
    if isinstance(payload.get("aud"), list):
        payload["aud"] = audience
    payload.setdefault("name", "")
    return payload


class IsPermitted(strawberry.BasePermission):
    # pylint: disable=too-few-public-methods
    message = "User is not authenticated"

    def has_permission(self, source: Any, info: Info, **kwargs) -> bool:
        if Settings().authority:
            token = get_token(info.context.request)
            get_payload(token, Settings().authority,
                        Settings().client_id)
        return True
