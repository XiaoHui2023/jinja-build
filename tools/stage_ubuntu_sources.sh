#!/usr/bin/env bash
set -euo pipefail

dest="$1"
for deb in libc6 musl zlib1g; do
  source_spec="$(dpkg-query -W -f '${source:Package}=${source:Version}' "$deb")"
  source_name="${source_spec%%=*}"
  source_version="${source_spec#*=}"
  [[ -n "$source_name" && -n "$source_version" && "$source_spec" == *=* ]]
  component="$dest/ubuntu-$deb"
  mkdir -p "$component"
  cp "/usr/share/doc/$deb/copyright" "$component/COPYRIGHT"
  (
    cd "$component"
    printf '%s\n' "$source_spec" > SOURCE
    apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=30 \
      source --download-only --only-source "$source_spec"
    compgen -G '*.dsc' >/dev/null
    compgen -G '*.tar.*' >/dev/null
  )
done
