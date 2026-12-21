#!/usr/bin/env sh

set -eu

port="${PORT:-8000}"
workers="${WEB_CONCURRENCY:-1}"
log_level="${UVICORN_LOG_LEVEL:-info}"
graceful_timeout="${UVICORN_GRACEFUL_TIMEOUT:-30}"
python_bin="${PYTHON_BIN:-python3}"

case "$port" in
    ''|*[!0-9]*)
        echo "PORT must be an integer between 1 and 65535." >&2
        exit 2
        ;;
esac
if [ "$port" -lt 1 ] || [ "$port" -gt 65535 ]; then
    echo "PORT must be an integer between 1 and 65535." >&2
    exit 2
fi

case "$workers" in
    ''|*[!0-9]*)
        echo "WEB_CONCURRENCY must be a positive integer." >&2
        exit 2
        ;;
esac
if [ "$workers" -lt 1 ]; then
    echo "WEB_CONCURRENCY must be a positive integer." >&2
    exit 2
fi

case "$graceful_timeout" in
    ''|*[!0-9]*)
        echo "UVICORN_GRACEFUL_TIMEOUT must be a non-negative integer." >&2
        exit 2
        ;;
esac

case "$log_level" in
    critical|error|warning|info|debug|trace) ;;
    *)
        echo "UVICORN_LOG_LEVEL must be critical, error, warning, info, debug or trace." >&2
        exit 2
        ;;
esac

# exec lets Uvicorn receive termination signals directly and preserves its exit code.
exec "$python_bin" -m uvicorn ematching.api.app:app \
    --host 0.0.0.0 \
    --port "$port" \
    --workers "$workers" \
    --log-level "$log_level" \
    --access-log \
    --no-use-colors \
    --timeout-graceful-shutdown "$graceful_timeout"
