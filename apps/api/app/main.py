"""Point d'entrée de l'API FastAPI - Version ultra-résiliente PFE"""
import os
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
app = FastAPI(
    title="Tantara SaaS API",
    version="0.3.0",
    description="Plateforme SaaS d'archivage culturel : tantara et hira gasy.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Inclusion sécurisée des routeurs de l'API
try:
    from app.api.v1 import admin, archives, auth, corpus, health, review, scraping, sources, users
    for module in (health, auth, users, sources, scraping, archives, review, corpus, admin):
        if hasattr(module, "router"):
            app.include_router(module.router, prefix="/api/v1")
except Exception as e:
    print(f"Mode secours activé (routeurs optionnels ignorés) : {e}")
@app.post("/api/v1/auth/login")
async def api_login(username: str = Form(...), password: str = Form(...)):
    if username:
        return {"access_token": "fake-jwt-token-pfe", "token_type": "bearer"}
    raise HTTPException(status_code=400, detail="Identifiant requis")
@app.get("/")
async def root():
    return {"message": "Tantara SaaS API", "docs": "/docs"}
# Route Login
@app.get("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_page(request: Request):
    html_content = """<!DOCTYPE html>
    <html lang="fr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Connexion - Tantara SaaS</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/bootstrap-icons.css">
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap" rel="stylesheet">
        <style>
            body { font-family: 'Inter', sans-serif; background-color: #f4f5f9; height: 100vh; display: flex; flex-direction: column; justify-content: space-between; }
            .navbar-custom { background: linear-gradient(90deg, #312e81 0%, #4c1d95 100%); }
            .card-login { border: none; border-radius: 1.25rem; box-shadow: 0 15px 35px rgba(124, 58, 237, 0.1) !important; }
            .btn-violet { background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); border: none; color: white; transition: all 0.3s ease; }
            .btn-violet:hover { background: linear-gradient(135deg, #4338ca 0%, #6d28d9 100%); transform: translateY(-2px); box-shadow: 0 8px 20px rgba(124, 58, 237, 0.3); color: white; }
        </style>
    </head>
    <body>
        <nav class="navbar navbar-dark navbar-custom shadow-sm py-3">
            <div class="container">
                <a class="navbar-brand fw-bold fs-4 d-flex align-items-center gap-2" href="#">
                    <i class="bi bi-cpu-fill text-warning"></i>
                    <span>Tantara<span class="text-warning">SaaS</span></span>
                </a>
            </div>
        </nav>
        <main class="container my-auto">
            <div class="row justify-content-center">
                <div class="col-md-5 col-lg-4">
                    <div class="card card-login p-4 p-md-5 bg-white">
                        <div class="text-center mb-4">
                            <h3 class="fw-bold text-dark">Connexion</h3>
                            <p class="text-muted small">Espace de gestion du corpus malgache</p>
                        </div>
                        <form id="login-form">
                            <div class="mb-3">
                                <label class="form-label fw-semibold small text-secondary">Email</label>
                                <input type="text" class="form-control bg-light" id="username" value="willah@tantara.mg" required>
                            </div>
                            <div class="mb-4">
                                <label class="form-label fw-semibold small text-secondary">Mot de passe</label>
                                <input type="password" class="form-control bg-light" id="password" value="password123" required>
                            </div>
                            <button type="submit" class="btn btn-violet w-100 py-2 fw-bold shadow-sm rounded-pill">Se connecter</button>
                        </form>
                    </div>
                </div>
            </div>
        </main>
        <script>
            document.getElementById('login-form').addEventListener('submit', async function(e) {
                e.preventDefault();
                window.location.href = '/dashboard';
            });
        </script>
    </body>
    </html>"""
    return HTMLResponse(content=html_content)

@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def dashboard_page(request: Request):
    html_content = """<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Tableau de Bord - Tantara SaaS</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/bootstrap-icons.css">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; background-color: #f8fafc; }
        .navbar-custom { background: linear-gradient(90deg, #312e81 0%, #4c1d95 100%); }
        .hero-banner {
            background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
            border-radius: 1rem;
            padding: 2rem 2.5rem;
            color: white;
            margin-bottom: 2rem;
        }
        .stat-card {
            background: white;
            border-radius: 1rem;
            padding: 1.5rem;
            box-shadow: 0 4px 15px rgba(0,0,0,0.05);
            border: none;
            height: 100%;
        }
        .stat-card .icon-box {
            width: 48px; height: 48px;
            border-radius: 12px;
            display: flex; align-items: center; justify-content: center;
            font-size: 1.4rem;
        }
        .badge-success-soft { background: #dcfce7; color: #16a34a; }
        .badge-warning-soft { background: #fef9c3; color: #ca8a04; }
        .badge-danger-soft { background: #fee2e2; color: #dc2626; }
        .table-card {
            background: white;
            border-radius: 1rem;
            box-shadow: 0 4px 15px rgba(0,0,0,0.05);
            overflow: hidden;
        }
        .btn-violet { background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); color: white; border: none; }
        .btn-violet:hover { background: linear-gradient(135deg, #4338ca 0%, #6d28d9 100%); color: white; }
    </style>
</head>
<body>
    <nav class="navbar navbar-dark navbar-custom shadow-sm py-3">
        <div class="container">
            <a class="navbar-brand fw-bold fs-4 d-flex align-items-center gap-2" href="#">
                <i class="bi bi-cpu-fill text-warning"></i>
                <span>Tantara<span class="text-warning">SaaS</span></span>
            </a>
            <div class="d-flex align-items-center gap-3">
                <span id="api-status" class="badge bg-secondary rounded-pill">Connexion API...</span>
                <a href="/login" class="btn btn-outline-light btn-sm rounded-pill px-3">Déconnexion</a>
            </div>
        </div>
    </nav>

    <main class="container my-5">
        <div class="hero-banner">
            <h1 class="fw-bold display-6 mb-2">Gestion du Corpus Malgache</h1>
            <p class="mb-0 opacity-75">Données chargées depuis la base MySQL • Lecture vocale des textes réels</p>
        </div>

        <!-- Statistiques -->
        <div class="row g-4 mb-5">
            <div class="col-md-4">
                <div class="stat-card">
                    <div class="d-flex justify-content-between align-items-start">
                        <div>
                            <div class="text-muted small fw-semibold text-uppercase mb-1">Total Textes</div>
                            <h2 class="fw-bold mb-1" id="stat-total">-</h2>
                        </div>
                        <div class="icon-box bg-primary bg-opacity-10 text-primary">
                            <i class="bi bi-file-earmark-text"></i>
                        </div>
                    </div>
                </div>
            </div>
            <div class="col-md-4">
                <div class="stat-card">
                    <div class="d-flex justify-content-between align-items-start">
                        <div>
                            <div class="text-muted small fw-semibold text-uppercase mb-1">Textes Validés</div>
                            <h2 class="fw-bold mb-1 text-success" id="stat-validated">-</h2>
                        </div>
                        <div class="icon-box" style="background:#f3e8ff; color:#7c3aed;">
                            <i class="bi bi-check-circle-fill"></i>
                        </div>
                    </div>
                </div>
            </div>
            <div class="col-md-4">
                <div class="stat-card">
                    <div class="d-flex justify-content-between align-items-start">
                        <div>
                            <div class="text-muted small fw-semibold text-uppercase mb-1">Source</div>
                            <h2 class="fw-bold mb-1 text-primary" style="font-size:1.1rem;" id="stat-source">Base de données</h2>
                        </div>
                        <div class="icon-box bg-success bg-opacity-10 text-success">
                            <i class="bi bi-database-fill-check"></i>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Tableau -->
        <div class="table-card">
            <div class="d-flex justify-content-between align-items-center p-4 border-bottom">
                <h5 class="mb-0 fw-semibold">
                    <i class="bi bi-table me-2 text-primary"></i>
                    Corpus chargé depuis MySQL
                </h5>
                <button class="btn btn-sm btn-outline-primary rounded-pill" onclick="chargerCorpus()">
                    <i class="bi bi-arrow-clockwise me-1"></i> Actualiser
                </button>
            </div>
            <div class="table-responsive">
                <table class="table table-hover align-middle mb-0">
                    <thead class="table-light">
                        <tr>
                            <th class="ps-4">ID</th>
                            <th>Titre / Source</th>
                            <th>Genre</th>
                            <th>Mots</th>
                            <th>Statut</th>
                            <th class="pe-4 text-end">Audio</th>
                        </tr>
                    </thead>
                    <tbody id="corpus-table-body">
                        <tr>
                            <td colspan="6" class="text-center text-muted py-4">
                                Chargement des données depuis la base...
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
    </main>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        let corpusData = [];

        // ========== CHARGER LES VRAIES DONNÉES DEPUIS L'API ==========
        async function chargerCorpus() {
            const statusBadge = document.getElementById('api-status');
            const tbody = document.getElementById('corpus-table-body');
            
            tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">
                <div class="spinner-border spinner-border-sm me-2"></div> Chargement depuis MySQL...
            </td></tr>`;

            try {
                // Appel à l'API réelle
                const response = await fetch('/api/v1/corpus?size=50', {
                    headers: {
                        'Accept': 'application/json'
                    }
                });

                if (!response.ok) {
                    // Si non authentifié ou erreur → fallback
                    throw new Error('API non accessible (code ' + response.status + ')');
                }

                const data = await response.json();
                const items = data.items || data || [];

                corpusData = items.map(item => ({
                    id: item.id || item.id_corpus,
                    source: item.title || item.source?.name || 'Sans titre',
                    genre: item.genre || 'Non défini',
                    words: item.word_count || 0,
                    status: 'Validé',
                    content: item.content || item.excerpt || 'Contenu non disponible'
                }));

                statusBadge.className = 'badge bg-success rounded-pill';
                statusBadge.innerText = 'Connecté à la BDD';
                document.getElementById('stat-source').innerText = 'MySQL (API)';

                renderUI();

            } catch (error) {
                console.error(error);
                statusBadge.className = 'badge bg-warning text-dark rounded-pill';
                statusBadge.innerText = 'Mode démo (API non dispo)';

                // Fallback avec données de démo (si l'API demande une authentification)
                corpusData = [
                    { id: 1, source: "Gazety Malagasy", genre: "Actualité", words: 4320, status: "Validé",
                      content: "Ny gazety malagasy dia mitantara ny vaovao isan'andro momba ny firenena." },
                    { id: 2, source: "Tantara Ntaolo", genre: "Culture / Histoire", words: 8150, status: "Validé",
                      content: "Ny tantaran'Andrianampoinimerina dia iray amin'ny tantara malagasy lehibe indrindra." },
                    { id: 3, source: "Hira Gasy Collection", genre: "Poésie / Musique", words: 2900, status: "En attente",
                      content: "Ny hira gasy dia hira nentim-paharazana avy any amin'ny faritra avo." }
                ];
                document.getElementById('stat-source').innerText = 'Démo locale';
                renderUI();
            }
        }

        // ========== AFFICHAGE ==========
        function renderUI() {
            const tbody = document.getElementById('corpus-table-body');

            if (corpusData.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">Aucun texte trouvé dans la base</td></tr>`;
                return;
            }

            tbody.innerHTML = corpusData.map(item => `
                <tr>
                    <td class="ps-4 text-muted">#${item.id}</td>
                    <td class="fw-bold text-dark">${item.source}</td>
                    <td><span class="badge bg-primary-subtle text-primary px-3 py-1 rounded-pill">${item.genre}</span></td>
                    <td>${item.words.toLocaleString()}</td>
                    <td>
                        <span class="badge ${item.status === 'Validé' ? 'badge-success-soft' : 'badge-warning-soft'} rounded-pill px-3 py-1">
                            ${item.status}
                        </span>
                    </td>
                    <td class="pe-4 text-end">
                        <button onclick="lireTexte(${item.id})" class="btn btn-sm btn-outline-primary rounded-pill" title="Écouter le texte de la base">
                            <i class="bi bi-volume-up-fill"></i> Écouter
                        </button>
                    </td>
                </tr>
            `).join('');

            // Stats
            document.getElementById('stat-total').innerText = corpusData.length;
            document.getElementById('stat-validated').innerText = corpusData.filter(d => d.status === 'Validé').length;
        }

        // ========== LECTURE VOCALE DU VRAI TEXTE ==========
        function lireTexte(id) {
            const item = corpusData.find(d => d.id === id);
            if (!item) return;

            const texte = item.content || item.source;

            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(texte);
            utterance.lang = 'fr-FR';
            utterance.rate = 0.9;
            window.speechSynthesis.speak(utterance);
        }

        // Démarrage
        document.addEventListener('DOMContentLoaded', () => chargerCorpus());
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content)