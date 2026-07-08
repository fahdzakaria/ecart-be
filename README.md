# ÉcartBE — Comparateur de fichiers Excel assisté par IA

Outil pour bureaux d'études : comparez deux versions d'un même classeur Excel
(ex. un métré à l'indice A puis B) et voyez exactement ce qui a changé —
postes ajoutés / supprimés / modifiés, deltas, anomalies, impact par lot —
avec une synthèse en français clair.

## Lancement (une commande)

```bash
docker compose up
```

- Front : http://localhost:3020
- API : http://localhost:8020/api/health (doc interactive : http://localhost:8020/docs)

Clés IA optionnelles : `cp .env.example .env` puis renseigner
`ANTHROPIC_API_KEY` ou `OPENAI_API_KEY`. Sans clé, la synthèse par règles
(déterministe) est utilisée.

## Tests

```bash
docker compose run --rm backend pytest
```

## Architecture

```
ecart-be/
├── docker-compose.yml     # une commande, deux services
├── backend/               # Python 3.11 · FastAPI · pandas · openpyxl · rapidfuzz
│   ├── app/               # API HTTP (upload, mapping, comparaison, export)
│   ├── ecartbe/           # moteur de comparaison — lib pure, testée hors-ligne
│   └── tests/             # pytest, fixtures synthétiques
└── frontend/              # Next.js 15 · TypeScript · Tailwind 4 (port 3020)
```

Le moteur de comparaison est une bibliothèque Python pure, indépendante de
l'API : testable hors-ligne, réutilisable en CLI. Les fichiers sont traités
en mémoire puis purgés — aucune base de données, aucune évaluation de formule.

## Avancement

- [x] **Phase 0** — Setup : arborescence, git, docker-compose, squelettes
- [ ] **Phase 1** — Moteur de comparaison + fichiers de démo réalistes
- [ ] **Phase 2** — API FastAPI (upload, mapping, comparaison, anomalies, export)
- [ ] **Phase 3** — Frontend (upload → mapping → écarts → anomalies → exports)
- [ ] **Phase 4** — Synthèse IA (provider abstrait, mode sans clé)
- [ ] **Phase 5** — Finition : captures, scénario de démo, déploiement optionnel
