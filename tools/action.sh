#!/usr/bin/env bash
# All author-supplied values arrive as environment variables, never shell code.
set -euo pipefail

args=("$GAZETTE_MODE")
if [[ -n "$GAZETTE_TOC" ]]; then args+=("--toc=$GAZETTE_TOC"); fi
if [[ -n "$GAZETTE_NAME" ]]; then args+=("--name=$GAZETTE_NAME"); fi
if [[ -n "$GAZETTE_PREVIOUS" ]]; then args+=("--previous=$GAZETTE_PREVIOUS"); fi
case "$GAZETTE_MODE" in
  validate)
    args+=("--locale=$GAZETTE_LOCALE" -- "${GAZETTE_PROVIDER:-GazetteProvider.lua}")
    ;;
  generate|preview)
    if [[ -z "$GAZETTE_TAG" && "${GITHUB_REF_TYPE:-}" == tag ]]; then GAZETTE_TAG="$GITHUB_REF_NAME"; fi
    if [[ -n "$GAZETTE_TAG" ]]; then args+=("--tag=$GAZETTE_TAG"); fi
    if [[ -n "$GAZETTE_PROVIDER" ]]; then args+=("--output=$GAZETTE_PROVIDER"); fi
    args+=("--changelog=$GAZETTE_CHANGELOG" "--content-locale=$GAZETTE_CONTENT_LOCALE"
           "--id-strategy=$GAZETTE_ID_STRATEGY" "--github-output=$GITHUB_OUTPUT")
    ;;
  verify-zip)
    if [[ -n "$GAZETTE_PROVIDER" ]]; then args+=("--provider=$GAZETTE_PROVIDER"); fi
    python3 "$GITHUB_ACTION_PATH/tools/gazette" "${args[@]}" -- "$GAZETTE_ARCHIVE"
    exit
    ;;
  *) echo "Unsupported Gazette mode" >&2; exit 2 ;;
esac
venv="$(mktemp -d "$RUNNER_TEMP/gazette.XXXXXXXX")"
python3 -m venv "$venv"
"$venv/bin/python" -m pip install --only-binary=:all: --disable-pip-version-check -r "$GITHUB_ACTION_PATH/tests/requirements.txt"
"$venv/bin/python" "$GITHUB_ACTION_PATH/tools/gazette" "${args[@]}"
