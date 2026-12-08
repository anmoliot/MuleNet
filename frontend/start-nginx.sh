#!/bin/sh
set -eu

export MULENET_OIDC_BROWSER_ORIGIN="${MULENET_OIDC_BROWSER_ORIGIN:-}"
if [ -n "$MULENET_OIDC_BROWSER_ORIGIN" ]; then
    case "$MULENET_OIDC_BROWSER_ORIGIN" in
        *[!a-zA-Z0-9.:/-]*) echo 'Invalid explicit OIDC browser origin; refusing generated CSP' >&2; exit 1 ;;
    esac
    if ! printf '%s' "$MULENET_OIDC_BROWSER_ORIGIN" | grep -Eq '^https://[a-zA-Z0-9.-]+(:[0-9]+)?$|^http://(localhost|127\.0\.0\.1)(:[0-9]+)?$'; then
        echo 'Invalid explicit OIDC browser origin; refusing generated CSP' >&2
        exit 1
    fi
fi
export MULENET_BACKEND_ORIGIN="${MULENET_BACKEND_ORIGIN:-http://backend:8080}"
if [ "$MULENET_BACKEND_ORIGIN" != 'http://backend:8080' ]; then
    case "$MULENET_BACKEND_ORIGIN" in
        *[!a-zA-Z0-9.:/-]*) echo 'Invalid backend origin' >&2; exit 1 ;;
    esac
    if [ "${MULENET_ALLOW_LOCAL_TEST_UPSTREAM:-false}" != true ] || ! printf '%s' "$MULENET_BACKEND_ORIGIN" | grep -Eq '^http://host\.testcontainers\.internal:[0-9]{1,5}$'; then
        echo 'Invalid backend origin; only the internal service or explicit local test upstream is permitted' >&2
        exit 1
    fi
fi
envsubst '${MULENET_OIDC_BROWSER_ORIGIN} ${MULENET_BACKEND_ORIGIN}' < /etc/nginx/site.template > /tmp/mulenet-site.conf
exec nginx -g 'daemon off;'
