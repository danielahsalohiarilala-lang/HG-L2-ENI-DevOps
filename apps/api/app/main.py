"""Point d'entrée de l'API FastAPI - Tantara SaaS"""
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Tantara SaaS API",
    version="0.4.0",
    description="Plateforme SaaS d'archivage culturel : tantara et hira gasy.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://hg-l2-eni-devops.onrender.com", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware de sécurité HTTP
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:; "
        "img-src 'self' data: blob: https://fastapi.tiangolo.com; "
        "media-src 'self' blob:; "
        "connect-src 'self' https://cdn.jsdelivr.net; "
        "frame-ancestors 'none'"
    )
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

# Inclusion des routeurs de l'API
try:
    from app.api.v1 import admin, archives, auth, corpus, health, review, scraping, sources, users
    for module in (health, auth, users, sources, scraping, archives, review, corpus, admin):
        if hasattr(module, "router"):
            app.include_router(module.router, prefix="/api/v1")
except Exception as e:
    print(f"Mode secours activé (routeurs optionnels ignorés) : {e}")

# Vocaux : chargé à part, pour qu'une erreur ici n'empêche pas les autres routeurs de fonctionner
try:
    from app.api.v1 import audio
    app.include_router(audio.router, prefix="/api/v1")
    app.include_router(audio.page_router)
except Exception as e:
    print(f"Routeur des vocaux ignoré : {e}")


@app.get("/")
async def root():
    return {"message": "Tantara SaaS API", "docs": "/docs"}



# ========== PAGE LOGIN ==========
@app.get("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_page(request: Request):
    html_content = r"""<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Connexion - Tantara SaaS</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; background: linear-gradient(135deg, #f8fafc 0%, #e0e7ff 100%); min-height: 100vh; }
        .navbar-custom { background: linear-gradient(90deg, #312e81 0%, #4c1d95 100%); }
        .login-card { background: white; border-radius: 1.25rem; box-shadow: 0 20px 50px rgba(79,70,229,0.15); padding: 2.5rem; max-width: 420px; width: 100%; }
        .btn-login { background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); border: none; color: white; font-weight: 600; padding: 0.75rem; border-radius: 999px; }
        .btn-login:hover { opacity: 0.95; color: white; }
    </style>
</head>
<body>
    <nav class="navbar navbar-dark navbar-custom py-3">
        <div class="container">
            <a class="navbar-brand fw-bold fs-4" href="#"><span class="text-warning">●</span> Tantara<span class="text-warning">SaaS</span></a>
        </div>
    </nav>
    <div class="d-flex align-items-center justify-content-center" style="min-height: calc(100vh - 80px);">
        <div class="login-card">
            <div class="text-center mb-4">
                <h3 class="fw-bold mb-1">Connexion</h3>
                <p class="text-muted small mb-0">Espace de gestion du corpus malgache</p>
            </div>
            <div id="error-box" class="alert alert-danger py-2 small d-none" role="alert"></div>
            <form id="login-form" onsubmit="handleLogin(event)">
                <div class="mb-3">
                    <label class="form-label fw-semibold">Adresse email</label>
                    <input type="email" id="email" class="form-control form-control-lg rounded-3"
                           autocomplete="username" placeholder="vous@exemple.mg" required>
                </div>
                <div class="mb-4">
                    <label class="form-label fw-semibold">Mot de passe</label>
                    <input type="password" id="password" class="form-control form-control-lg rounded-3"
                           autocomplete="current-password" required>
                </div>
                <button type="submit" class="btn btn-login w-100" id="btn-login">Se connecter</button>
            </form>
        </div>
    </div>
    <script>
        async function handleLogin(event) {
            event.preventDefault();
            const errorBox = document.getElementById("error-box");
            const btn = document.getElementById("btn-login");
            errorBox.classList.add("d-none");
            btn.disabled = true;
            btn.innerText = "Connexion...";
            try {
                const formData = new FormData();
                formData.append("username", document.getElementById("email").value.trim());
                formData.append("password", document.getElementById("password").value);
                const response = await fetch("/api/v1/auth/login", { method: "POST", body: formData });
                if (response.status === 429) {
                    throw new Error("Trop de tentatives. Patientez une minute puis réessayez.");
                }
                if (!response.ok) {
                    throw new Error(response.status === 401 || response.status === 422
                        ? "Email ou mot de passe incorrect."
                        : "Erreur du serveur (code " + response.status + ").");
                }
                const data = await response.json();
                localStorage.setItem("access_token", data.access_token);
                window.location.href = "/dashboard";
            } catch (err) {
                errorBox.innerText = err.message;
                errorBox.classList.remove("d-none");
                btn.disabled = false;
                btn.innerText = "Se connecter";
            }
        }
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content)



# ========== DASHBOARD ==========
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
        .hero-banner { background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); border-radius: 1rem; padding: 2rem 2.5rem; color: white; margin-bottom: 2rem; }
        .stat-card { background: white; border-radius: 1rem; padding: 1.5rem; box-shadow: 0 4px 15px rgba(0,0,0,0.05); border: none; height: 100%; }
        .stat-card .icon-box { width: 48px; height: 48px; border-radius: 12px; display: flex; align-items: center; justify-content: center; font-size: 1.4rem; }
        .badge-success-soft { background: #dcfce7; color: #16a34a; }
        .badge-warning-soft { background: #fef9c3; color: #ca8a04; }
        .table-card { background: white; border-radius: 1rem; box-shadow: 0 4px 15px rgba(0,0,0,0.05); overflow: hidden; }
        tr.clickable-row { cursor: pointer; }
        tr.clickable-row:hover { background-color: #f1f5f9 !important; }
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
                <a href="/audios" class="btn btn-outline-light btn-sm rounded-pill px-3">Vocaux</a>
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
            <p class="mb-0 opacity-75">Cliquez sur une ligne pour lire le texte, l'écouter et enregistrer votre voix</p>
        </div>

        <div class="row g-4 mb-5">
            <div class="col-md-4">
                <div class="stat-card"><div class="d-flex justify-content-between align-items-start">
                    <div><div class="text-muted small fw-semibold text-uppercase mb-1">Total Textes</div><h2 class="fw-bold mb-1" id="stat-total">-</h2></div>
                    <div class="icon-box bg-primary bg-opacity-10 text-primary"><i class="bi bi-file-earmark-text"></i></div>
                </div></div>
            </div>
            <div class="col-md-4">
                <div class="stat-card"><div class="d-flex justify-content-between align-items-start">
                    <div><div class="text-muted small fw-semibold text-uppercase mb-1">Textes Validés</div><h2 class="fw-bold mb-1 text-success" id="stat-validated">-</h2></div>
                    <div class="icon-box" style="background:#f3e8ff; color:#7c3aed;"><i class="bi bi-check-circle-fill"></i></div>
                </div></div>
            </div>
            <div class="col-md-4">
                <div class="stat-card"><div class="d-flex justify-content-between align-items-start">
                    <div><div class="text-muted small fw-semibold text-uppercase mb-1">Source</div><h2 class="fw-bold mb-1 text-primary" style="font-size:1.1rem;" id="stat-source">-</h2></div>
                    <div class="icon-box bg-success bg-opacity-10 text-success"><i class="bi bi-database-fill-check"></i></div>
                </div></div>
            </div>
        </div>

        <div class="table-card">
            <div class="d-flex justify-content-between align-items-center p-4 border-bottom">
                <h5 class="mb-0 fw-semibold"><i class="bi bi-table me-2 text-primary"></i>Corpus</h5>
                <button class="btn btn-sm btn-outline-primary rounded-pill" onclick="chargerCorpus()">
                    <i class="bi bi-arrow-clockwise me-1"></i> Actualiser
                </button>
            </div>
            <div class="table-responsive">
                <table class="table table-hover align-middle mb-0">
                    <thead class="table-light">
                        <tr><th class="ps-4">ID</th><th>Titre / Source</th><th>Genre</th><th>Mots</th><th>Statut</th><th class="pe-4 text-end">Audio</th></tr>
                    </thead>
                    <tbody id="corpus-table-body">
                        <tr><td colspan="6" class="text-center text-muted py-4">Chargement...</td></tr>
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Modal : ajout d'un texte -->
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
                    <input type="text" id="new-title" class="form-control rounded-3" required placeholder="Ex: Tantara Ntaolo">
                  </div>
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
                              oninput="majCompteur()" placeholder="Soraty eto ny tantara na ny hira... (50 caractères minimum)"></textarea>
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

        <!-- Modal : texte sélectionné, lecture, enregistrement vocal -->
        <div class="modal fade" id="textDetailModal" tabindex="-1">
          <div class="modal-dialog modal-lg modal-dialog-centered modal-dialog-scrollable">
            <div class="modal-content border-0 shadow-lg rounded-4">
              <div class="modal-header text-white" style="background: linear-gradient(135deg,#4f46e5,#7c3aed);">
                <h5 class="modal-title fw-bold" id="modal-title">Détail du texte</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
              </div>
              <div class="modal-body p-4">
                <div class="mb-3">
                  <span class="badge bg-primary-subtle text-primary me-2" id="modal-genre">Genre</span>
                  <span class="badge bg-success-subtle text-success" id="modal-status">Statut</span>
                </div>

                <div class="p-3 rounded-3 bg-light mb-4" style="max-height: 260px; overflow-y: auto;">
                  <p id="modal-content" class="mb-0" style="white-space: pre-wrap; line-height: 1.7;"></p>
                </div>

                <div class="d-flex flex-wrap gap-2 align-items-center">
                  <button id="btn-play" class="btn btn-primary rounded-pill px-4" onclick="lireTexteModal()">
                    <i class="bi bi-play-fill me-1"></i> Lire le texte
                  </button>
                  <button id="btn-stop" class="btn btn-outline-secondary rounded-pill px-3" onclick="arreterLecture()" style="display:none;">
                    <i class="bi bi-stop-fill"></i> Stop
                  </button>
                  <button id="btn-record" class="btn btn-danger rounded-pill px-4" onclick="basculerEnregistrement()" title="Enregistrer ma voix">
                    <i class="bi bi-mic-fill me-1" id="record-icon"></i> <span id="record-label">Enregistrer ma voix</span>
                  </button>
                </div>

                <div id="record-status" class="mt-3 small text-muted" style="display:none;">
                  <i class="bi bi-record-circle text-danger"></i> Enregistrement en cours...
                </div>

                <div id="zone-envoi" class="mt-3" style="display:none;">
                  <audio id="audio-preview" class="w-100" controls></audio>
                  <div class="d-flex flex-wrap gap-2 align-items-center mt-2">
                    <button id="btn-envoyer" class="btn btn-success rounded-pill px-4" onclick="envoyerVocal()">
                      <i class="bi bi-send-fill me-1"></i> Envoyer pour validation
                    </button>
                    <span class="small text-muted">Votre vocal sera visible par les autres utilisateurs après validation par un administrateur.</span>
                  </div>
                </div>

                <hr class="my-4">
                <h6 class="fw-semibold mb-3"><i class="bi bi-soundwave me-2 text-primary"></i>Lectures vocales de ce texte</h6>
                <div id="vocaux-liste"></div>
              </div>
            </div>
          </div>
        </div>
    </main>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        let corpusData = [];
        let currentItem = null;
        let mediaRecorder = null;
        let audioChunks = [];
        let isRecording = false;
        let abandonEnregistrement = false;
        let blobVocal = null;
        let debutEnregistrement = 0;
        let dureeVocal = 0;
        let modeDemo = false;
        let vocauxDisponibles = false;
        let peutValider = false;
        let lecteurVocal = null;
        const MIN_CONTENT_LENGTH = 50;
        const MAX_OCTETS_VOCAL = 5 * 1024 * 1024;
        const GENRE_LABELS = { tantara: "Culture / Histoire", hira_gasy: "Poésie / Musique" };
        const STATUTS_VOCAL = {
            pending: ["bg-warning text-dark", "En attente de validation"],
            validated: ["bg-success", "Validé"],
            rejected: ["bg-danger", "Rejeté"]
        };

        function echapper(texte) {
            return String(texte == null ? "" : texte)
                .replace(/&/g, "&amp;").replace(/</g, "&lt;")
                .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
        }

        function entetes() {
            return { "Authorization": "Bearer " + localStorage.getItem("access_token") };
        }

        function allerAuLogin() {
            localStorage.removeItem("access_token");
            window.location.href = "/login";
        }

        function messageErreur(erreur, parDefaut) {
            if (erreur && erreur.detail) {
                if (typeof erreur.detail === "string") { return erreur.detail; }
                if (erreur.detail.message) { return erreur.detail.message; }
            }
            return parDefaut;
        }

        // ---------- Chargement du corpus ----------
        async function chargerCorpus() {
            const statusBadge = document.getElementById("api-status");
            const tbody = document.getElementById("corpus-table-body");
            if (!localStorage.getItem("access_token")) {
                window.location.href = "/login";
                return;
            }

            tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">
                <div class="spinner-border spinner-border-sm me-2"></div> Chargement depuis la base...
            </td></tr>`;

            try {
                const response = await fetch("/api/v1/corpus?size=50", {
                    headers: Object.assign({ "Accept": "application/json" }, entetes())
                });
                if (response.status === 401) { allerAuLogin(); return; }
                if (!response.ok) { throw new Error("API non accessible (code " + response.status + ")"); }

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

                modeDemo = false;
                statusBadge.className = "badge bg-success rounded-pill";
                statusBadge.innerText = "Connecté à la BDD";
                document.getElementById("stat-source").innerText = "Base de données (API)";
                renderUI();
                await chargerDroits();
            } catch (error) {
                console.error(error);
                modeDemo = true;
                vocauxDisponibles = false;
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

        async function chargerDroits() {
            vocauxDisponibles = false;
            peutValider = false;
            try {
                const r = await fetch("/api/v1/audios/droits", { headers: entetes() });
                if (r.status === 401) { allerAuLogin(); return; }
                if (r.ok) {
                    vocauxDisponibles = true;
                    peutValider = (await r.json()).peut_valider === true;
                }
            } catch (e) {
                console.error(e);
            }
        }

        function renderUI() {
            const tbody = document.getElementById("corpus-table-body");

            if (corpusData.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">Aucun texte trouvé</td></tr>`;
                document.getElementById("stat-total").innerText = 0;
                document.getElementById("stat-validated").innerText = 0;
                return;
            }

            tbody.innerHTML = corpusData.map(item => `
                <tr class="clickable-row" onclick="ouvrirTexte(${item.id})">
                    <td class="ps-4 text-muted">#${item.id}</td>
                    <td class="fw-bold text-dark">${echapper(item.source)}</td>
                    <td><span class="badge bg-primary-subtle text-primary px-3 py-1 rounded-pill">${echapper(item.genre)}</span></td>
                    <td>${Number(item.words).toLocaleString()}</td>
                    <td>
                        <span class="badge ${item.status === "Validé" ? "badge-success-soft" : "badge-warning-soft"} rounded-pill px-3 py-1">
                            ${echapper(item.status)}
                        </span>
                    </td>
                    <td class="pe-4 text-end">
                        <button class="btn btn-sm btn-outline-primary rounded-pill">
                            <i class="bi bi-play-fill"></i> Ouvrir
                        </button>
                    </td>
                </tr>
            `).join("");

            document.getElementById("stat-total").innerText = corpusData.length;
            document.getElementById("stat-validated").innerText = corpusData.filter(d => d.status === "Validé").length;
        }

        // ---------- Fenêtre du texte sélectionné ----------
        function ouvrirTexte(id) {
            currentItem = corpusData.find(d => d.id === id);
            if (!currentItem) { return; }

            nettoyerModal();
            document.getElementById("modal-title").innerText = currentItem.source;
            document.getElementById("modal-genre").innerText = currentItem.genre;
            document.getElementById("modal-status").innerText = currentItem.status;
            document.getElementById("modal-content").innerText = currentItem.content || "Aucun contenu disponible.";

            bootstrap.Modal.getOrCreateInstance(document.getElementById("textDetailModal")).show();
            chargerVocaux(currentItem.id);
        }

        function nettoyerModal() {
            window.speechSynthesis.cancel();
            if (lecteurVocal) { lecteurVocal.pause(); lecteurVocal = null; }
            if (isRecording && mediaRecorder) {
                abandonEnregistrement = true;
                mediaRecorder.stop();
            }
            blobVocal = null;
            isRecording = false;
            document.getElementById("zone-envoi").style.display = "none";
            document.getElementById("audio-preview").removeAttribute("src");
            document.getElementById("btn-stop").style.display = "none";
            document.getElementById("btn-play").style.display = "inline-block";
            majInterfaceEnregistrement();
        }

        // ---------- Lecture du texte (synthèse vocale du navigateur) ----------
        function lireTexteModal() {
            if (!currentItem) { return; }
            const texte = (currentItem.content || currentItem.source || "").trim();
            if (!texte) { alert("Aucun texte à lire"); return; }

            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(texte);
            utterance.lang = "mg";
            utterance.rate = 0.9;

            const voices = window.speechSynthesis.getVoices();
            const v = voices.find(x => x.lang.toLowerCase().startsWith("mg"))
                   || voices.find(x => x.lang.startsWith("fr"))
                   || voices[0];
            if (v) { utterance.voice = v; }

            utterance.onstart = () => {
                document.getElementById("btn-play").style.display = "none";
                document.getElementById("btn-stop").style.display = "inline-block";
            };
            utterance.onend = () => {
                document.getElementById("btn-play").style.display = "inline-block";
                document.getElementById("btn-stop").style.display = "none";
            };
            window.speechSynthesis.speak(utterance);
        }

        function arreterLecture() {
            window.speechSynthesis.cancel();
            document.getElementById("btn-play").style.display = "inline-block";
            document.getElementById("btn-stop").style.display = "none";
        }

        // ---------- Enregistrement de la voix ----------
        function majInterfaceEnregistrement() {
            const bouton = document.getElementById("btn-record");
            document.getElementById("record-status").style.display = isRecording ? "block" : "none";
            document.getElementById("record-label").innerText = isRecording ? "Arrêter" : "Enregistrer ma voix";
            document.getElementById("record-icon").className = isRecording ? "bi bi-stop-fill me-1" : "bi bi-mic-fill me-1";
            bouton.classList.toggle("btn-dark", isRecording);
            bouton.classList.toggle("btn-danger", !isRecording);
        }

        async function basculerEnregistrement() {
            if (isRecording) {
                mediaRecorder.stop();
                return;
            }
            if (!navigator.mediaDevices || !window.MediaRecorder) {
                alert("Votre navigateur ne permet pas l'enregistrement audio.");
                return;
            }
            arreterLecture();
            try {
                const flux = await navigator.mediaDevices.getUserMedia({ audio: true });
                audioChunks = [];
                abandonEnregistrement = false;
                blobVocal = null;
                mediaRecorder = new MediaRecorder(flux);

                mediaRecorder.ondataavailable = (e) => {
                    if (e.data && e.data.size > 0) { audioChunks.push(e.data); }
                };
                mediaRecorder.onstop = () => {
                    flux.getTracks().forEach(piste => piste.stop());
                    isRecording = false;
                    majInterfaceEnregistrement();
                    if (abandonEnregistrement) { return; }
                    dureeVocal = (Date.now() - debutEnregistrement) / 1000;
                    blobVocal = new Blob(audioChunks, { type: mediaRecorder.mimeType || "audio/webm" });
                    document.getElementById("audio-preview").src = URL.createObjectURL(blobVocal);
                    document.getElementById("zone-envoi").style.display = "block";
                };

                mediaRecorder.start();
                debutEnregistrement = Date.now();
                isRecording = true;
                majInterfaceEnregistrement();
            } catch (err) {
                console.error(err);
                alert("Impossible d'accéder au micro. Autorisez le micro dans le navigateur.");
            }
        }

        async function envoyerVocal() {
            if (!blobVocal || !currentItem) { return; }
            if (modeDemo || !vocauxDisponibles) {
                alert("L'envoi des vocaux n'est pas disponible : l'API ne répond pas.");
                return;
            }
            if (blobVocal.size > MAX_OCTETS_VOCAL) {
                alert("Le vocal dépasse 5 Mo : enregistrez un extrait plus court.");
                return;
            }

            const type = blobVocal.type || "";
            const extension = type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : type.includes("mpeg") ? "mp3" : "webm";
            const donnees = new FormData();
            donnees.append("fichier", blobVocal, "vocal." + extension);
            donnees.append("titre", "Lecture : " + currentItem.source);
            donnees.append("id_corpus", String(currentItem.id));
            donnees.append("duree_s", dureeVocal.toFixed(1));

            const bouton = document.getElementById("btn-envoyer");
            bouton.disabled = true;
            try {
                const r = await fetch("/api/v1/audios", { method: "POST", headers: entetes(), body: donnees });
                if (r.status === 401) { allerAuLogin(); return; }
                if (!r.ok) {
                    let erreur = null;
                    try { erreur = await r.json(); } catch (_) {}
                    alert("Envoi impossible : " + messageErreur(erreur, "code " + r.status));
                    return;
                }
                alert("Vocal envoyé. Il sera visible par les autres utilisateurs après validation par un administrateur.");
                blobVocal = null;
                document.getElementById("zone-envoi").style.display = "none";
                document.getElementById("audio-preview").removeAttribute("src");
                await chargerVocaux(currentItem.id);
            } catch (err) {
                console.error(err);
                alert("Envoi impossible : " + err.message);
            } finally {
                bouton.disabled = false;
            }
        }

        // ---------- Vocaux déjà enregistrés pour ce texte ----------
        async function chargerVocaux(idCorpus) {
            const zone = document.getElementById("vocaux-liste");
            if (modeDemo || !vocauxDisponibles) {
                zone.innerHTML = '<div class="text-muted small">Les lectures vocales ne sont pas disponibles pour le moment.</div>';
                return;
            }
            zone.innerHTML = '<div class="text-muted small"><div class="spinner-border spinner-border-sm me-2"></div>Chargement...</div>';
            try {
                const r = await fetch("/api/v1/audios?id_corpus=" + idCorpus, { headers: entetes() });
                if (r.status === 401) { allerAuLogin(); return; }
                if (!currentItem || currentItem.id !== idCorpus) { return; }
                if (!r.ok) {
                    zone.innerHTML = '<div class="text-danger small">Erreur de chargement (code ' + r.status + ").</div>";
                    return;
                }
                const liste = await r.json();
                if (!currentItem || currentItem.id !== idCorpus) { return; }
                if (liste.length === 0) {
                    zone.innerHTML = '<div class="text-muted small">Aucune lecture vocale pour ce texte. Soyez le premier à enregistrer la vôtre.</div>';
                    return;
                }
                zone.innerHTML = liste.map(a => {
                    const statut = STATUTS_VOCAL[a.statut] || ["bg-secondary", a.statut];
                    const auteur = a.auteur ? ' <span class="small text-muted">par ' + echapper(a.auteur) + "</span>" : "";
                    const motif = a.motif_rejet ? '<div class="small text-danger">Motif : ' + echapper(a.motif_rejet) + "</div>" : "";
                    let actions = '<button class="btn btn-sm btn-outline-primary rounded-pill me-1" onclick="ecouterVocal(' + a.id_audio + ')"><i class="bi bi-play-fill"></i> Écouter</button>';
                    if (peutValider && a.statut === "pending") {
                        actions += '<button class="btn btn-sm btn-success rounded-pill me-1" onclick="decider(' + a.id_audio + ', \'valider\')">Valider</button>';
                        actions += '<button class="btn btn-sm btn-outline-danger rounded-pill" onclick="decider(' + a.id_audio + ', \'rejeter\')">Rejeter</button>';
                    }
                    return '<div class="d-flex justify-content-between align-items-center border rounded-3 p-2 mb-2">' +
                        "<div>" +
                        '<span class="badge rounded-pill ' + statut[0] + '">' + statut[1] + "</span> " +
                        '<span class="small fw-semibold">' + echapper(a.titre || "Sans titre") + "</span>" + auteur + motif +
                        "</div><div>" + actions + "</div></div>";
                }).join("");
            } catch (err) {
                console.error(err);
                zone.innerHTML = '<div class="text-danger small">Impossible de charger les vocaux.</div>';
            }
        }

        async function ecouterVocal(id) {
            const r = await fetch("/api/v1/audios/" + id + "/fichier", { headers: entetes() });
            if (r.status === 401) { allerAuLogin(); return; }
            if (!r.ok) { alert("Lecture impossible (code " + r.status + ")"); return; }
            const blob = await r.blob();
            window.speechSynthesis.cancel();
            if (lecteurVocal) { lecteurVocal.pause(); }
            lecteurVocal = new Audio(URL.createObjectURL(blob));
            lecteurVocal.play();
        }

        async function decider(id, action) {
            const options = { method: "POST", headers: Object.assign({}, entetes()) };
            if (action === "rejeter") {
                const motif = prompt("Motif du rejet (3 caractères minimum) :");
                if (!motif) { return; }
                options.headers["Content-Type"] = "application/json";
                options.body = JSON.stringify({ motif: motif });
            }
            const r = await fetch("/api/v1/audios/" + id + "/" + action, options);
            if (r.status === 401) { allerAuLogin(); return; }
            if (!r.ok) {
                let erreur = null;
                try { erreur = await r.json(); } catch (_) {}
                alert("Action impossible : " + messageErreur(erreur, "code " + r.status));
            }
            if (currentItem) { await chargerVocaux(currentItem.id); }
        }

        // ---------- Ajout d'un texte ----------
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

            if (!title || !content) { alert("Titre et texte obligatoires"); return; }
            if (content.length < MIN_CONTENT_LENGTH) {
                alert("Le texte doit contenir au moins " + MIN_CONTENT_LENGTH + " caractères (actuellement " + content.length + ").");
                return;
            }
            if (Number.isNaN(idSource)) { alert("Veuillez choisir une source."); return; }

            try {
                if (!localStorage.getItem("access_token")) { allerAuLogin(); return; }
                const response = await fetch("/api/v1/archives", {
                    method: "POST",
                    headers: Object.assign({ "Content-Type": "application/json" }, entetes()),
                    body: JSON.stringify({ id_source: idSource, title: title, content: content, genre: genre })
                });

                if (!response.ok) {
                    if (response.status === 401) { allerAuLogin(); return; }
                    let message = "Erreur " + response.status;
                    try {
                        const errData = await response.json();
                        if (Array.isArray(errData.detail)) {
                            message = errData.detail.map(d => {
                                const champ = Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "";
                                return (champ ? champ + " : " : "") + d.msg;
                            }).join(" | ");
                        } else if (errData.detail) {
                            message = typeof errData.detail === "string" ? errData.detail : (errData.detail.message || message);
                        }
                    } catch (_) {}
                    throw new Error(message);
                }

                alert("Texte enregistré dans la base de données !");
                document.getElementById("form-add-text").reset();
                majCompteur();
                bootstrap.Modal.getInstance(document.getElementById("addTextModal")).hide();
                chargerCorpus();
            } catch (e) {
                console.error(e);
                alert("Impossible d'enregistrer : " + e.message);
            }
        }

        if (typeof speechSynthesis !== "undefined") {
            speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices();
        }

        document.addEventListener("DOMContentLoaded", () => {
            document.getElementById("textDetailModal").addEventListener("hidden.bs.modal", nettoyerModal);
            chargerCorpus();
        });
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content)
