# Guide de démarrage pas à pas (débutant, Windows)

Ce guide vous mène de « je n'ai rien installé » à « mon projet tourne sur mon PC ».
Comptez 1 à 2 heures la première fois (surtout les téléchargements).

## Ce que vous allez faire, en une phrase

Vous allez installer **Docker**, qui sert à lancer des « boîtes » (conteneurs) contenant la base de données
MySQL, l'API et les outils de collecte, sans rien installer d'autre. Vous tapez quelques commandes, et tout démarre.

## 0. Avant de commencer

| Il vous faut | Détail |
|---|---|
| Windows 10 ou 11 (64 bits) | Pas Windows 7 ni 8 |
| 8 Go de RAM conseillés | 4 Go peuvent suffire mais ce sera lent |
| 15 Go d'espace disque libre | Docker et les images prennent de la place |
| Une connexion Internet | Pour télécharger les outils la première fois |
| La virtualisation activée | Souvent déjà le cas. Sinon, voir « Problèmes courants » |

## 1. Installer les 3 outils

1. **Docker Desktop** : https://www.docker.com/products/docker-desktop/ (bouton « Download for Windows »).
   Pendant l'installation, laissez cochée l'option **WSL 2**. Redémarrez le PC si on vous le demande.
   Ouvrez ensuite Docker Desktop et attendez que la baleine en bas à gauche devienne **verte** (« Engine running »).
2. **Git** : https://git-scm.com/download/win (acceptez toutes les options par défaut).
3. **Visual Studio Code** : https://code.visualstudio.com/ (éditeur de code, par défaut aussi).

## 2. Mettre le projet sur votre PC

1. Décompressez `tantara-saas.zip` dans un dossier simple, par exemple **`C:\Projets\tantara-saas`**.
   Évitez les dossiers avec des accents, des espaces, ou synchronisés avec OneDrive.
2. Ouvrez VS Code, puis **Fichier > Ouvrir le dossier** et choisissez `C:\Projets\tantara-saas`.
3. Ouvrez le terminal de VS Code : menu **Terminal > Nouveau terminal** (PowerShell).
   Toutes les commandes ci-dessous se tapent dans ce terminal, une par une, suivies de la touche Entrée.

## 3. Créer votre fichier de configuration

```powershell
copy .env.example .env
```

Ouvrez le fichier `.env` dans VS Code et **changez les mots de passe** (lignes `MYSQL_ROOT_PASSWORD`,
`MYSQL_PASSWORD`, `ADMIN_PASSWORD`). Évitez les caractères `$`, `"` et `'`. Enregistrez avec Ctrl+S.
Ce fichier ne doit **jamais** être envoyé sur GitHub (il est déjà exclu automatiquement).

## 4. Démarrer le projet

```powershell
docker compose up -d --build
```

La première fois, cela télécharge et construit tout : **5 à 15 minutes**. Ensuite, c'est instantané.
Vérifiez l'état :

```powershell
docker compose ps
```

Vous devez voir `tantara-mysql` avec l'état **healthy** (attendez 30 à 60 secondes si c'est « starting »),
et `tantara-api` et `tantara-adminer` avec l'état **running**.

## 5. Vérifier que tout fonctionne

Ouvrez ces adresses dans votre navigateur :

| Adresse | Ce que vous devez voir |
|---|---|
| http://localhost:8000/api/v1/health | `{"status":"ok","database":"up"}` |
| http://localhost:8000/docs | La documentation interactive de l'API (Swagger) |
| http://localhost:8080 | Adminer, pour voir la base de données (voir ci-dessous) |

**Se connecter à Adminer** : Système = `MySQL`, Serveur = `mysql`, Utilisateur = (votre `MYSQL_USER`),
Mot de passe = (votre `MYSQL_PASSWORD`), Base de données = `tantara`. Vous devez voir **17 tables**.

> Captures pour le rapport : la page `/docs`, la liste des 17 tables dans Adminer, le résultat de `/health`.

## 6. Créer les données de démonstration

```powershell
docker compose exec api python -m scripts.seed
```

Cela crée une organisation « demo », 3 utilisateurs (administrateur, relecteur, lecteur) et 3 sources.
Vous pouvez relancer cette commande sans risque : elle ne crée pas de doublons.

## 7. Lancer une première collecte

Collecter 5 articles de la Wikipédia en malgache (source n°1) :

```powershell
docker compose run --rm ai python -m data.scrape_web --source-id 1 --wiki-search "tantara" --lang mg --limit 5
```

Pour essayer **sans rien écrire** dans la base, ajoutez `--dry-run` à la fin.
Voir le résultat : http://localhost:8000/api/v1/dev/overview (nombre de textes bruts), ou, dans Adminer,
la table `texte_brut` (statut `pending`) et la table `scraping_job` (statut `done`).

Collecter les métadonnées et sous-titres d'une vidéo YouTube (source n°2), en remplaçant l'adresse :

```powershell
docker compose run --rm ai python -m data.scrape_youtube --source-id 2 --url "https://www.youtube.com/watch?v=XXXXXXXXXXX"
```

Ce script ne télécharge pas la vidéo : il garde le titre, la chaîne, la date, le lien et le texte des sous-titres.

**Règles à respecter** : le robot respecte `robots.txt` et attend 2 secondes entre deux requêtes.
Ne baissez pas ce délai. Vérifiez la licence de chaque source avant de réutiliser un contenu.

## 7 bis. Nettoyer les textes collectés (phase 2)

Les textes collectés sont « bruts » (statut `pending`). Le pipeline les nettoie, détecte la langue, repère les
doublons et calcule un score de qualité. Ils passent alors au statut `ready_for_review` (prêts pour la relecture)
ou sont rejetés avec un motif.

**Essai sur un petit jeu de démonstration** (utile pour comprendre et faire des captures) :

```powershell
docker compose run --rm ai python -m preprocessing.demo_seed
docker compose run --rm ai python -m preprocessing.process
docker compose run --rm ai python -m preprocessing.stats
```

Vous devez voir 2 textes nettoyés et 4 rejetés (doublon exact, quasi-doublon, langue incorrecte, texte trop court).
Ces textes sont fabriqués pour le test : **supprimez-les avant de constituer votre vrai corpus** :

```powershell
docker compose run --rm ai python -m preprocessing.demo_seed --purge
```

**Sur vos vrais textes collectés :**

```powershell
docker compose run --rm ai python -m preprocessing.process --dry-run     (simulation, n'écrit rien)
docker compose run --rm ai python -m preprocessing.process               (traitement réel)
docker compose run --rm ai python -m preprocessing.stats                 (statistiques pour le rapport)
```

Remarque : en simulation, le programme ne voit pas les doublons *à l'intérieur* du lot (puisqu'il n'écrit rien).
Pour des chants (hira gasy), ajoutez `--verse --min-line-words 1` pour garder les vers courts.

Dans Adminer, regardez les tables `texte_nettoye` (texte nettoyé, score, empreinte), `texte_brut` (colonnes
`status` et `reject_reason`) et `audit_log` (une ligne par traitement).

## 8. Lancer les tests automatiques

```powershell
docker compose run --rm api sh -c "pip install -q -r requirements-dev.txt && python -m pytest -q"
docker compose run --rm ai sh -c "pip install -q pytest && python -m pytest -q"
```

Vous devez voir « 40 passed » puis « 37 passed ». (Capture utile pour le chapitre « Tests ».)

## 8 bis. Tester l'API complète dans Swagger (phase 3)

### Préparer la mise à jour

1. Extrayez `phase3-patch.zip` dans `C:\Projets` (clic droit > WinRAR « Extract files... », destination `C:\Projets`,
   « Yes to All » si on demande de remplacer des fichiers).
2. Ouvrez votre fichier `.env` et **ajoutez cette ligne** (une clé secrète pour les jetons de connexion) :

```
JWT_SECRET=remplacez-par-une-longue-cle-secrete-de-64-caracteres-au-moins-0123456789
```

   Pour une clé vraiment aléatoire : `docker compose run --rm api python -c "import secrets; print(secrets.token_hex(32))"`
   et copiez le résultat après `JWT_SECRET=`.
3. **Reconstruisez** l'API (elle a de nouvelles bibliothèques) :

```powershell
docker compose up -d --build
```

4. Vérifiez : http://localhost:8000/docs doit maintenant montrer **beaucoup plus de routes** (auth, users, sources,
   review, corpus...).

### Se connecter dans Swagger

Les comptes créés par le seed (mot de passe = `ADMIN_PASSWORD` de votre `.env`) :

| Compte | Rôle | Peut faire |
|---|---|---|
| `admin@tantara.mg` | administrateur | tout : utilisateurs, sources, collectes, relecture, statistiques |
| `relecteur@tantara.mg` | relecteur | relire, corriger, valider, rejeter, déposer un texte |
| `lecteur@tantara.mg` | lecteur | consulter le corpus |

1. Sur la page `/docs`, cliquez sur le bouton **Authorize** (cadenas, en haut à droite).
2. Remplissez **username** (l'adresse e-mail) et **password**. Laissez `client_id` et `client_secret` **vides**.
3. Cliquez sur **Authorize**, puis **Close**. Le cadenas est maintenant fermé.
4. Pour tester une route : cliquez dessus, **Try it out**, remplissez si besoin, puis **Execute**. La réponse s'affiche en dessous.

Pour changer de compte : **Authorize > Logout**, puis reconnectez-vous avec un autre compte.
Le jeton dure **15 minutes** : si vous obtenez une erreur 401, reconnectez-vous.

### Parcours à essayer (en administrateur, puis en relecteur, puis en lecteur)

**A. En administrateur**
1. `GET /auth/me` : vérifie votre rôle.
2. `GET /sources` : liste les sources (la n°1 est Wikipédia en malgache).
3. `POST /scraping/jobs` avec ce corps (« Request body ») : met une collecte en file d'attente (statut `queued`).

```json
{"id_source": 1, "params": {"wiki_query": "angano", "lang": "mg", "limit": 5}}
```

4. Dans le terminal, **exécutez la collecte** (puis le nettoyage, qui suit automatiquement) :

```powershell
docker compose run --rm ai python -m data.run_jobs
```

5. `GET /scraping/jobs` : le job doit être `done`, avec le nombre de textes collectés.

**B. En relecteur** (Authorize > Logout > `relecteur@tantara.mg`)
1. `GET /review/queue` : la file des textes à relire (essayez `order=score_asc` pour voir d'abord les plus faibles).
2. `GET /review/{id_cleaned}` : détail d'un texte, avec sa source et sa licence.
3. `PATCH /review/{id_cleaned}/content` : corrige le texte (facultatif).
4. `POST /review/{id_cleaned}/decision` : valider, rejeter ou commenter.

```json
{"action": "validate", "genre": "tantara", "access_level": "public"}
```

```json
{"action": "reject", "comment": "Orthographe non corrigeable, source douteuse"}
```

   Essayez aussi un rejet **sans commentaire** : l'API doit le refuser (erreur 422).

**C. En lecteur** (`lecteur@tantara.mg`)
1. `GET /corpus` : le catalogue des textes validés (essayez les filtres `genre`, `region`, `q`).
2. `GET /corpus/{id_corpus}` : le texte complet.
3. Essayez `GET /review/queue` : l'API doit répondre **403** (le lecteur n'y a pas droit).

**D. De retour en administrateur** : `GET /admin/stats` et `GET /admin/audit` montrent les chiffres et le
journal de toutes les actions.

### Comprendre les erreurs

| Code | Signification | Que faire |
|---|---|---|
| 401 | Non connecté, ou jeton expiré | Authorize à nouveau |
| 403 | Votre rôle n'a pas ce droit | Utilisez un compte du bon rôle |
| 404 | Introuvable (ou appartenant à une autre organisation) | Vérifiez l'identifiant |
| 409 | Conflit (texte déjà validé, doublon...) | Lisez le message |
| 422 | Données incorrectes (commentaire manquant, genre absent...) | Corrigez le corps de la requête |
| 429 | Trop de tentatives de connexion | Attendez 1 minute |

## 9. Arrêter et redémarrer

| Je veux… | Commande |
|---|---|
| Arrêter (les données sont gardées) | `docker compose down` |
| Redémarrer | `docker compose up -d` |
| Voir les journaux de l'API | `docker compose logs -f api` (Ctrl+C pour quitter) |
| **Tout effacer** et repartir de zéro (base vidée) | `docker compose down -v` puis `docker compose up -d --build` |

## 10. Sauvegarder votre travail avec Git (indispensable)

```powershell
git init
git add .
git commit -m "Phase 1 : schéma MySQL, modèles SQLAlchemy, scrapers"
```

Créez ensuite un dépôt **privé** sur https://github.com et suivez les 2 commandes `git remote add origin ...`
et `git push -u origin main` qu'il vous affiche. Faites un commit à chaque étape terminée : votre encadreur
pourra voir l'historique du travail.

## Problèmes courants

| Symptôme | Cause probable | Solution |
|---|---|---|
| `docker : le terme n'est pas reconnu` | Docker pas installé ou pas redémarré | Installez Docker Desktop, redémarrez le PC |
| `Cannot connect to the Docker daemon` | Docker Desktop n'est pas lancé | Ouvrez Docker Desktop, attendez la baleine verte |
| Docker dit « virtualization disabled » | Virtualisation désactivée | Redémarrez, entrez dans le BIOS, activez « Intel VT-x » ou « SVM Mode », puis relancez |
| `port is already allocated` (8000, 8080 ou 3307) | Un autre programme utilise ce port | Fermez-le, ou changez le numéro à gauche dans `docker-compose.yml` (ex. `"8001:8000"`) |
| `/health` répond `database: down` ou erreur 503 | MySQL pas encore prêt | Attendez 1 minute, relancez `docker compose ps` |
| `les rôles sont absents` au seed | La base a été créée avant le script SQL | `docker compose down -v` puis `docker compose up -d --build` |
| Erreur `Access denied for user` | Vous avez changé les mots de passe dans `.env` après le 1er démarrage | `docker compose down -v` puis relancez (la base est recréée avec les nouveaux mots de passe) |
| `[robots.txt] refusé` | Le site interdit les robots | C'est voulu : respectez-le, choisissez une autre source |
| Le PC est très lent | Peu de RAM | Fermez le navigateur et les autres programmes ; dans Docker Desktop > Settings > Resources, limitez la mémoire à 2-3 Go |

## Annexe : sans Docker (si votre PC ne le supporte pas)

1. Installez **Python 3.11 ou 3.12** (https://www.python.org, cochez « Add Python to PATH ») et **MySQL 8**
   (« MySQL Installer » sur https://dev.mysql.com/downloads/installer/).
2. Dans MySQL (Workbench ou ligne de commande) : créez la base et l'utilisateur, puis importez le schéma :
   ```sql
   CREATE DATABASE tantara CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'tantara'@'localhost' IDENTIFIED BY 'VotreMotDePasse';
   GRANT ALL ON tantara.* TO 'tantara'@'localhost';
   ```
   puis exécutez le contenu de `infra\mysql\init\01_schema.sql` dans la base `tantara`.
3. Dans le terminal, à la racine du projet :
   ```powershell
   cd apps\api
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements-dev.txt
   $env:MYSQL_HOST="127.0.0.1"; $env:MYSQL_USER="tantara"; $env:MYSQL_PASSWORD="VotreMotDePasse"
   python -m scripts.seed
   uvicorn app.main:app --reload
   ```
4. Pour les scrapers : `cd ..\ai`, `pip install -r requirements.txt`, mêmes variables d'environnement, puis
   `python -m data.scrape_web --source-id 1 --wiki-search "tantara"`.
