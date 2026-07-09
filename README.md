# ÉcartBE — Comparateur de fichiers Excel assisté par IA

Outil pour bureaux d'études : comparez deux versions d'un même classeur
Excel (ex. un métré à l'indice A puis B) et voyez **exactement** ce qui a
changé — postes ajoutés / supprimés / modifiés, deltas en € et en %,
anomalies, impact par lot — avec une synthèse en français clair. Conçu
pour le BTP, il fonctionne sur n'importe quels fichiers tabulaires
(exports comptables, listes de stock…).

![Vue des écarts](docs/captures/03-ecarts.png)

## Lancement (une commande)

```bash
docker compose up
```

- Front : http://localhost:3020 — cliquer « **Charger l'exemple — métré R+4** »
- API : http://localhost:8020/docs (documentation interactive)

![Accueil](docs/captures/01-accueil.png)

## Ce que fait l'outil

![Mapping des colonnes](docs/captures/02-mapping.png)

1. **Import** — glisser-déposer de 2 fichiers `.xlsx` / `.xls` / `.csv`.
   Multi-feuilles (choix de la feuille de chaque côté), détection
   automatique de la ligne d'en-têtes même sous un cartouche, cellules
   fusionnées propagées, nombres français (« 1 234,56 € ») compris.
2. **Mapping des colonnes** — appariement automatique même si les
   intitulés diffèrent (« Qté » ↔ « Quantité », « PU » ↔ « P.U. (€) ») :
   synonymes métier puis rapprochement flou, corrigeable dans l'UI.
   Choix des colonnes-clés d'identification des lignes.
3. **Comparaison** — lignes ajoutées / supprimées / modifiées /
   inchangées, ordre des lignes ignoré. Les postes renumérotés sont
   retrouvés par similarité de libellé (seuil réglable). Chaque
   modification : avant → après + delta absolu et %. Agrégats : impact
   total, par lot, % de lignes touchées. 100 000 lignes en ~6 s.
4. **Anomalies** (règles, pas d'IA) — doublons de clé, cellules vides
   critiques, valeurs négatives ou aberrantes (3σ), incohérences
   Quantité × PU ≠ Total.
5. **Synthèse IA** — résumé en français des évolutions. Trois modes,
   du plus prioritaire au repli :

   | Mode | Coût | Activation |
   |---|---|---|
   | Anthropic / OpenAI | ~0,01 $ / analyse | clé API dans `.env` |
   | **Ollama local** | **gratuit, illimité** | `brew install ollama && ollama pull mistral:7b` |
   | Synthèse par règles | gratuit, déterministe | aucun — repli automatique |

   L'IA ne reçoit que des **agrégats** (< 6 Ko), jamais les fichiers —
   confidentialité des chiffrages et maîtrise du coût. L'UI affiche en
   permanence le mode actif ; en cas d'échec IA, repli sur les règles
   avec la raison affichée.
6. **Exports** — rapport Excel 3 onglets (synthèse, écarts colorés
   avant → après, anomalies) + CSV brut des écarts (`;` et BOM, s'ouvre
   directement dans Excel FR).

![Synthèse IA locale](docs/captures/04-synthese-ia.png)

## Architecture

```
ecart-be/
├── docker-compose.yml     # une commande, deux services, hot reload
├── backend/               # Python 3.11 · FastAPI · pandas · openpyxl · rapidfuzz
│   ├── ecartbe/           # MOTEUR : lib pure, testable hors-ligne, zéro dépendance web
│   │   ├── reader.py      #   lecture xlsx/xls/csv, détection d'en-têtes
│   │   ├── mapping.py     #   appariement de colonnes (exact / synonymes / flou)
│   │   ├── compare.py     #   rapprochement des lignes, deltas, agrégats
│   │   ├── anomalies.py   #   règles métier
│   │   ├── summary.py     #   synthèse par règles + payload agrégé pour l'IA
│   │   ├── report.py      #   rapport Excel et CSV
│   │   └── demo.py        #   génération des métrés de démonstration
│   ├── app/               # API HTTP : sessions, comparaison, exports, IA
│   └── tests/             # 70 tests pytest, hors-ligne, fixtures synthétiques
└── frontend/              # Next.js 15 · TypeScript · Tailwind 4 (port 3020)
```

**Choix structurant** : le moteur de comparaison est une bibliothèque
Python pure, indépendante de l'API — chaque étage est testable isolément
et le moteur est réutilisable (CLI, batch…). L'IA n'intervient **jamais**
dans la comparaison : les chiffres viennent du moteur, exacts et
reproductibles ; l'IA ne fait que rédiger.

## Tests

```bash
docker compose run --rm backend pytest -v    # 70 passed
```

Cas couverts : colonnes renommées, lignes réordonnées, types mixtes,
cellules fusionnées, accents, formats de nombres FR/EN, doublons de clé,
seuil de flou, exports, providers IA (mockés, tout est hors-ligne). Le
test d'intégration vérifie que le moteur retrouve **exactement** les
15 écarts injectés dans les fichiers de démo.

## Sécurité et robustesse

- Traitement **en mémoire**, aucune base de données ; sessions purgées
  après 30 min d'inactivité ou sur demande.
- Les formules Excel ne sont **jamais évaluées** (valeurs en cache
  uniquement), aucun contenu de fichier n'est exécuté.
- Taille maximale d'upload configurable (`MAX_UPLOAD_MB`, 50 Mo par
  défaut), messages d'erreur clairs en français pour tout fichier
  illisible.
- Clés API uniquement via `.env` (jamais commitées) ; mode IA locale
  sans aucune donnée sortante.

## Configuration (optionnelle)

```bash
cp .env.example .env    # tout fonctionne sans ce fichier
```

Voir [.env.example](.env.example) : IA locale (Ollama), clés cloud,
choix du modèle, taille max d'upload.

---

Projet réalisé par **Fahd Zakaria** (Epitech). Stack : Python 3.11,
FastAPI, pandas, openpyxl, rapidfuzz, Next.js 15, TypeScript,
Tailwind 4, Docker.
