#!/usr/bin/env bash
set -euo pipefail
jobs=$1
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || exit 1
mkdir -p build
work=$(mktemp -d build/season.XXXXXX)
echo "Results in $work"
batch() {
    seq 0 $((jobs-1)) | xargs -P "$jobs" -n 1 sh -c \
        'node scripts/extension_study.cjs "$1" "$2" "$5" "$3" "$4" season' \
        worker "$work/$1" "$1" "$jobs" "$2"
}
batch transport all
angles=$(node scripts/season_report.cjs "$work" select)
echo "Screening loads at $angles"
batch loads "$angles"
node scripts/season_report.cjs "$work" publish
