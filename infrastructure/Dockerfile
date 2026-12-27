# Build only from the tracked files selected by infrastructure/images.sh.
FROM python:3.13.18-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS source
WORKDIR /srv
COPY . .
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

FROM source AS site
ARG YAWN_SITE_ORIGIN
ARG YAWN_APP_ORIGIN
RUN YAWN_SITE_PROFILE=release YAWN_SITE_ORIGIN="$YAWN_SITE_ORIGIN" YAWN_APP_ORIGIN="$YAWN_APP_ORIGIN" python -m public.build

FROM scratch AS assets
COPY --from=site /srv/reports/site/ /

FROM source AS rehearsal
RUN python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes \
    -r enterprise/requirements-3.13.lock -r enterprise/requirements.txt -r enterprise/runtime.lock
USER 10001:10001
# Run only the disconnected config tests. No listeners, identity or database.
CMD ["python", "-m", "unittest", "enterprise.runtime_verification.Configuration"]
