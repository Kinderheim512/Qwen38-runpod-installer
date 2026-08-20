#!/usr/bin/env bash
# install.sh — PLACEHOLDER (ÉTAPE 5.0)
#
# Le contrat complet de ce script est défini en ÉTAPE 4.2 §1 / §26 et sera implémenté
# en ÉTAPE 5.13 — CLI + install.sh. Il ne doit alors faire QUE :
#   1. vérifier l'environnement Linux (seule cible supportée) ;
#   2. vérifier python3 disponible et sa version plancher [TBD] ;
#   3. créer/activer un venv si besoin ;
#   4. installer les dépendances bootstrap (cli/core uniquement, jamais torch/vllm),
#      avec un marqueur .bootstrap-installed pour rester idempotent ;
#   5. exec python3 -m qwen38_installer.cli.main "$@".
#
# install.sh ne doit JAMAIS : détecter le GPU, choisir la quantization/backend/contexte,
# télécharger le modèle, compiler llama.cpp, calculer la VRAM, scorer des candidats, ou
# gérer un fallback — toute cette logique appartient exclusivement aux modules Python.
#
# Ce placeholder existe uniquement pour préparer le futur point d'entrée. Il n'implémente
# AUCUNE des étapes ci-dessus (interdiction explicite ÉTAPE 5.0 §14).

set -euo pipefail

echo "install.sh n'est pas encore implémenté (contrat complet prévu en ÉTAPE 5.13)." >&2
echo "Voir docs/PROJECT_STATE.md pour l'état d'avancement du projet." >&2
exit 1
