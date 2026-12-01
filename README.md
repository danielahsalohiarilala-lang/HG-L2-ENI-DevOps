# Tantara SaaS

Plateforme SaaS d'archivage culturel : collecte, structuration, validation et préservation du patrimoine oral
malgache (tantara, hira gasy), avec un module d'enrichissement par intelligence artificielle.

> Projet de fin d'études : « Conception et développement d'une plateforme SaaS d'archivage culturel ».

## État d'avancement

| Phase | Contenu | Statut |
|---|---|---|
| 0 | Cadrage, arborescence | Terminée |
| 1 | Schéma MySQL, modèles SQLAlchemy, scrapers web et YouTube | Terminée |
| 2 | Nettoyage, détection de langue, dédoublonnage, score de qualité | Terminée |
| **3** | **API FastAPI : connexion JWT, droits par rôle, isolation par organisation, relecture, corpus** | **Terminée (ce dépôt)** |
| 4 | Interface Next.js | À faire |
| 5 | Dataset, fine-tuning LoRA, évaluation, génération | À faire |
| 6 | Docker de production, CI/CD | À faire |

## Démarrage rapide

Voir **[GUIDE_DEMARRAGE.md](GUIDE_DEMARRAGE.md)** pour le pas à pas détaillé. En résumé :

```bash
cp .env.example .env            # puis changer les mots de passe
docker compose up -d --build    # démarre MySQL, l'API et Adminer
docker compose exec api python -m scripts.seed
```

| Service | Adresse |
|---|---|
| API (Swagger) | http://localhost:8000/docs |
| Santé | http://localhost:8000/api/v1/health |
| Adminer (base de données) | http://localhost:8080 |
| MySQL depuis votre PC | `localhost:3307` |

## Structure

```
tantara-saas/
├── apps/
│   ├── api/            Backend FastAPI (modèles SQLAlchemy 2.0, configuration, seed, tests)
│   ├── ai/             Collecte (scrapers) et, plus tard, pipelines IA
│   └── web/            Frontend Next.js (phase 4)
├── infra/
│   ├── mysql/init/     01_schema.sql : schéma MPD + rôles
│   ├── nginx/          (phase 6)
│   └── monitoring/     (optionnel)
├── .github/workflows/  Intégration continue
├── docker-compose.yml
└── .env.example
```

## Commandes utiles

| Action | Commande |
|---|---|
| Collecter depuis Wikipédia | `docker compose run --rm ai python -m data.scrape_web --source-id 1 --wiki-search "tantara" --limit 5` |
| Collecter une page web | `docker compose run --rm ai python -m data.scrape_web --source-id 1 --url https://...` |
| Collecter une vidéo YouTube | `docker compose run --rm ai python -m data.scrape_youtube --source-id 2 --url "https://www.youtube.com/watch?v=..."` |
| Exécuter les collectes demandées via l'API | `docker compose run --rm ai python -m data.run_jobs` |
| Nettoyer les textes collectés | `docker compose run --rm ai python -m preprocessing.process` |
| Statistiques du corpus | `docker compose run --rm ai python -m preprocessing.stats` |
| Tests API | `docker compose run --rm api sh -c "pip install -q -r requirements-dev.txt && python -m pytest -q"` |
| Tests collecte | `docker compose run --rm ai sh -c "pip install -q pytest && python -m pytest -q"` |
| Repartir de zéro | `docker compose down -v && docker compose up -d --build` |

## API (phase 3)

Documentation interactive : http://localhost:8000/docs (bouton **Authorize** pour se connecter).

| Domaine | Routes | Rôle minimal |
|---|---|---|
| Connexion | `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me` | public / lecteur |
| Utilisateurs | `GET, POST /users`, `PATCH /users/{id}` | administrateur |
| Sources | `GET /sources` (relecteur), `POST, PATCH /sources` (administrateur) | relecteur / administrateur |
| Collecte | `POST, GET /scraping/jobs`, `GET /scraping/jobs/{id}` | administrateur |
| Dépôt | `POST /archives` | relecteur |
| Relecture | `GET /review/queue`, `GET /review/{id}`, `PATCH /review/{id}/content`, `POST /review/{id}/decision` | relecteur |
| Corpus | `GET /corpus`, `GET /corpus/{id}` (lecteur), `PATCH /corpus/{id}`, `GET /corpus/{id}/revisions` (relecteur) | lecteur / relecteur |
| Administration | `GET /admin/stats`, `GET /admin/audit` | administrateur |

Sécurité : mots de passe bcrypt, jetons JWT (accès 15 min, rafraîchissement 7 jours), droits hiérarchiques
(lecteur < relecteur < administrateur), isolation stricte entre organisations, limitation des tentatives de
connexion, journal d'audit. Les collectes demandées via l'API sont exécutées par `data.run_jobs`.

## Pipeline de prétraitement (phase 2)

`apps/ai/preprocessing/` : `clean.py` (nettoyage), `tokenize_mg.py` (mots et phrases), `language.py` (détection
mg/fr/en), `dedupe.py` (doublons exacts et quasi-doublons), `quality.py` (score de qualité), `process.py`
(orchestration), `stats.py` (statistiques), `demo_seed.py` (jeu de démonstration). Un texte `pending` devient
`ready_for_review` ou est rejeté avec un motif (`reject_reason`). Un texte de faible qualité n'est pas rejeté :
il garde son score pour guider le relecteur. Chaque décision est tracée dans `audit_log`.

## Principes de la collecte

- Identification du robot (`SCRAPER_USER_AGENT`), respect de `robots.txt`, délai entre requêtes.
- Une source sans licence est refusée (règle RG14). Chaque texte garde son URL d'origine (`origin_url`)
  et son auteur ou ses contributeurs, pour l'attribution.
- YouTube : seules les métadonnées et les sous-titres sont conservés, jamais la vidéo.
- Une collecte est idempotente : relancée, elle ne crée pas de doublons (unicité source + URL).

## Modèle de données

17 tables, décrites au chapitre 4 du rapport (MCD, MLD, dictionnaire). Le fichier
`infra/mysql/init/01_schema.sql` est la référence ; les modèles `apps/api/app/models` doivent rester identiques
(un test vérifie la liste des tables). Une vue `v_corpus_courant` donne le contenu courant des archives.


## 🚀 Pipeline CI/CD

Dépôt public : https://github.com/danielahsalohiarilala-lang/HG-L2-ENI-DevOps

Fonctionnement automatique à chaque `push` sur `main` :

1.  **Test** (`.github/workflows/test.yml`) : Linting + tests automatiques
2.  **Build** (`.github/workflows/build.yml`) : Build de l'image Docker
3.  **Deploy** (`.github/workflows/deploy.yml`) : Déploiement automatique sur Render via Deploy Hook

Preuve de fonctionnement :
- Pipeline GitHub Actions : ✅ Tout vert
- Site en production : https://hg-l2-eni-devops.onrender.com/dashboard
- Statut : Connecté à la BDD - Source : Base de données (API)


## 🚀 Lancer en local avec Docker

```bash
# 1. Copier les variables d'environnement
cp .env.example .env

# 2. Lancer tout (API + MySQL + Adminer)
docker compose up --build

# 3. Vérifier
# API : http://localhost:8000/docs
# BDD : http://localhost:8080 (Adminer)
# MySQL : localhost:3307
