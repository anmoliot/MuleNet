FROM python:3.13.18-slim@sha256:7249d5587b78209a006dc4a3b5340678f84ea729239193aa559962cd8c1fce50 AS dependencies
WORKDIR /app
RUN pip install --no-cache-dir uv==0.13.9
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project

# Assemble only signed Wolfi packages in a separate, empty root; no Alpine files enter it.
FROM alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2 AS runtime-root
ARG OS_PATCH_EPOCH=2026-12-09
RUN test -n "$OS_PATCH_EPOCH" && apk add --no-cache ca-certificates wget
RUN mkdir -p /wolfi-keys /rootfs \
    && wget -q -O /wolfi-keys/wolfi-signing.rsa.pub https://packages.wolfi.dev/os/wolfi-signing.rsa.pub \
    && echo 'f0031424cf46f7db780ce63a45f0fd6aa6f85f601e6bb3b7a91fe3d4d5b7d2cc  /wolfi-keys/wolfi-signing.rsa.pub' | sha256sum -c -
COPY ml_service/runtime-packages.lock /runtime-packages.lock
RUN test -s /runtime-packages.lock \
    && xargs apk --root /rootfs --initdb --no-cache --no-scripts \
    --keys-dir /wolfi-keys --repository https://packages.wolfi.dev/os add < /runtime-packages.lock
RUN chroot /rootfs /usr/bin/python3.13 -m venv --without-pip /app/.venv
COPY --from=dependencies /app/.venv/lib/python3.13/site-packages /rootfs/app/.venv/lib/python3.13/site-packages

FROM scratch
COPY --from=runtime-root /rootfs/ /
WORKDIR /app
COPY ml_service/ ./
COPY pyproject.toml uv.lock ./
USER 10001:10001
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PATH=/app/.venv/bin:/usr/bin:/bin
RUN ["/app/.venv/bin/python", "-c", "import ssl,sqlite3,numpy,scipy,torch,torch_geometric,xgboost,skops,fastapi; print(ssl.OPENSSL_VERSION)"]
EXPOSE 8000
CMD ["/app/.venv/bin/python", "-m", "uvicorn", "serving:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--limit-concurrency", "16"]
