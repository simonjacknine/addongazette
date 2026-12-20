#!/usr/bin/env bash
# All author-supplied values arrive as environment variables, never shell code.
set -euo pipefail

args=("$GAZETTE_MODE")
case "${GAZETTE_DEPENDENCY:-true}" in
  true|false) ;;
  *) echo "Use true or false for optional-dependency" >&2; exit 2 ;;
esac
if [[ -n "${GAZETTE_PACKAGER:-}" ]]; then
  case "$GAZETTE_MODE" in
    validate|preview|generate|verify-zip) ;;
    *) echo "Use packager with generate, validate, preview or verify-zip" >&2; exit 2 ;;
  esac
  [[ "$GAZETTE_PACKAGER" == bigwigs ]] || { echo "Unknown packager" >&2; exit 2; }
  if [[ -n "${GAZETTE_FOLDERS:-}" && "$GAZETTE_MODE" != verify-zip ]]; then
    echo "Use required-folders on the verify-zip step" >&2
    exit 2
  fi
  if [[ -n "${GAZETTE_SLUG:-}" && "$GAZETTE_SLUG" != addon-gazette ]]; then
    echo "BigWigs uses the addon-gazette slug" >&2
    exit 2
  fi
  args+=(--packager bigwigs)
  if [[ -n "${GAZETTE_PKGMETA:-}" ]]; then args+=("--pkgmeta=$GAZETTE_PKGMETA"); fi
  if [[ "${GAZETTE_DEPENDENCY:-true}" == false ]]; then args+=(--no-optional-dependency); fi
  if [[ "$GAZETTE_MODE" == validate || "$GAZETTE_MODE" == verify-zip ]]; then
    if [[ -z "$GAZETTE_TAG" && "${GITHUB_REF_TYPE:-}" == tag ]]; then GAZETTE_TAG="$GITHUB_REF_NAME"; fi
    if [[ -n "$GAZETTE_TAG" ]]; then args+=("--tag=$GAZETTE_TAG"); fi
  fi
elif [[ -n "${GAZETTE_PKGMETA:-}" || -n "${GAZETTE_FOLDERS:-}" ]]; then
  echo "pkgmeta and required-folders require packager bigwigs" >&2
  exit 2
fi
if [[ "$GAZETTE_MODE" != release-notes && "$GAZETTE_MODE" != lint ]]; then
  if [[ -n "$GAZETTE_TOC" ]]; then args+=("--toc=$GAZETTE_TOC"); fi
  if [[ -n "$GAZETTE_NAME" ]]; then args+=("--name=$GAZETTE_NAME"); fi
  if [[ -n "$GAZETTE_PREVIOUS" ]]; then args+=("--previous=$GAZETTE_PREVIOUS"); fi
fi
if [[ "$GAZETTE_MODE" == generate || "$GAZETTE_MODE" == preview || "$GAZETTE_MODE" == migrate ]]; then
  while IFS= read -r entry; do
    if [[ -n "$entry" ]]; then args+=("--locale-alias=$entry"); fi
  done <<< "${GAZETTE_ALIASES:-}"
  args+=("--content-locale=$GAZETTE_CONTENT_LOCALE" "--github-output=$GITHUB_OUTPUT")
fi
case "$GAZETTE_MODE" in
  migrate)
    if [[ "$GAZETTE_CONFIRM_MIGRATION" == true ]]; then args+=(--confirm-migration); fi
    if [[ -n "$GAZETTE_PROVIDER" ]]; then args+=("--provider=$GAZETTE_PROVIDER"); fi
    args+=("--migration-dir=$GAZETTE_MIGRATION_DIR")
    while IFS= read -r entry; do
      if [[ -n "$entry" ]]; then args+=("--migration-locale=$entry"); fi
    done <<< "$GAZETTE_MIGRATION_LOCALES"
    ;;
  validate)
    if [[ "$GAZETTE_ALLOW_TRIM" == true ]]; then args+=(--allow-trim); fi
    args+=("--locale=$GAZETTE_LOCALE")
    if [[ -n "$GAZETTE_PROVIDER" || -z "${GAZETTE_PACKAGER:-}" ]]; then
      args+=(-- "${GAZETTE_PROVIDER:-GazetteProvider.lua}")
    fi
    ;;
  release-notes)
    if [[ -z "$GAZETTE_TAG" && "${GITHUB_REF_TYPE:-}" == tag ]]; then GAZETTE_TAG="$GITHUB_REF_NAME"; fi
    if [[ -z "$GAZETTE_TAG" ]]; then echo "Supply a tag for release-notes" >&2; exit 2; fi
    if [[ -n "${GAZETTE_TAG_SUFFIX:-}" ]]; then args+=("--tag-suffix=$GAZETTE_TAG_SUFFIX"); fi
    notes="$(mktemp -d "$RUNNER_TEMP/gazette-notes.XXXXXXXX")/release-notes.md"
    python3 "$GITHUB_ACTION_PATH/tools/gazette" "${args[@]}" \
      "--tag=$GAZETTE_TAG" "--changelog=$GAZETTE_CHANGELOG" "--output=$notes"
    printf 'release-notes-path=%s\n' "$notes" >> "$GITHUB_OUTPUT"
    exit
    ;;
  lint)
    args+=("--changelog=$GAZETTE_CHANGELOG" "--id-strategy=$GAZETTE_ID_STRATEGY")
    if [[ -n "${GAZETTE_TAG_SUFFIX:-}" ]]; then args+=("--tag-suffix=$GAZETTE_TAG_SUFFIX"); fi
    case "${GAZETTE_FORMAT_CHECK:-off}" in
      strict) args+=(--strict) ;;
      off|warn) ;;
      *) echo "Use off, warn or strict for format-check" >&2; exit 2 ;;
    esac
    python3 "$GITHUB_ACTION_PATH/tools/gazette" "${args[@]}"
    exit
    ;;
  generate|preview)
    args+=("--format-check=${GAZETTE_FORMAT_CHECK:-off}")
    args+=("--source=$GAZETTE_SOURCE")
    if [[ "${GAZETTE_ALLOW_DRAFTS:-false}" == true ]]; then args+=(--allow-drafts); fi
    if [[ -n "${GAZETTE_TAG_SUFFIX:-}" ]]; then args+=("--tag-suffix=$GAZETTE_TAG_SUFFIX"); fi
    if [[ -n "$GAZETTE_RELEASE" ]]; then args+=("--release-file=$GAZETTE_RELEASE"); fi
    if [[ -n "$GAZETTE_REPO" ]]; then args+=("--repository=$GAZETTE_REPO"); fi
    if [[ -n "$GAZETTE_FROM" ]]; then args+=("--from-tag=$GAZETTE_FROM"); fi
    if [[ -z "$GAZETTE_TAG" && "${GITHUB_REF_TYPE:-}" == tag ]]; then GAZETTE_TAG="$GITHUB_REF_NAME"; fi
    if [[ -n "$GAZETTE_TAG" ]]; then args+=("--tag=$GAZETTE_TAG"); fi
    if [[ -n "$GAZETTE_PROVIDER" ]]; then args+=("--output=$GAZETTE_PROVIDER"); fi
    if [[ -n "$GAZETTE_STATE" ]]; then args+=("--state=$GAZETTE_STATE"); fi
    if [[ -n "$GAZETTE_STATE_BRANCH" ]]; then args+=("--state-branch=$GAZETTE_STATE_BRANCH"); fi
    if [[ "$GAZETTE_INIT" == true ]]; then args+=(--init-state); fi
    while IFS= read -r entry; do
      if [[ -n "$entry" ]]; then args+=("--translation=$entry"); fi
    done <<< "$GAZETTE_TRANSLATIONS"
    args+=("--history-limit=$GAZETTE_HISTORY_LIMIT")
    args+=("--changelog=$GAZETTE_CHANGELOG" "--id-strategy=$GAZETTE_ID_STRATEGY")
    ;;
  verify-zip)
    if [[ -n "$GAZETTE_PROVIDER" ]]; then args+=("--provider=$GAZETTE_PROVIDER"); fi
    if [[ "${GAZETTE_PACKAGER:-}" == bigwigs ]]; then
      while IFS= read -r entry; do
        if [[ -n "$entry" ]]; then args+=("--require-folder=$entry"); fi
      done <<< "${GAZETTE_FOLDERS:-}"
      args+=("--locale=$GAZETTE_LOCALE" "--github-output=$GITHUB_OUTPUT" -- "${GAZETTE_ARCHIVE:-.release/*.zip}")
    else
      python3 "$GITHUB_ACTION_PATH/tools/gazette" "${args[@]}" -- "$GAZETTE_ARCHIVE"
      exit
    fi
    ;;
  *) echo "Unsupported Gazette mode" >&2; exit 2 ;;
esac
venv="$(mktemp -d "$RUNNER_TEMP/gazette.XXXXXXXX")"
python3 -m venv "$venv"
"$venv/bin/python" -m pip install --only-binary=:all: --disable-pip-version-check -r "$GITHUB_ACTION_PATH/tests/requirements.txt"
"$venv/bin/python" "$GITHUB_ACTION_PATH/tools/gazette" "${args[@]}"
