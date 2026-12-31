#!/bin/sh
# Validates the HTML of every page of the site with html-validate (the rules of
# the HTML standard, see scripts/htmlvalidate.json). The workflow publish.yml
# runs this script. On your own computer it needs Node.js:
#
#   sh scripts/validate_html.sh           the pages of the repository
#   sh scripts/validate_html.sh _site     the pages of a folder that scripts/build.py wrote
#
# The old demo under repository/demo/ is left out: it is kept as it was written.
set -eu
here="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$#" -gt 0 ]; then
	cd "$1"
	find . -type f \( -name '*.htm' -o -name '*.html' \) ! -path './repository/demo/*' -print0 |
		xargs -0 npx --yes html-validate@11.30.0 --config "$here/scripts/htmlvalidate.json"
else
	cd "$here"
	git ls-files -z '*.htm' '*.html' ':!repository/demo/' |
		xargs -0 npx --yes html-validate@11.30.0 --config scripts/htmlvalidate.json
fi
echo "HTML validation: pass"
