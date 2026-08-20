# Qwen3.8-27B RunPod Intelligent Installer

**Nom conceptuel : Deployment Intelligence Engine**

> ⚠️ **Projet en développement.** Aucune fonctionnalité métier n'est encore implémentée.
> Le repository en est à l'**ÉTAPE 5.0 — Initialisation du repository**. Voir
> [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) pour l'état d'avancement exact.

## Objectif

Installer et déployer intelligemment Qwen3.8-27B sur un pod RunPod : détection du
matériel disponible, sélection automatique d'un couple (quantization, runtime,
paramètres) compatible et sûr, téléchargement, configuration et validation du
déploiement — avec repli automatique (fallback) en cas d'échec.

Le projet est conçu pour supporter plusieurs backends d'inférence (llama.cpp, vLLM,
SGLang) et pour rester utilisable dans un contexte où le matériel réel n'est pas
connu à l'avance.

## État du projet

- Spécification, validation technique, architecture et conception technique
  (ÉTAPES 1 à 4.3) sont **validées** — voir les documents de référence du projet.
- L'implémentation réelle (ÉTAPE 5) démarre par ce socle de repository.
- **Aucun** composant métier (détection matériel, moteur de décision, moteur mémoire,
  téléchargement, etc.) n'est encore implémenté.

## Structure du repository

```
qwen38-runpod-installer/
├── install.sh                  # placeholder — contrat complet en ÉTAPE 5.13
├── pyproject.toml
├── qwen38_installer/            # package Python racine
│   ├── core/                    # types partagés, erreurs, state machine, DeploymentPlan
│   ├── hardware/                # détection matériel
│   ├── registry/                # registries versionnés (models, runtimes, quantizations)
│   │   └── hardware_defaults.yaml
│   ├── compatibility/           # Compatibility Engine
│   ├── memory/                  # Memory Engine
│   ├── decision/                # Decision Engine
│   ├── fallback/                # Fallback Engine
│   ├── download/                # Download Manager
│   ├── storage/                 # gestion de l'espace de travail /workspace
│   ├── runtime_manager/         # gestion des runtimes d'inférence + adapters
│   ├── configuration/           # Configuration Manager
│   ├── validation/               # Validation Engine
│   ├── benchmark/                # Benchmark Manager
│   ├── diagnostics/              # Diagnostics
│   ├── profiles/                 # profils utilisateur
│   ├── logging/                  # logging structuré
│   ├── security/                 # masquage de secrets, intégrité
│   └── cli/                      # point d'entrée CLI
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── golden/
│   └── simulation/
├── docs/
│   ├── adr/                      # Architecture Decision Records (repris de l'ÉTAPE 3)
│   ├── handoffs/                 # passation entre sessions Claude
│   ├── development.md
│   └── PROJECT_STATE.md
└── scripts/
```

Cette structure reprend telle quelle l'arborescence validée par l'ÉTAPE 4.2 §2
(confirmée sans modification par l'ÉTAPE 4.3).

## Préparer l'environnement de développement

Prérequis : Python **3.11+** (choix provisoire — aucune version plancher n'est
explicitement fixée par les documents de référence à ce jour, voir
`docs/PROJECT_STATE.md` § Décisions).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Ceci installe uniquement les dépendances du socle (`pydantic`) et les outils de
développement (`pytest`, `pytest-mock`, `ruff`, `mypy`). Aucune dépendance GPU/ML
lourde (torch, vLLM, SGLang, llama.cpp, transformers) n'est installée à ce stade —
elle ne le sera que dans les étapes d'implémentation correspondantes.

## Lancer les tests

```bash
pytest
```

À ce stade, seuls des tests de sanité existent (`tests/unit/test_sanity_*.py`) :
ils vérifient que le repository est correctement câblé (package importable,
structure de dossiers correcte), pas de composant métier.

## Lint et typage

```bash
ruff check .
ruff format --check .
mypy
```

## Documentation

- [`docs/development.md`](docs/development.md) — conventions de développement.
- [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) — état persistant du projet.
- [`docs/handoffs/`](docs/handoffs/) — documents de passation entre sessions.
