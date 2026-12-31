#!/bin/sh
# Validates the HTML of every page of the site with html-validate (the rules of
# the HTML standard, see scripts/htmlvalidate.json). The workflow check.yml runs
# this script. On your own computer it needs Node.js:
#
#   sh scripts/validate_html.sh
#
# The old demo under repository/demo/ is left out: it is kept as it was written.
set -eu
cd "$(dirname "$0")/.."
git ls-files -z '*.htm' '*.html' ':!repository/demo/' |
	xargs -0 npx --yes html-validate@11.30.0 --config scripts/htmlvalidate.json
echo "HTML validation: pass"
