import http.client
import json
import logging
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic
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
JWT_LEEWAY_SECONDS = 30

METADATA_UNAVAILABLE = {
    "code": "metadata_unavailable",
    "description": "OpenID provider metadata could not be retrieved",
}

logger = logging.getLogger(__name__)


class AuthError(Exception):
    def __init__(self, error, status_code):
        super().__init__(error)
        self.error = error
        self.status_code = status_code


class _MetadataUnavailable(Exception):
    pass


@dataclass
class _AuthorityCache:
    # pylint: disable=too-many-instance-attributes
    discovery: Optional[dict] = None
    discovery_at: float = 0.0
    last_discovery_attempt_at: Optional[float] = None
    keys: Optional[List[dict]] = None
    keys_at: float = 0.0
    last_keys_attempt_at: Optional[float] = None
    last_kid_refresh_at: Optional[float] = None
    discovery_lock: Lock = field(default_factory=Lock)
    keys_lock: Lock = field(default_factory=Lock)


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
    except (OSError, ValueError, TypeError, http.client.HTTPException) as error:
        raise _MetadataUnavailable(str(error)) from error


def _validate_discovery(document: Any) -> dict:
    if (not isinstance(document, dict)
            or not isinstance(document.get("jwks_uri"), str)
            or not document.get("jwks_uri")):
        raise _MetadataUnavailable("Invalid OpenID Configuration document")
    return document


def _get_discovery_locked(cache: _AuthorityCache, authority: str) -> Any:
    now = monotonic()
    if (cache.discovery is not None
            and now - cache.discovery_at < CACHE_TTL_SECONDS):
        return cache.discovery
    if (cache.last_discovery_attempt_at is not None
            and now - cache.last_discovery_attempt_at
            < REFRESH_COOLDOWN_SECONDS):
        if (cache.discovery is not None
                and now - cache.discovery_at < MAX_STALE_SECONDS):
            return cache.discovery
        raise AuthError(METADATA_UNAVAILABLE, 503)
    cache.last_discovery_attempt_at = now
    try:
        discovery = _validate_discovery(
            _fetch_json(discovery_url(authority)))
    except _MetadataUnavailable as error:
        logger.warning(
            "OpenID configuration from %s could not be retrieved: %s",
            authority, error)
        if (cache.discovery is not None
                and now - cache.discovery_at < MAX_STALE_SECONDS):
            return cache.discovery
        raise AuthError(METADATA_UNAVAILABLE, 503) from error
    cache.discovery = discovery
    cache.discovery_at = now
    return discovery


def get_openid_configuration(authority: str) -> Any:
    cache = _get_cache(authority)
    now = monotonic()
    discovery = cache.discovery
    discovered_at = cache.discovery_at
    if discovery is not None and now - discovered_at < CACHE_TTL_SECONDS:
        return discovery
    if cache.discovery_lock.acquire(blocking=False):
        try:
            return _get_discovery_locked(cache, authority)
        finally:
            cache.discovery_lock.release()
    if discovery is not None and now - discovered_at < MAX_STALE_SECONDS:
        return discovery
    with cache.discovery_lock:
        return _get_discovery_locked(cache, authority)


def _usable_keys(keys: Any) -> List[dict]:
    if not isinstance(keys, list):
        raise _MetadataUnavailable("JWKS did not contain a key list")
    usable = []
    for entry in keys:
        if not isinstance(entry, dict):
            continue
        kid = entry.get("kid")
        if not isinstance(kid, str) or not kid:
            continue
        if entry.get("kty") != "RSA":
            continue
        use = entry.get("use")
        if use is not None and use != "sig":
            continue
        alg = entry.get("alg")
        if alg is not None and alg != "RS256":
            continue
        try:
            PyJWK.from_dict(entry).key
        except (jwt.PyJWTError, TypeError, ValueError, KeyError,
                AttributeError):
            continue
        usable.append(entry)
    if not usable:
        raise _MetadataUnavailable("JWKS contained no usable signing keys")
    return usable


def _fetch_keys(authority: str) -> List[dict]:
    discovery = _validate_discovery(get_openid_configuration(authority))
    data = _fetch_json(discovery["jwks_uri"])
    if not isinstance(data, dict):
        raise _MetadataUnavailable(
            "JWKS endpoint did not return a JSON object")
    return _usable_keys(data.get("keys"))


def _get_keys_locked(cache: _AuthorityCache, authority: str) -> List[dict]:
    now = monotonic()
    if cache.keys is not None and now - cache.keys_at < CACHE_TTL_SECONDS:
        return cache.keys
    if (cache.last_keys_attempt_at is not None
            and now - cache.last_keys_attempt_at
            < REFRESH_COOLDOWN_SECONDS):
        if (cache.keys is not None
                and now - cache.keys_at < MAX_STALE_SECONDS):
            return cache.keys
        raise AuthError(METADATA_UNAVAILABLE, 503)
    cache.last_keys_attempt_at = now
    try:
        keys = _fetch_keys(authority)
    except (AuthError, _MetadataUnavailable, KeyError, TypeError) as error:
        logger.warning("JWKS for %s could not be retrieved: %s",
                       authority, error)
        if (cache.keys is not None
                and now - cache.keys_at < MAX_STALE_SECONDS):
            return cache.keys
        if isinstance(error, AuthError):
            raise
        raise AuthError(METADATA_UNAVAILABLE, 503) from error
    cache.keys = keys
    cache.keys_at = now
    return keys


def get_keys(authority: str) -> List[dict]:
    cache = _get_cache(authority)
    now = monotonic()
    keys = cache.keys
    keys_at = cache.keys_at
    if keys is not None and now - keys_at < CACHE_TTL_SECONDS:
        return keys
    if cache.keys_lock.acquire(blocking=False):
        try:
            return _get_keys_locked(cache, authority)
        finally:
            cache.keys_lock.release()
    if keys is not None and now - keys_at < MAX_STALE_SECONDS:
        return keys
    with cache.keys_lock:
        return _get_keys_locked(cache, authority)


def select_key(keys: List[dict], kid: str) -> Optional[dict]:
    return next((key for key in keys
                 if isinstance(key, dict) and key.get("kid") == kid), None)


def _unknown_kid_error() -> AuthError:
    return AuthError({"code": "invalid_token",
                      "description": "Unknown signing key"}, 401)


def _refresh_unknown_kid(authority: str, kid: str) -> dict:
    cache = _get_cache(authority)
    with cache.keys_lock:
        now = monotonic()
        key = select_key(cache.keys or [], kid)
        if key is not None:
            return key
        if (cache.last_kid_refresh_at is not None
                and now - cache.last_kid_refresh_at
                < REFRESH_COOLDOWN_SECONDS):
            raise _unknown_kid_error()
        cache.last_kid_refresh_at = now
        try:
            keys = _fetch_keys(authority)
        except (AuthError, _MetadataUnavailable, KeyError, TypeError) as error:
            logger.warning("JWKS refresh for %s failed: %s", authority, error)
            raise _unknown_kid_error() from error
        cache.keys = keys
        cache.keys_at = now
        key = select_key(keys, kid)
        if key is None:
            raise _unknown_kid_error()
        return key


def get_signing_key(authority: str, kid: str) -> Any:
    key = select_key(get_keys(authority), kid)
    if key is None:
        key = _refresh_unknown_kid(authority, kid)
    try:
        return PyJWK.from_dict(key).key
    except (jwt.PyJWTError, TypeError, ValueError, KeyError,
            AttributeError) as error:
        raise AuthError(
            {"code": "invalid_token",
             "description": "Unable to use signing key"}, 401) from error


def get_payload(token: str, authority: str, audience: str) -> Any:
    try:
        header = jwt.get_unverified_header(token)
    except (jwt.PyJWTError, TypeError, ValueError, AttributeError) as error:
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
            leeway=JWT_LEEWAY_SECONDS,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.ExpiredSignatureError as error:
        raise AuthError(
            {"code": "token_expired",
             "description": "token is expired"},
            401) from error
    except (jwt.PyJWTError, TypeError, ValueError, AttributeError) as error:
        raise AuthError(
            {"code": "invalid_claims",
             "description": "Unable to validate authentication token."},
            401) from error
    if isinstance(payload.get("aud"), list):
        payload["aud"] = audience
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise AuthError(
            {"code": "invalid_claims",
             "description": "Invalid subject claim"},
            401)
    if not isinstance(payload.get("name"), str):
        payload["name"] = ""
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
