import base64
import http.client
import json
import logging
import time
from threading import Barrier, Event, Lock as ThreadLock, Thread

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from . import auth
from .auth import (AuthError, clear_cache, discovery_url, get_keys,
                   get_openid_configuration, get_payload, get_signing_key,
                   get_token, select_key)

# pylint: disable=redefined-outer-name,unused-argument

AUTHORITY = "https://issuer.example/realms/test"
AUDIENCE = "cma-client"


def generate_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return key, jwk


PRIVATE_KEY, PUBLIC_JWK = generate_key()
PUBLIC_JWK["kid"] = "key-1"
OTHER_PRIVATE_KEY, OTHER_JWK = generate_key()
OTHER_JWK["kid"] = "key-2"


class FakeResponse:
    # pylint: disable=too-few-public-methods
    def __init__(self, body):
        self.body = body

    def read(self):
        if isinstance(self.body, bytes):
            return self.body
        return json.dumps(self.body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


class FakeProvider:
    # pylint: disable=too-few-public-methods
    def __init__(self, discovery=None, jwks=None):
        self.discovery = (
            {"jwks_uri": f"{AUTHORITY}/jwks"}
            if discovery is None else discovery)
        self.jwks = {"keys": [PUBLIC_JWK]} if jwks is None else jwks
        self.calls = []
        self.error = None
        self.delay = 0.0
        self.hook = None
        self._lock = ThreadLock()

    def __call__(self, uri, timeout=None):
        assert timeout == auth.HTTP_TIMEOUT_SECONDS
        with self._lock:
            self.calls.append(uri)
            error = self.error
            discovery = self.discovery
            jwks = self.jwks
            hook = self.hook
        if hook is not None:
            hook(uri)
        if self.delay:
            time.sleep(self.delay)
        if error is not None:
            raise error
        if uri == discovery_url(AUTHORITY):
            return FakeResponse(discovery)
        if isinstance(discovery, dict) and uri == discovery.get("jwks_uri"):
            return FakeResponse(jwks)
        raise AssertionError(f"unexpected uri {uri}")


@pytest.fixture(autouse=True)
def clean_cache():
    clear_cache()
    yield
    clear_cache()


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(auth, "monotonic", lambda: now[0])
    return now


@pytest.fixture
def provider(monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(auth, "urlopen", fake)
    return fake


# pylint: disable=too-many-arguments,too-many-positional-arguments
def make_token(claims=None, kid="key-1", key=PRIVATE_KEY, algorithm="RS256",
               headers=None, keep_none=False):
    payload = {
        "iss": AUTHORITY,
        "aud": AUDIENCE,
        "sub": "user-1",
        "exp": int(time.time()) + 300,
        "name": "Test User",
    }
    for name, value in (claims or {}).items():
        if value is None and not keep_none:
            payload.pop(name, None)
        else:
            payload[name] = value
    token_headers = dict(headers or {})
    if kid is not None:
        token_headers["kid"] = kid
    return jwt.encode(payload, key, algorithm=algorithm, headers=token_headers)


def unverified_token(header):
    def encode(value):
        data = json.dumps(value).encode()
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
    return f"{encode(header)}.{encode({'sub': 'user-1'})}.signature"


def concurrently(call, count):
    barrier = Barrier(count)
    results = [None] * count

    def worker(index):
        barrier.wait()
        try:
            results[index] = call()
        except Exception as error:  # pylint: disable=broad-except
            results[index] = error

    threads = [Thread(target=worker, args=(index,), daemon=True)
               for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def jwk_with(**changes):
    entry = dict(PUBLIC_JWK)
    entry.update(changes)
    return entry


class TestGetToken:
    @staticmethod
    @pytest.mark.parametrize("header", [None, ""])
    def test_missing_header_raises(header):
        with pytest.raises(AuthError) as error:
            get_token(header)
        assert error.value.status_code == 401
        assert error.value.error["code"] == "authorization_header_missing"

    @staticmethod
    def test_non_bearer_scheme_raises():
        with pytest.raises(AuthError) as error:
            get_token("Basic abc")
        assert error.value.status_code == 401
        assert error.value.error["code"] == "invalid_header"

    @staticmethod
    def test_bearer_without_token_raises():
        with pytest.raises(AuthError) as error:
            get_token("Bearer")
        assert error.value.status_code == 401
        assert error.value.error["code"] == "invalid_header"

    @staticmethod
    def test_bearer_with_extra_parts_raises():
        with pytest.raises(AuthError) as error:
            get_token("Bearer a b")
        assert error.value.status_code == 401
        assert error.value.error["code"] == "invalid_header"

    @staticmethod
    def test_bearer_returns_token_case_insensitively():
        assert get_token("bearer abc") == "abc"


class TestDiscoveryUrl:
    # pylint: disable=too-few-public-methods
    @staticmethod
    @pytest.mark.parametrize("authority, expected", [
        ("https://example.test", "https://example.test/.well-known/openid-configuration"),
        ("https://example.test/", "https://example.test/.well-known/openid-configuration"),
        ("https://example.test/realms/test",
         "https://example.test/realms/test/.well-known/openid-configuration"),
        ("https://example.test/realms/test/",
         "https://example.test/realms/test/.well-known/openid-configuration"),
    ])
    def test_keeps_the_authority_path(authority, expected):
        assert discovery_url(authority) == expected


class TestOpenidConfiguration:
    @staticmethod
    def test_fetches_once_within_the_ttl(provider, clock):
        first = get_openid_configuration(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS - 1
        second = get_openid_configuration(AUTHORITY)

        assert first == second == provider.discovery
        assert provider.calls == [discovery_url(AUTHORITY)]

    @staticmethod
    def test_refetches_after_the_ttl(provider, clock):
        get_openid_configuration(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS
        get_openid_configuration(AUTHORITY)

        assert len(provider.calls) == 2

    @staticmethod
    def test_uses_cached_discovery_during_an_outage(provider, clock):
        first = get_openid_configuration(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        provider.error = OSError("provider down")

        assert get_openid_configuration(AUTHORITY) == first

    @staticmethod
    def test_fails_with_503_when_no_discovery_is_available(provider):
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_openid_configuration(AUTHORITY)

        assert error.value.status_code == 503
        assert error.value.error["code"] == "metadata_unavailable"

    @staticmethod
    def test_fails_with_503_past_the_stale_limit(provider, clock):
        get_openid_configuration(AUTHORITY)
        clock[0] += auth.MAX_STALE_SECONDS
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_openid_configuration(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    def test_invalid_json_is_a_503(provider):
        provider.discovery = b"not json"

        with pytest.raises(AuthError) as error:
            get_openid_configuration(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    @pytest.mark.parametrize("document", [
        None,
        "string",
        [],
        {},
        {"jwks_uri": None},
        {"jwks_uri": 42},
        {"jwks_uri": ""},
    ])
    def test_invalid_discovery_document_is_a_503(provider, document):
        provider.discovery = document

        with pytest.raises(AuthError) as error:
            get_openid_configuration(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    def test_bad_discovery_does_not_replace_cached_good(provider, clock):
        good = get_openid_configuration(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS
        provider.discovery = {"jwks_uri": None}

        assert get_openid_configuration(AUTHORITY) == good
        assert get_openid_configuration(AUTHORITY) == good
        clock[0] += auth.REFRESH_COOLDOWN_SECONDS
        assert get_openid_configuration(AUTHORITY) == good

    @staticmethod
    def test_cooldown_never_fetches_past_the_stale_limit(provider, clock):
        get_openid_configuration(AUTHORITY)
        clock[0] += auth.MAX_STALE_SECONDS + 1
        provider.error = OSError("provider down")

        with pytest.raises(AuthError):
            get_openid_configuration(AUTHORITY)
        calls_after_failure = len(provider.calls)

        for _ in range(10):
            with pytest.raises(AuthError) as error:
                get_openid_configuration(AUTHORITY)
            assert error.value.status_code == 503
        assert len(provider.calls) == calls_after_failure

    @staticmethod
    def test_cache_is_separate_per_authority(monkeypatch):
        seen = []

        def urlopen(uri, timeout=None):
            assert timeout == auth.HTTP_TIMEOUT_SECONDS
            seen.append(uri)
            if uri.startswith("https://one.test/"):
                return FakeResponse({"jwks_uri": "https://one.test/jwks"})
            return FakeResponse({"jwks_uri": "https://two.test/jwks"})

        monkeypatch.setattr(auth, "urlopen", urlopen)

        assert get_openid_configuration(
            "https://one.test")["jwks_uri"] == "https://one.test/jwks"
        assert get_openid_configuration(
            "https://two.test")["jwks_uri"] == "https://two.test/jwks"
        get_openid_configuration("https://one.test")

        assert len(seen) == 2

    @staticmethod
    def test_concurrent_requests_single_flight(provider):
        provider.delay = 0.05

        results = concurrently(
            lambda: get_openid_configuration(AUTHORITY), 6)

        assert all(result == provider.discovery for result in results)
        assert len(provider.calls) == 1

    @staticmethod
    def test_stale_discovery_is_served_while_refresh_is_hung(provider, clock):
        good = get_openid_configuration(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        started = Event()
        release = Event()

        def block(_uri):
            if not started.is_set():
                started.set()
                release.wait(5)

        provider.hook = block
        results = {}

        def refresh():
            results["discovery"] = get_openid_configuration(AUTHORITY)

        thread = Thread(target=refresh, daemon=True)
        thread.start()
        assert started.wait(2)
        before = time.monotonic()
        assert get_openid_configuration(AUTHORITY) == good
        elapsed = time.monotonic() - before
        release.set()
        thread.join(2)

        assert elapsed < 1
        assert results["discovery"] == good

    @staticmethod
    def test_failures_are_logged(provider, caplog):
        provider.error = OSError("provider down")

        with caplog.at_level(logging.WARNING):
            with pytest.raises(AuthError):
                get_openid_configuration(AUTHORITY)

        assert any("OpenID configuration" in message
                   for message in caplog.messages)


class TestKeys:
    @staticmethod
    def test_caches_discovery_and_keys(provider, clock):
        assert get_keys(AUTHORITY) == [PUBLIC_JWK]
        clock[0] += auth.CACHE_TTL_SECONDS - 1
        assert get_keys(AUTHORITY) == [PUBLIC_JWK]

        assert provider.calls == [
            discovery_url(AUTHORITY),
            provider.discovery["jwks_uri"],
        ]

    @staticmethod
    def test_refetches_after_the_ttl(provider, clock):
        get_keys(AUTHORITY)
        provider.jwks = {"keys": [OTHER_JWK]}
        clock[0] += auth.CACHE_TTL_SECONDS

        assert get_keys(AUTHORITY) == [OTHER_JWK]

    @staticmethod
    def test_stale_keys_are_served_during_an_outage(provider, clock):
        assert get_keys(AUTHORITY) == [PUBLIC_JWK]
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        provider.error = OSError("provider down")

        assert get_keys(AUTHORITY) == [PUBLIC_JWK]

    @staticmethod
    def test_refresh_attempts_during_an_outage_are_throttled(provider, clock):
        get_keys(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        provider.error = OSError("provider down")

        assert get_keys(AUTHORITY) == [PUBLIC_JWK]
        calls_after_failure = len(provider.calls)
        assert get_keys(AUTHORITY) == [PUBLIC_JWK]
        assert len(provider.calls) == calls_after_failure

        clock[0] += auth.REFRESH_COOLDOWN_SECONDS
        assert get_keys(AUTHORITY) == [PUBLIC_JWK]
        assert len(provider.calls) > calls_after_failure

    @staticmethod
    def test_cooldown_never_fetches_past_the_stale_limit(provider, clock):
        get_keys(AUTHORITY)
        clock[0] += auth.MAX_STALE_SECONDS + 1
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_keys(AUTHORITY)
        assert error.value.status_code == 503
        calls_after_failure = len(provider.calls)

        for _ in range(10):
            with pytest.raises(AuthError) as error:
                get_keys(AUTHORITY)
            assert error.value.status_code == 503
        assert len(provider.calls) == calls_after_failure

    @staticmethod
    def test_keys_expire_past_the_stale_limit(provider, clock):
        get_keys(AUTHORITY)
        clock[0] += auth.MAX_STALE_SECONDS
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_keys(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    def test_no_usable_keys_is_a_503(provider):
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_keys(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    @pytest.mark.parametrize("jwks", [
        {"keys": []},
        {"keys": "not-a-list"},
        {},
        [],
        None,
        "not-a-dict",
    ])
    def test_malformed_jwks_is_a_503(provider, jwks):
        provider.jwks = jwks

        with pytest.raises(AuthError) as error:
            get_keys(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    def test_discovery_without_jwks_uri_is_a_503(provider):
        provider.discovery = {}

        with pytest.raises(AuthError) as error:
            get_keys(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    def test_filters_unusable_jwks_entries(provider):
        provider.jwks = {"keys": [
            "not-a-dict",
            None,
            {"kty": "RSA"},
            jwk_with(kid=123),
            jwk_with(kid=""),
            jwk_with(kid="enc", use="enc"),
            jwk_with(kid="other-use", use="other"),
            jwk_with(kid="oaep", use="sig", alg="RSA-OAEP"),
            jwk_with(kid="rs512", alg="RS512"),
            {"kid": "no-n", "kty": "RSA", "e": PUBLIC_JWK["e"]},
            {"kid": "bad-n", "kty": "RSA", "n": "AAAA", "e": "AQAB"},
            {"kid": "okp", "kty": "OKP", "x": "abc"},
            PUBLIC_JWK,
        ]}

        assert get_keys(AUTHORITY) == [PUBLIC_JWK]

    @staticmethod
    def test_all_unusable_jwks_entries_is_a_503(provider):
        provider.jwks = {"keys": [
            "not-a-dict",
            jwk_with(kid="enc", use="enc"),
            jwk_with(kid="oaep", alg="RSA-OAEP"),
        ]}

        with pytest.raises(AuthError) as error:
            get_keys(AUTHORITY)

        assert error.value.status_code == 503

    @staticmethod
    @pytest.mark.parametrize("error", [
        http.client.IncompleteRead(b"partial"),
        http.client.BadStatusLine("garbage"),
    ])
    def test_transport_http_exceptions_are_a_503(provider, error):
        provider.error = error

        with pytest.raises(AuthError) as exception:
            get_keys(AUTHORITY)

        assert exception.value.status_code == 503

    @staticmethod
    def test_transport_http_exception_serves_stale_keys(provider, clock):
        get_keys(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        provider.error = http.client.IncompleteRead(b"partial")

        assert get_keys(AUTHORITY) == [PUBLIC_JWK]

    @staticmethod
    def test_concurrent_requests_single_flight(provider):
        provider.delay = 0.05

        results = concurrently(lambda: get_keys(AUTHORITY), 6)

        assert all(result == [PUBLIC_JWK] for result in results)
        assert provider.calls == [
            discovery_url(AUTHORITY),
            provider.discovery["jwks_uri"],
        ]

    @staticmethod
    def test_stale_keys_are_served_while_refresh_is_hung(provider, clock):
        get_keys(AUTHORITY)
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        started = Event()
        release = Event()

        def block(_uri):
            if not started.is_set():
                started.set()
                release.wait(5)

        provider.hook = block
        results = {}

        def refresh():
            results["keys"] = get_keys(AUTHORITY)

        thread = Thread(target=refresh, daemon=True)
        thread.start()
        assert started.wait(2)
        before = time.monotonic()
        keys = get_keys(AUTHORITY)
        elapsed = time.monotonic() - before
        release.set()
        thread.join(2)

        assert keys == [PUBLIC_JWK]
        assert elapsed < 1
        assert results["keys"] == [PUBLIC_JWK]


class TestSelectKey:
    @staticmethod
    def test_returns_the_matching_key():
        assert select_key([PUBLIC_JWK, OTHER_JWK], "key-2") is OTHER_JWK

    @staticmethod
    def test_returns_none_when_no_key_matches():
        assert select_key([PUBLIC_JWK], "key-2") is None

    @staticmethod
    def test_ignores_malformed_entries():
        assert select_key(
            ["not-a-dict", None, PUBLIC_JWK],
            "key-1") is PUBLIC_JWK


class TestGetPayload:
    # pylint: disable=too-many-public-methods
    @staticmethod
    def test_valid_token_returns_claims(provider):
        payload = get_payload(make_token(), AUTHORITY, AUDIENCE)

        assert payload["sub"] == "user-1"
        assert payload["iss"] == AUTHORITY
        assert payload["aud"] == AUDIENCE
        assert payload["name"] == "Test User"

    @staticmethod
    def test_repeated_requests_make_no_further_idp_calls(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        get_payload(make_token(), AUTHORITY, AUDIENCE)

        assert provider.calls == [
            discovery_url(AUTHORITY),
            provider.discovery["jwks_uri"],
        ]

    @staticmethod
    def test_clear_cache_forces_a_refetch(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        clear_cache()
        get_payload(make_token(), AUTHORITY, AUDIENCE)

        assert len(provider.calls) == 4

    @staticmethod
    def test_concurrent_valid_requests_single_flight(provider):
        provider.delay = 0.05
        token = make_token()

        results = concurrently(
            lambda: get_payload(token, AUTHORITY, AUDIENCE), 6)

        assert all(isinstance(result, dict) for result in results)
        assert len(provider.calls) == 2

    @staticmethod
    def test_fresh_keys_do_not_wait_for_a_junk_kid_refresh(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        started = Event()
        release = Event()

        def block(_uri):
            if not started.is_set():
                started.set()
                release.wait(5)

        provider.hook = block
        results = {}

        def junk_kid():
            try:
                get_payload(make_token(kid="junk", key=OTHER_PRIVATE_KEY),
                            AUTHORITY, AUDIENCE)
            except AuthError as error:
                results["error"] = error

        thread = Thread(target=junk_kid, daemon=True)
        thread.start()
        assert started.wait(2)
        before = time.monotonic()
        payload = get_payload(make_token(), AUTHORITY, AUDIENCE)
        elapsed = time.monotonic() - before
        release.set()
        thread.join(2)

        assert payload["sub"] == "user-1"
        assert elapsed < 1
        assert results["error"].status_code == 401

    @staticmethod
    def test_concurrent_unknown_kid_refresh_is_single_flight(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        provider.jwks = {"keys": [OTHER_JWK]}
        provider.delay = 0.05
        token = make_token(kid="key-2", key=OTHER_PRIVATE_KEY)

        results = concurrently(
            lambda: get_payload(token, AUTHORITY, AUDIENCE), 6)

        assert all(isinstance(result, dict) for result in results)
        assert len(provider.calls) == 3

    @staticmethod
    def test_audience_list_is_normalised(provider):
        payload = get_payload(
            make_token({"aud": [AUDIENCE, "another-audience"]}),
            AUTHORITY, AUDIENCE)

        assert payload["aud"] == AUDIENCE

    @staticmethod
    @pytest.mark.parametrize("name", [123, ["some"]])
    def test_non_string_name_defaults_to_empty(provider, name):
        payload = get_payload(make_token({"name": name}), AUTHORITY, AUDIENCE)

        assert payload["name"] == ""

    @staticmethod
    def test_missing_name_defaults_to_empty(provider):
        payload = get_payload(make_token({"name": None}), AUTHORITY, AUDIENCE)

        assert payload["name"] == ""

    @staticmethod
    def test_null_name_defaults_to_empty(provider):
        token = make_token({"name": None}, keep_none=True)
        unverified = jwt.decode(token, options={"verify_signature": False})
        assert unverified["name"] is None

        payload = get_payload(token, AUTHORITY, AUDIENCE)

        assert payload["name"] == ""

    @staticmethod
    @pytest.mark.parametrize("token", [
        "not-a-jwt",
        "a.b.c",
    ])
    def test_malformed_token_returns_401(provider, token):
        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401
        assert provider.calls == []

    @staticmethod
    @pytest.mark.parametrize("kid", [None, "", 123])
    def test_missing_kid_returns_401(provider, kid):
        token = make_token(kid=None) if kid is None else unverified_token(
            {"alg": "RS256", "kid": kid})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401
        assert provider.calls == []

    @staticmethod
    def test_expired_token_returns_401(provider):
        token = make_token(
            {"exp": int(time.time()) - int(auth.JWT_LEEWAY_SECONDS) - 10})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401
        assert error.value.error["code"] == "token_expired"

    @staticmethod
    def test_expired_token_within_leeway_is_accepted(provider):
        token = make_token({"exp": int(time.time()) - 10})

        assert get_payload(token, AUTHORITY, AUDIENCE)["sub"] == "user-1"

    @staticmethod
    def test_future_iat_within_leeway_is_accepted(provider):
        token = make_token({"iat": int(time.time()) + 5})

        assert get_payload(token, AUTHORITY, AUDIENCE)["sub"] == "user-1"

    @staticmethod
    def test_future_iat_beyond_leeway_is_rejected(provider):
        token = make_token(
            {"iat": int(time.time()) + int(auth.JWT_LEEWAY_SECONDS) + 60})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401

    @staticmethod
    @pytest.mark.parametrize("claim", ["exp", "iss", "aud", "sub"])
    def test_missing_required_claim_returns_401(provider, claim):
        token = make_token({claim: None})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401
        assert error.value.error["code"] == "invalid_claims"

    @staticmethod
    @pytest.mark.parametrize("subject", ["", 123])
    def test_invalid_subject_returns_401(provider, subject):
        token = make_token({"sub": subject})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401
        assert error.value.error["code"] == "invalid_claims"

    @staticmethod
    def test_wrong_issuer_returns_401(provider):
        token = make_token({"iss": "https://other.example/"})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401

    @staticmethod
    def test_wrong_audience_returns_401(provider):
        token = make_token({"aud": "other-client"})

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401

    @staticmethod
    def test_wrong_signature_returns_401(provider):
        token = make_token(key=OTHER_PRIVATE_KEY)

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401

    @staticmethod
    @pytest.mark.parametrize("algorithm, key", [
        ("RS512", PRIVATE_KEY),
        ("HS256", "shared-secret-that-is-at-least-32-bytes-long"),
    ])
    def test_other_algorithms_return_401(provider, algorithm, key):
        token = make_token(algorithm=algorithm, key=key)

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401

    @staticmethod
    def test_unknown_kid_refreshes_once_per_cooldown(provider, clock):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        token = make_token(kid="key-2", key=OTHER_PRIVATE_KEY)

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)
        assert error.value.status_code == 401
        assert len(provider.calls) == 3

        with pytest.raises(AuthError):
            get_payload(token, AUTHORITY, AUDIENCE)
        assert len(provider.calls) == 3

        clock[0] += auth.REFRESH_COOLDOWN_SECONDS
        with pytest.raises(AuthError):
            get_payload(token, AUTHORITY, AUDIENCE)
        assert len(provider.calls) == 4

    @staticmethod
    def test_unknown_kid_error_does_not_echo_the_kid(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        token = make_token(kid="secret-kid-xyz", key=OTHER_PRIVATE_KEY)

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert "secret-kid-xyz" not in json.dumps(error.value.error)

    @staticmethod
    def test_unknown_kid_refresh_accepts_a_rotated_key(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        provider.jwks = {"keys": [OTHER_JWK]}

        payload = get_payload(
            make_token(kid="key-2", key=OTHER_PRIVATE_KEY),
            AUTHORITY, AUDIENCE)

        assert payload["sub"] == "user-1"
        assert len(provider.calls) == 3

    @staticmethod
    def test_failed_unknown_kid_refresh_returns_401(provider):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_payload(
                make_token(kid="key-2", key=OTHER_PRIVATE_KEY),
                AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401
        assert get_payload(make_token(), AUTHORITY, AUDIENCE)[
            "sub"] == "user-1"

    @staticmethod
    def test_cached_keys_work_during_an_outage(provider, clock):
        get_payload(make_token(), AUTHORITY, AUDIENCE)
        clock[0] += auth.CACHE_TTL_SECONDS + 1
        provider.error = OSError("provider down")

        payload = get_payload(make_token(), AUTHORITY, AUDIENCE)

        assert payload["sub"] == "user-1"

    @staticmethod
    def test_no_usable_keys_returns_503(provider):
        provider.error = OSError("provider down")

        with pytest.raises(AuthError) as error:
            get_payload(make_token(), AUTHORITY, AUDIENCE)

        assert error.value.status_code == 503

    @staticmethod
    def test_no_usable_keys_retries_are_throttled(provider, clock):
        provider.error = OSError("provider down")
        with pytest.raises(AuthError):
            get_payload(make_token(), AUTHORITY, AUDIENCE)
        calls_after_failure = len(provider.calls)

        with pytest.raises(AuthError) as error:
            get_payload(make_token(), AUTHORITY, AUDIENCE)
        assert error.value.status_code == 503
        assert len(provider.calls) == calls_after_failure

        clock[0] += auth.REFRESH_COOLDOWN_SECONDS
        with pytest.raises(AuthError):
            get_payload(make_token(), AUTHORITY, AUDIENCE)
        assert len(provider.calls) > calls_after_failure

    @staticmethod
    def test_decode_type_error_returns_401(provider, monkeypatch):
        token = make_token()

        def failing_decode(*_args, **_kwargs):
            raise TypeError("unexpected key type")

        monkeypatch.setattr(auth.jwt, "decode", failing_decode)

        with pytest.raises(AuthError) as error:
            get_payload(token, AUTHORITY, AUDIENCE)

        assert error.value.status_code == 401

    @staticmethod
    def test_key_construction_failure_returns_401(provider, monkeypatch):
        get_keys(AUTHORITY)

        class BrokenJWK:  # pylint: disable=too-few-public-methods
            @staticmethod
            def from_dict(_entry):
                raise TypeError("bad key")

        monkeypatch.setattr(auth, "PyJWK", BrokenJWK)

        with pytest.raises(AuthError) as error:
            get_signing_key(AUTHORITY, "key-1")

        assert error.value.status_code == 401
