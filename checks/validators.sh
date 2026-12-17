#!/usr/bin/env bash
# Pin two public upstream fixtures. Keep them out of the application image.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
base="https://raw.githubusercontent.com/ZUGFeRD/mustangproject/core-2.27.0/library/src/test/resources"
curl -fsSL --retry 2 "$base/EN16931_Einfach.pdf" -o "$work/accepted.pdf"
curl -fsSL --retry 2 "$base/ZF252_Beispiele/3.%20EN16931/E06_Einfach_DueDate/E06_01_Einfach_DueDate_fx.pdf" -o "$work/rejected.pdf"
(
  cd "$work"
  shasum -a 256 -c <<'HASH'
05b5a382db8fdc60d1e9ec31fef7fb09c91d68413b9187f7ca116aed116ed1d0  accepted.pdf
754536f02ab8a2bf41a18a95d68f7d2f8b9c5635dc14f88e4ee04126d82ae0f8  rejected.pdf
HASH
)
parser() {
  docker run --rm --network none --read-only --tmpfs /tmp:size=64m --pids-limit 24 --cpus=1 --memory=640m -i oic-parser:dev "$@"
}
for verdict in accepted rejected; do
  parser python -c "import sys; from oic.parser import hybrid_check; result=hybrid_check(sys.stdin.buffer.read()); print('Mustang',result); assert result=='$verdict'" < "$work/$verdict.pdf"
done
for file in xrechnung rechnung; do
  expected=accepted
  if [ "$file" = rechnung ]; then expected=rejected; fi
  parser python -I oic/parser.py .xml < "examples/$file.xml" | python3 -c "import json,sys; result=json.load(sys.stdin)['formal']; print('KoSIT',result); assert result=='$expected'"
done
