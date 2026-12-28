"""Point d'entrée de l'API FastAPI."""
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Tantara SaaS API",
    version="0.3.0",
    description="Plateforme SaaS d'archivage culturel : tantara et hira gasy.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://hg-l2-eni-devops.onrender.com", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; script-src-attr 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self' https://cdn.jsdelivr.net"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response
    
# Inclusion sécurisée des routeurs de l'API
try:
    from app.api.v1 import admin, archives, auth, corpus, health, review, scraping, sources, users
    for module in (health, auth, users, sources, scraping, archives, review, corpus, admin):
        if hasattr(module, "router"):
            app.include_router(module.router, prefix="/api/v1")
except Exception as e:
    print(f"Mode secours activé (routeurs optionnels ignorés) : {e}")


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
                        <div id="login-error" class="alert alert-danger py-2 small d-none"></div>
                        <form id="login-form">
                            <div class="mb-3">
                                <label class="form-label fw-semibold small text-secondary">Email</label>
                                <input type="email" class="form-control bg-light" id="username"
                                       autocomplete="username" placeholder="vous@exemple.mg" required>
                            </div>
                            <div class="mb-4">
                                <label class="form-label fw-semibold small text-secondary">Mot de passe</label>
                                <input type="password" class="form-control bg-light" id="password"
                                       autocomplete="current-password" required>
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
                const errorBox = document.getElementById('login-error');
                errorBox.classList.add('d-none');

                const formData = new FormData();
                formData.append('username', document.getElementById('username').value.trim());
                formData.append('password', document.getElementById('password').value);

                try {
                    const res = await fetch('/api/v1/auth/login', { method: 'POST', body: formData });
                    if (!res.ok) {
                        errorBox.textContent = (res.status === 400 || res.status === 401 || res.status === 422)
                            ? 'Email ou mot de passe incorrect.'
                            : 'Erreur du serveur (code ' + res.status + ').';
                        errorBox.classList.remove('d-none');
                        return;
                    }
                    const data = await res.json();
                    localStorage.setItem('access_token', data.access_token);
                    window.location.href = '/dashboard';
                } catch (err) {
                    errorBox.textContent = 'Impossible de joindre le serveur.';
                    errorBox.classList.remove('d-none');
                }
            });
        </script>
    </body>
    </html>"""
    return HTMLResponse(content=html_content)


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def dashboard_page(request: Request):
    html_content = r"""<!DOCTYPE html>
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
        .table-card {
            background: white;
            border-radius: 1rem;
            box-shadow: 0 4px 15px rgba(0,0,0,0.05);
            overflow: hidden;
        }
.dots span { display: inline-block; width: 8px; height: 8px; margin-right: 3px;
             border-radius: 50%; background: #dc3545;
             animation: pulse 1s infinite ease-in-out; }
.dots span:nth-child(2) { animation-delay: .2s; }
.dots span:nth-child(3) { animation-delay: .4s; }
@keyframes pulse { 0%, 80%, 100% { opacity: .2; } 40% { opacity: 1; } }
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
                <a href="/login" onclick="localStorage.removeItem('access_token')"
                   class="btn btn-outline-light btn-sm rounded-pill px-3">Déconnexion</a>
                <button class="btn btn-warning btn-sm rounded-pill px-3 fw-bold"
                        data-bs-toggle="modal" data-bs-target="#addTextModal">
                    <i class="bi bi-plus-circle me-1"></i> Ajouter un texte
                </button>
            </div>
        </div>
    </nav>

    <main class="container my-5">
        <div class="hero-banner">
            <h1 class="fw-bold display-6 mb-2">Gestion du Corpus Malgache</h1>
            <p class="mb-0 opacity-75">Données chargées depuis la base de données • Lecture vocale des textes</p>
        </div>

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
                            <h2 class="fw-bold mb-1 text-primary" style="font-size:1.1rem;" id="stat-source">-</h2>
                        </div>
                        <div class="icon-box bg-success bg-opacity-10 text-success">
                            <i class="bi bi-database-fill-check"></i>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="table-card">
            <div class="d-flex justify-content-between align-items-center p-4 border-bottom">
                <h5 class="mb-0 fw-semibold">
                    <i class="bi bi-table me-2 text-primary"></i>
                    Corpus chargé depuis la base de données
                </h5>
                <button class="btn btn-sm btn-outline-primary rounded-pill" onclick="chargerCorpus()">
                    <i class="bi bi-arrow-clockwise me-1"></i> Actualiser
                </button>
            </div>
            <div class="px-4 py-3 border-bottom">
                <div class="input-group">
                    <input id="voice-q" type="search" class="form-control"
                           placeholder="Rechercher un texte validé (écrire ou parler)…">
                    <button id="mic-btn" type="button" class="btn btn-outline-primary"
                            title="Recherche vocale"><i class="bi bi-mic-fill"></i></button>
                    <button id="search-btn" type="button" class="btn btn-primary"
                            title="Rechercher"><i class="bi bi-search"></i></button>
                </div>
                <div id="voice-status" class="small text-muted mt-1"></div>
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
                            <td colspan="6" class="text-center text-muted py-4">Chargement...</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Modal Ajout de texte -->
        <div class="modal fade" id="addTextModal" tabindex="-1">
          <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content border-0 shadow-lg rounded-4">
              <div class="modal-header text-white" style="background: linear-gradient(135deg,#4f46e5,#7c3aed);">
                <h5 class="modal-title fw-bold">Enregistrer un texte malgache</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
              </div>
              <div class="modal-body p-4">
                <form id="form-add-text" onsubmit="ajouterTexte(event)">
                  <div class="mb-3">
                    <label class="form-label fw-semibold">Titre</label>
                    <input type="text" id="new-title" class="form-control rounded-3" required
                           placeholder="Ex: Tantara Ntaolo">
                  </div>

                  <!-- Les id_source correspondent aux sources créées par scripts/seed.py -->
                  <div class="mb-3">
                    <label class="form-label fw-semibold">Source</label>
                    <select id="new-source" class="form-select rounded-3" required>
                      <option value="1">Wikipédia en malgache</option>
                      <option value="2">YouTube (liens et métadonnées)</option>
                      <option value="3" selected>Dépôt manuel</option>
                    </select>
                  </div>

                  <div class="mb-3">
                    <label class="form-label fw-semibold">Genre</label>
                    <select id="new-genre" class="form-select rounded-3" required>
                      <option value="Culture / Histoire">Culture / Histoire</option>
                      <option value="Poésie / Musique">Poésie / Musique</option>
                      <option value="Actualité">Actualité</option>
                    </select>
                  </div>

                  <div class="mb-3">
                    <label class="form-label fw-semibold">Texte (contenu)</label>
                    <textarea id="new-content" class="form-control rounded-3" rows="5" required minlength="50"
                              oninput="majCompteur()"
                              placeholder="Soraty eto ny tantara na ny hira... (50 caractères minimum)"></textarea>
                    <div class="form-text" id="content-counter">0 / 50 caractères minimum</div>
                  </div>

                  <div class="d-flex justify-content-end gap-2">
                    <button type="button" class="btn btn-light rounded-pill" data-bs-dismiss="modal">Annuler</button>
                    <button type="submit" class="btn btn-primary rounded-pill px-4">Enregistrer</button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        </div>
    </main>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        let corpusData = [];
        const MIN_CONTENT_LENGTH = 50;
        const GENRE_LABELS = { tantara: "Culture / Histoire", hira_gasy: "Poésie / Musique" };

        function allerAuLogin() {
            localStorage.removeItem("access_token");
            window.location.href = "/login";
        }

        async function chargerCorpus(q = "") {
            const statusBadge = document.getElementById('api-status');
            const tbody = document.getElementById('corpus-table-body');

            const token = localStorage.getItem("access_token");
            if (!token) {
                window.location.href = "/login";
                return;
            }

            tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">
                <div class="spinner-border spinner-border-sm me-2"></div> Chargement depuis la base...
            </td></tr>`;

            try {
                const response = await fetch("/api/v1/corpus?size=50" + (q ? "&q=" + encodeURIComponent(q) : ""), {
                    headers: {
                        "Accept": "application/json",
                        "Authorization": "Bearer " + token
                    }
                });

                if (response.status === 401) {
                    allerAuLogin();
                    return;
                }
                if (!response.ok) {
                    throw new Error("API non accessible (code " + response.status + ")");
                }

                const data = await response.json();
                const items = data.items || data || [];

                corpusData = items.map(item => {
                    const content = item.content || item.excerpt || item.title || "Contenu non disponible";
                    const nbMots = content.trim() ? content.trim().split(/\s+/).length : 0;
                    return {
                        id: item.id || item.id_corpus || 0,
                        source: item.title || (item.source && item.source.name) || "Sans titre",
                        genre: GENRE_LABELS[item.genre] || item.genre || "Non défini",
                        words: item.word_count || nbMots,
                        status: "Validé",
                        content: content
                    };
                });

                statusBadge.className = "badge bg-success rounded-pill";
                statusBadge.innerText = "Connecté à la BDD";
                document.getElementById("stat-source").innerText = "Base de données (API)";
                renderUI();

            } catch (error) {
                console.error(error);
                statusBadge.className = "badge bg-warning text-dark rounded-pill";
                statusBadge.innerText = "Mode démo (API non dispo)";

                corpusData = [
                    { id: 1, source: "Gazety Malagasy", genre: "Actualité", words: 4320, status: "Validé",
                      content: "Ny gazety malagasy dia mitantara ny vaovao isan'andro momba ny firenena." },
                    { id: 2, source: "Tantara Ntaolo", genre: "Culture / Histoire", words: 8150, status: "Validé",
                      content: "Ny tantaran'Andrianampoinimerina dia iray amin'ny tantara malagasy lehibe indrindra." },
                    { id: 3, source: "Hira Gasy Collection", genre: "Poésie / Musique", words: 2900, status: "En attente",
                      content: "Ny hira gasy dia hira nentim-paharazana avy any amin'ny faritra avo." }
                ];
                document.getElementById("stat-source").innerText = "Démo locale";
                renderUI();
            }
        }

        function renderUI() {
            const tbody = document.getElementById('corpus-table-body');

            if (corpusData.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">Aucun texte trouvé</td></tr>`;
                document.getElementById('stat-total').innerText = 0;
                document.getElementById('stat-validated').innerText = 0;
                return;
            }

            tbody.innerHTML = corpusData.map(item => `
                <tr>
                    <td class="ps-4 text-muted">#${item.id}</td>
                    <td class="fw-bold text-dark">${item.source}</td>
                    <td><span class="badge bg-primary-subtle text-primary px-3 py-1 rounded-pill">${item.genre}</span></td>
                    <td>${Number(item.words).toLocaleString()}</td>
                    <td>
                        <span class="badge ${item.status === 'Validé' ? 'badge-success-soft' : 'badge-warning-soft'} rounded-pill px-3 py-1">
                            ${item.status}
                        </span>
                    </td>
                    <td class="pe-4 text-end">
                        <button onclick="lireTexte(${item.id})" class="btn btn-sm btn-outline-primary rounded-pill">
                            <i class="bi bi-volume-up-fill"></i> Écouter
                        </button>
                    </td>
                </tr>
            `).join('');

            document.getElementById('stat-total').innerText = corpusData.length;
            document.getElementById('stat-validated').innerText = corpusData.filter(d => d.status === 'Validé').length;
        }

    // ===== Recherche vocale (le serveur ne renvoie que les textes validés) =====
    const LANGUE_VOCALE = "fr-FR";   // à tester aussi avec "mg-MG"

    function initRechercheVocale() {
        const input = document.getElementById("voice-q");
        const micBtn = document.getElementById("mic-btn");
        const searchBtn = document.getElementById("search-btn");
        const info = document.getElementById("voice-status");
        if (!input || !micBtn || !searchBtn) return;

        const lancer = () => {
            const q = input.value.trim();
            info.innerText = q ? "Recherche : " + q : "";
            chargerCorpus(q);
        };

        searchBtn.addEventListener("click", lancer);
        input.addEventListener("keydown", e => { if (e.key === "Enter") lancer(); });
        input.addEventListener("input", () => { if (!input.value) lancer(); });

        const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SR) {
            micBtn.disabled = true;
            info.innerText = "Recherche vocale non disponible sur ce navigateur (utilisez Chrome).";
            return;
        }

        const rec = new SR();
        rec.lang = LANGUE_VOCALE;
        rec.interimResults = true;
        rec.maxAlternatives = 1;
        let enCours = false;

        micBtn.addEventListener("click", () => {
            if (enCours) { rec.stop(); return; }
            try { rec.start(); } catch (e) { console.error(e); }
        });
        rec.onstart = () => {
            enCours = true;
            micBtn.classList.replace("btn-outline-primary", "btn-danger");
            info.innerHTML = '<span class="dots"><span></span><span></span><span></span></span> Je vous écoute… parlez maintenant.';
        };
        rec.onend = () => {
            enCours = false;
            micBtn.classList.replace("btn-danger", "btn-outline-primary");
        };
        rec.onresult = (e) => {
            input.value = Array.from(e.results).map(r => r[0].transcript).join('');
            if (e.results[e.results.length - 1].isFinal) lancer();
        };
        rec.onerror = (e) => {
            const msgs = {
                "not-allowed": "Micro refusé : autorisez-le dans le navigateur.",
                "no-speech": "Aucune voix détectée, réessayez.",
                "network": "Erreur réseau pendant la reconnaissance vocale.",
                "language-not-supported": "Langue non supportée : essayez fr-FR."
            };
            info.innerText = msgs[e.error] || ("Erreur micro : " + e.error);
        };
    }
    document.addEventListener("DOMContentLoaded", initRechercheVocale);

        // Compteur de caractères en direct dans le formulaire
        function majCompteur() {
            const len = document.getElementById("new-content").value.trim().length;
            const counter = document.getElementById("content-counter");
            counter.innerText = len + " / " + MIN_CONTENT_LENGTH + " caractères minimum";
            counter.className = len >= MIN_CONTENT_LENGTH ? "form-text text-success" : "form-text text-danger";
        }

        async function ajouterTexte(event) {
            event.preventDefault();

            const title = document.getElementById("new-title").value.trim();
            const genre = document.getElementById("new-genre").value;
            const content = document.getElementById("new-content").value.trim();
            const idSource = parseInt(document.getElementById("new-source").value, 10);

            if (!title || !content) {
                alert("Titre et texte obligatoires");
                return;
            }

            if (content.length < MIN_CONTENT_LENGTH) {
                alert("Le texte doit contenir au moins " + MIN_CONTENT_LENGTH + " caractères (actuellement " + content.length + ").");
                return;
            }

            if (Number.isNaN(idSource)) {
                alert("Veuillez choisir une source.");
                return;
            }

            try {
                const token = localStorage.getItem("access_token");
                if (!token) {
                    allerAuLogin();
                    return;
                }

                // Appel API pour déposer le texte (stocké en BDD)
                const response = await fetch("/api/v1/archives", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "Authorization": "Bearer " + token
                    },
                    body: JSON.stringify({
                        id_source: idSource,
                        title: title,
                        content: content,
                        genre: genre
                    })
                });

                if (!response.ok) {
                    if (response.status === 401) {
                        allerAuLogin();
                        return;
                    }
                    let message = "Erreur " + response.status;
                    try {
                        const errData = await response.json();
                        if (Array.isArray(errData.detail)) {
                            // Erreurs de validation FastAPI (422) : message lisible
                            message = errData.detail.map(d => {
                                const champ = Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "";
                                return (champ ? champ + " : " : "") + d.msg;
                            }).join(" | ");
                        } else if (errData.detail) {
                            message = errData.detail;
                        }
                    } catch (_) { /* réponse non JSON */ }
                    throw new Error(message);
                }

                alert("Texte enregistré dans la base de données !");
                document.getElementById("form-add-text").reset();
                majCompteur();
                bootstrap.Modal.getInstance(document.getElementById("addTextModal")).hide();

                // Recharger le corpus
                chargerCorpus();

            } catch (e) {
                console.error(e);
                alert("Impossible d'enregistrer : " + e.message);
            }
        }

        function lireTexte(id) {
            const item = corpusData.find(d => d.id === id);
            if (!item) return;

            const texte = (item.content || item.source || "").trim();
            if (!texte) {
                alert("Aucun texte à lire");
                return;
            }

            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(texte);
            utterance.lang = "mg";
            utterance.rate = 0.9;

            const voices = window.speechSynthesis.getVoices();
            const v = voices.find(x => x.lang.toLowerCase().startsWith("mg"))
                   || voices.find(x => x.lang.startsWith("fr"))
                   || voices[0];
            if (v) utterance.voice = v;

            window.speechSynthesis.speak(utterance);
        }

        if (typeof speechSynthesis !== "undefined") {
            speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices();
        }

        document.addEventListener("DOMContentLoaded", () => chargerCorpus());
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content)
