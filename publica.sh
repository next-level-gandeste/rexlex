#!/usr/bin/env bash
# RexLex: actualizează conținutul și publică aplicația pe GitHub Pages.
#
#   ./publica.sh             descarcă formele noi ale actelor, regenerează și publică
#   ./publica.sh --offline   regenerează din copiile locale (de ex. după o modificare în acte.json)
set -euo pipefail
cd "$(dirname "$0")"

python3 unelte/actualizeaza.py "$@"

if git diff --quiet && git diff --cached --quiet && [ -z "$(git ls-files --others --exclude-standard)" ]; then
  echo "Nicio modificare de publicat."
  exit 0
fi

git add -A
git commit -q -m "Actualizare conținut RexLex, $(date +%d.%m.%Y)"
git push -q
echo
echo "Publicat. În 1-2 minute versiunea nouă e pe https://next-level-gandeste.github.io/rexlex/"
echo "Telefoanele o preiau la următoarea deschidere a aplicației cu internet."
