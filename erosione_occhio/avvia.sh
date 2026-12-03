#!/bin/bash
cd "$(dirname "$0")" || exit 1
echo "Avvio installazione EROSIONE // OCCHIO su http://localhost:${PORT:-8005}"
exec python3 server.py
