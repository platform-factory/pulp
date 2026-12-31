# Pulp with only its Python part. To upgrade, see README.md.
FROM docker.io/library/python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS build
COPY requirements.txt /
# Each package must match its checksum. Two are published only as source, so they are built here.
RUN python -m venv /app && /app/bin/pip install --no-cache-dir --require-hashes --only-binary :all: \
      --no-binary drf-access-policy,json-stream-rs-tokenizer -r /requirements.txt \
 && /app/bin/pip uninstall -qy pip

FROM docker.io/library/python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e
RUN apk upgrade --no-cache && pip uninstall -qy pip --root-user-action=ignore
COPY --from=build /app /app
COPY config/ /config/
ENV PATH=/app/bin:/usr/local/bin:/usr/bin:/bin HOME=/tmp PYTHONDONTWRITEBYTECODE=1 \
    DJANGO_SETTINGS_MODULE=pulpcore.app.settings PULP_SETTINGS=/config/settings.py PYTHONPATH=/config/python
USER 10001
EXPOSE 24816 24817
