#!/usr/bin/env bash
# Assemble the static site: the web/ app plus the shared factor file.
# All paths in web/ are relative, so the site works under /<repo>/ on GitHub Pages.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf _site
mkdir -p _site/data
cp web/* _site/
cp data/emission_factors.json _site/data/
touch _site/.nojekyll
test -f _site/index.html && test -f _site/calculator.js && test -f _site/data/emission_factors.json
echo "Built _site/ ($(ls _site | wc -l | tr -d ' ') entries)"
