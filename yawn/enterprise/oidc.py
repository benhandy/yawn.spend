"""Restricted OIDC profile for the loopback issuer and relying party."""
import base64
import hashlib
import json

from cryptography.hazmat.primitives import serialization as pem
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

DISCOVERY = "/.well-known/openid-configuration"
KEYS = "/jwks"


def metadata(origin):
    return dict(issuer=origin, authorization_endpoint=origin + "/authorize", token_endpoint=origin + "/token",
                jwks_uri=origin + KEYS, response_types_supported=["code"], subject_types_supported=["public"],
                grant_types_supported=["authorization_code"], token_endpoint_auth_methods_supported=["none"],
                id_token_signing_alg_values_supported=["RS256"], code_challenge_methods_supported=["S256"],
                authorization_response_iss_parameter_supported=True)


def public_keys(directory):
    """Only operator-installed keys are trusted. Overlap is optional and explicit."""
    keys = {}
    for name in ("public.pem", "previous.pem"):
        path = directory / name
        try:
            info = path.lstat()
        except FileNotFoundError:
            if name == "previous.pem":
                continue
            raise
        if (path.is_symlink() or not path.is_file() or info.st_mode & 0o077
                or info.st_uid != directory.stat().st_uid or info.st_size > 4096):
            raise ValueError("Invalid issuer pin")
        key = pem.load_pem_public_key(path.read_bytes())
        if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048 or key_id(key) in keys:
            raise ValueError("Invalid issuer pin")
        keys[key_id(key)] = key
    return keys


def key_id(public_key):
    der = public_key.public_bytes(pem.Encoding.DER, pem.PublicFormat.SubjectPublicKeyInfo)
    return base64.urlsafe_b64encode(hashlib.sha256(der).digest()).rstrip(b"=").decode("ascii")


def jwk(key):
    values = RSAAlgorithm.to_jwk(key, as_dict=True)
    return dict(kty="RSA", e=values["e"], n=values["n"], kid=key_id(key), use="sig", alg="RS256")


def document(body):
    def unique(pairs):
        result = dict(pairs)
        if len(pairs) != len(result):
            raise ValueError("Duplicate member")
        return result

    try:
        result = json.loads(body.decode("utf-8"), object_pairs_hook=unique)
    except RecursionError:
        raise ValueError("Invalid issuer response") from None
    if not isinstance(result, dict):
        raise ValueError("Invalid issuer response")
    return result


def signing_key(header, published, pins, *, node_profile=False):
    """Match the *entire* published RSA key to a local pin. Never follow a JWT URL."""
    kid = header.get("kid")
    expected = {"alg": "RS256", "kid": kid}
    if not node_profile:
        expected["typ"] = "JWT"
    if not isinstance(kid, str) or kid not in pins or header != expected:
        raise ValueError("Unknown signing key or unsupported token header")
    keys = published.get("keys")
    if not isinstance(keys, list) or not 1 <= len(keys) <= len(pins):
        raise ValueError("Invalid key set")
    seen = set()
    for item in keys:
        name = item.get("kid") if isinstance(item, dict) else None
        if (not isinstance(name, str) or name in seen or name not in pins
                or item != jwk(pins[name])):
            raise ValueError("Invalid signing key")
        seen.add(name)
    if kid not in seen:
        raise ValueError("Retired signing key")
    return pins[kid]
