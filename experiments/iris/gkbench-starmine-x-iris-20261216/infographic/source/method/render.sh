#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
: "${PRINT_CHROME:?Set PRINT_CHROME to the Chromium executable}"
export PW_PACKAGE="${PW_PACKAGE:-playwright}"
node method/method.cjs
