#!/bin/sh
# Every test that needs no keyboard.
set -eu
cd "$(dirname "$0")/.."
kb=firmware/keyboards/rk/r75pro_iso
mkdir -p build/tests
for test in tests/host/test_*.c; do
    name=$(basename "$test" .c)
    name=${name#test_}
    gcc -std=c11 -Wall -Wextra -Werror -I "$kb" "$test" "$kb/$name.c" -o "build/tests/$name"
    "build/tests/$name"
done
python3 -m unittest discover -s tests/py
if [ -d tests/js ]; then node --test tests/js/*.test.js; fi
