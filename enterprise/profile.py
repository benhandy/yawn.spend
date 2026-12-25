"""Shared Django configuration. No database connection or environment selection."""


def application_settings():
    from pilot import settings as pilot

    root = pilot.ROOT
    # Resolve the authenticated seat before CSRF accesses a multipart body.
    middleware = pilot.MIDDLEWARE.copy()
    auth = "django.contrib.auth.middleware.AuthenticationMiddleware"
    middleware.remove(auth)
    csrf = middleware.index("django.middleware.csrf.CsrfViewMiddleware")
    middleware[csrf:csrf] = [auth, "enterprise.intake.authorize_upload"]
    middleware.insert(middleware.index("pilot.boundary.local"), "enterprise.intake.cost_envelope")
    middleware.insert(0, "enterprise.ops.measure")
    middleware.insert(middleware.index("pilot.boundary.local") + 1, "enterprise.limits.local_identity")
    return {key: value for key, value in vars(pilot).items() if key.isupper()} | dict(
        STATE=root / "private/enterprise",
        ROOT_URLCONF="enterprise.urls",
        INSTALLED_APPS=[*pilot.INSTALLED_APPS[:-1], "enterprise"],
        TEMPLATES=[dict(pilot.TEMPLATES[0], DIRS=[root / "enterprise/templates", root / "pilot/templates"])],
        AUTH_PASSWORD_VALIDATORS=[
            {"NAME": "django.contrib.auth.password_validation." + name + "Validator", "OPTIONS": options}
            for name, options in [
                ("UserAttributeSimilarity", {}), ("MinimumLength", {"min_length": 12}),
                ("CommonPassword", {}), ("NumericPassword", {}),
            ]
        ],
        PASSWORD_RESET_TIMEOUT=1800,
        MIDDLEWARE=middleware,
        OPS_PATH=None,
    )
