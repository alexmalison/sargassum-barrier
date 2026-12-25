#!/usr/bin/env bash
set -euo pipefail
jobs=$1
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo 'Expected a positive worker count' >&2; exit 1; }
mkdir -p build
work=$(mktemp -d build/angle-study.XXXXXX)
echo "Saving raw results to $work"
batch() {
    seq 0 $((jobs-1)) | xargs -P "$jobs" -n 1 sh -c \
        'node scripts/extension_study.cjs "$1" "$2" "$6" "$3" "$4" "$5"' \
        worker "$work/$1" "$2" "$jobs" "$3" "$4"
}
batch full transport all all
batch loads loads -59,-50,-40,-35,-30,-28,-27,-26,-25,-24,-23,-22,-21,-20,-19,-18,-17,-16,-15,-10,0,20 core
node scripts/angle_report.cjs "$work" reports/angle-study
