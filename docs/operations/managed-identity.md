# Rehearse managed identity

This is a local exercise for the [controlled stage](controlled-stage.md). It uses fictional subjects, disposable signing keys and HTTP on loopback. Anyone at the machine can choose a fixture. Keep staging and production disabled.

## Signing key rehearsal

Each sign-in checks the issuer’s [discovery document](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfigurationValidation) before redirect and before exchanging the code. The fixed loopback destinations and [S256 PKCE](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1) cannot change through discovery. Each signed assertion needs a current [published signing key](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys) and a matching public key installed at process start. The app never follows [URLs supplied in token headers](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.10) or reuses a cached key set after a fetch failure.

Use a disposable stage. Stop the entire stack before changing pins. In `yawn/`, prepare a separate candidate with the pinned interpreter and copy **only** the previous public key for overlap.

```sh
(
  set -eu
  umask 077
  control="$PWD/private/stage/control"
  test -f "$control/issuer/public.pem"
  test ! -e "$control/issuer-next"
  YAWN_ENV=local YAWN_RUNTIME=stage-test YAWN_ISSUER_DIR="$control/issuer-next" \
    .stage-tools/venv/bin/python -m enterprise.issuer prepare
  cp "$control/issuer/public.pem" "$control/issuer-next/previous.pem"
)
```

Move the current issuer directory to protected offline storage. Move the complete candidate into its place as `issuer`. Keep the issuer origin unchanged. Restart and verify sign-in. Allow at least the five-minute maximum assertion lifetime, then stop the stack, move `previous.pem` outside the issuer directory and restart. Test sign-in again. If a key is suspected compromised, skip overlap and revoke affected sessions separately. Removing a key blocks new assertions. Existing Django sessions have their own lifecycle.

Run `python -m enterprise test enterprise.test_oidc enterprise.test_managed` with the [disposable enterprise test setup](../workspace/business.md). The tests exercise overlap and retirement using fresh synthetic keys, including removal from the published set while an old pin is still installed.

## Session assurance

The local flow requests [fresh authentication](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest) and checks that the signed authentication time falls between flow start and token issue. On the next request, a changed issuer or subject, inactive account, missing session binding or newly required MFA without an [MFA claim](https://www.rfc-editor.org/rfc/rfc8176.html#section-2) ends access before protected upload handling. Existing sessions from an earlier build need one fresh sign-in. The [strict rehearsal](identity-check.md) checks password and counter proofs with either of two issuers. The default browser fixture asserts only `test`. Tests supply signed synthetic MFA claims to exercise enforcement. They do not demonstrate a second factor.

The account action to sign out other sessions requires fresh proof. It rotates the [Django session authentication hash](https://docs.djangoproject.com/en/5.2/topics/auth/default/#session-invalidation-on-password-change). Pending reverification in a revoked browser cannot restore access. Provider-initiated logout and real managed recovery remain unverified.

Before any hosted use, independently verify HTTPS issuer ownership, key custody, provider metadata and rollover policy, identity recovery, MFA enforcement, revocation propagation and failure handling against the approved provider. No hosted listener or provider connection is enabled here.
