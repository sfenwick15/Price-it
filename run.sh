#!/bin/sh
# Price It — run locally. No dependencies to install (Python stdlib only).
set -e
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example — edit it before taking real payments."
fi
python3 seed_demo.py
exec python3 app.py
