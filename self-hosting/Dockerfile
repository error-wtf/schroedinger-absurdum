FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS base
# The pinned base predates these fixes. A fresh build must not regress below them.
RUN apt-get update \
 && apt-get install -y --no-install-recommends --only-upgrade libssl3t64 openssl openssl-provider-legacy libzstd1 \
 && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libssl3t64)" ge 3.5.10-1~deb13u1 \
 && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libzstd1)" ge 1.5.7+dfsg-1+deb13u1 \
 && apt-get clean \
 && find /var/lib/apt/lists -maxdepth 1 -type f -delete

FROM base AS dependencies
COPY --chmod=0644 requirements-mcp.lock /build/
RUN pip --disable-pip-version-check install --no-cache-dir --require-hashes --only-binary=:all: \
      --target /locked -r /build/requirements-mcp.lock

FROM base AS runtime
WORKDIR /app
# The service needs the locked runtime packages, not pip or its vendored code.
RUN python -m pip --disable-pip-version-check uninstall -y pip
COPY --from=dependencies /locked/ /usr/local/lib/python3.13/site-packages/
COPY --chmod=0644 persona_mcp.py engine.py snapshot_verify.py snapshot_updates.py snapshot_catalog.py persona_sources.py version.py /app/
COPY --chmod=0644 packaging/persona_package.py /app/packaging/persona_package.py
COPY personas /app/personas
COPY templates /app/templates
COPY --chmod=0644 denylist.txt PERSONA_SCHEMA.json PERSONA_CHANGELOG.md /app/
COPY --chmod=0644 public-release/LICENSE /app/public-release/LICENSE
RUN python -B packaging/persona_package.py /app/catalog && chmod -R a+rX /app/catalog /app/personas /app/templates
USER 65532:65532
ENTRYPOINT ["python", "-B", "persona_mcp.py", "--transport", "streamable-http", "--bind", "0.0.0.0"]
CMD ["--host", "localhost:8000", "--host", "127.0.0.1:8000", "--catalog-dir", "/app/catalog"]
