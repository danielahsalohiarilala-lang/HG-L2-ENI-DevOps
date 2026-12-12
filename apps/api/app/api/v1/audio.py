"""Vocaux : dépôt par un utilisateur, validation par un administrateur, écoute.

À placer dans apps/api/app/api/v1/audio.py.

Règles :
- tout utilisateur connecté peut déposer un vocal : il est créé en statut « pending » ;
- un vocal « pending » ou « rejected » n'est visible que par son auteur et par les administrateurs ;
- un vocal « validated » est visible par tous les utilisateurs de la même organisation ;
- seul un administrateur (rôles de ROLES_VALIDEURS) peut valider ou rejeter (une seule décision par vocal).
"""
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.api.deps import error, get_current_user, role_of
from app.db.session import get_session
from app.models import Corpus, User
from app.models.audio import AudioVocal

router = APIRouter(prefix="/audios", tags=["audio"])
page_router = APIRouter()  # page web /audios (hors du préfixe /api/v1)

MAX_OCTETS = 5 * 1024 * 1024  # 5 Mo
# Rôles autorisés à valider/rejeter (et qui voient tous les vocaux). Ajoutez "reviewer" pour
# autoriser aussi les relecteurs.
ROLES_VALIDEURS = ("admin",)


class AudioOut(BaseModel):
    id_audio: int
    titre: str | None
    mime_type: str
    size_bytes: int
    duration_s: float | None
    statut: str
    motif_rejet: str | None
    created_at: datetime
    decided_at: datetime | None
    id_user: int
    auteur: str | None = None  # e-mail de l'auteur, renseigné pour les administrateurs seulement
    id_corpus: int | None


class Rejet(BaseModel):
    motif: str = Field(min_length=3, max_length=255)


def _est_moderateur(user: User) -> bool:
    return str(role_of(user)).lower() in ROLES_VALIDEURS


def _sortie(audio: AudioVocal, auteur: str | None = None) -> AudioOut:
    duree = float(audio.duration_s) if isinstance(audio.duration_s, (Decimal, float, int)) else None
    return AudioOut(
        id_audio=audio.id_audio, titre=audio.titre, mime_type=audio.mime_type,
        size_bytes=audio.size_bytes, duration_s=duree, statut=audio.statut,
        motif_rejet=audio.motif_rejet, created_at=audio.created_at, decided_at=audio.decided_at,
        id_user=audio.id_user, auteur=auteur, id_corpus=audio.id_corpus,
    )


def _peut_voir(audio: AudioVocal, user: User) -> bool:
    return audio.statut == "validated" or audio.id_user == user.id_user or _est_moderateur(user)


async def _charger(session: AsyncSession, id_audio: int, user: User, avec_contenu: bool = False):
    requete = select(AudioVocal).where(AudioVocal.id_audio == id_audio, AudioVocal.id_org == user.id_org)
    if avec_contenu:
        requete = requete.options(undefer(AudioVocal.contenu))
    return (await session.execute(requete)).scalar_one_or_none()


@router.post("", response_model=AudioOut, status_code=201,
             summary="Déposer un vocal (il reste en attente de validation)")
async def deposer(
    fichier: UploadFile = File(...),
    titre: str | None = Form(None),
    duree_s: float | None = Form(None),
    id_corpus: int | None = Form(None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    mime = (fichier.content_type or "").lower().strip()
    if not mime.startswith("audio/"):
        raise error(415, "UNSUPPORTED_MEDIA_TYPE", "Le fichier doit être un enregistrement audio")
    contenu = await fichier.read(MAX_OCTETS + 1)
    if not contenu:
        raise error(400, "EMPTY_FILE", "Le fichier audio est vide")
    if len(contenu) > MAX_OCTETS:
        raise error(413, "FILE_TOO_LARGE", "Le vocal dépasse 5 Mo")

    if id_corpus is not None:
        existe = (await session.execute(select(Corpus.id_corpus).where(Corpus.id_corpus == id_corpus))).first()
        if existe is None:
            raise error(404, "CORPUS_NOT_FOUND", "Texte du corpus introuvable")

    audio = AudioVocal(
        titre=(titre or "").strip()[:255] or None,
        mime_type=mime[:100],
        size_bytes=len(contenu),
        duration_s=Decimal(f"{duree_s:.2f}") if duree_s is not None and 0 <= duree_s < 100000 else None,
        contenu=contenu,
        statut="pending",
        id_user=user.id_user,
        id_org=user.id_org,
        id_corpus=id_corpus,
    )
    session.add(audio)
    await session.commit()
    await session.refresh(audio)
    return _sortie(audio)


@router.get("", response_model=list[AudioOut], summary="Lister les vocaux visibles par l'utilisateur")
async def lister(
    statut: str | None = Query(None, pattern="^(pending|validated|rejected)$"),
    id_corpus: int | None = Query(None, description="Ne garder que les vocaux d'un texte du corpus"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    requete = (
        select(AudioVocal, User.email)
        .join(User, User.id_user == AudioVocal.id_user)
        .where(AudioVocal.id_org == user.id_org)
        .order_by(AudioVocal.created_at.desc(), AudioVocal.id_audio.desc())
    )
    admin = _est_moderateur(user)
    if not admin:
        requete = requete.where(or_(AudioVocal.statut == "validated", AudioVocal.id_user == user.id_user))
    if statut:
        requete = requete.where(AudioVocal.statut == statut)
    if id_corpus is not None:
        requete = requete.where(AudioVocal.id_corpus == id_corpus)
    lignes = (await session.execute(requete)).all()
    return [_sortie(audio, email if admin else None) for audio, email in lignes]


@router.get("/droits", summary="Droits de l'utilisateur sur les vocaux")
async def droits(user: User = Depends(get_current_user)):
    return {"peut_valider": _est_moderateur(user)}


@router.get("/{id_audio}/fichier", summary="Télécharger le contenu audio")
async def fichier_audio(
    id_audio: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    audio = await _charger(session, id_audio, user, avec_contenu=True)
    # 404 aussi pour un vocal non visible : on ne révèle pas son existence
    if audio is None or not _peut_voir(audio, user):
        raise error(404, "NOT_FOUND", "Vocal introuvable")
    return Response(
        content=audio.contenu,
        media_type=audio.mime_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


async def _decider(session: AsyncSession, user: User, id_audio: int, statut: str, motif: str | None) -> AudioOut:
    if not _est_moderateur(user):
        raise error(403, "FORBIDDEN", "Réservé aux administrateurs")
    audio = await _charger(session, id_audio, user)
    if audio is None:
        raise error(404, "NOT_FOUND", "Vocal introuvable")
    if audio.statut != "pending":
        raise error(409, "ALREADY_DECIDED", "Ce vocal a déjà fait l'objet d'une décision")
    audio.statut = statut
    audio.motif_rejet = motif
    audio.id_valideur = user.id_user
    audio.decided_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await session.commit()
    return _sortie(audio)


@router.post("/{id_audio}/valider", response_model=AudioOut, summary="Valider un vocal (administrateur)")
async def valider(id_audio: int, user: User = Depends(get_current_user),
                  session: AsyncSession = Depends(get_session)):
    return await _decider(session, user, id_audio, "validated", None)


@router.post("/{id_audio}/rejeter", response_model=AudioOut, summary="Rejeter un vocal (administrateur)")
async def rejeter(id_audio: int, body: Rejet, user: User = Depends(get_current_user),
                  session: AsyncSession = Depends(get_session)):
    return await _decider(session, user, id_audio, "rejected", body.motif.strip())


PAGE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Vocaux - Tantara SaaS</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/bootstrap-icons.css">
    <style>
        body { background-color: #f8fafc; }
        .navbar-custom { background: linear-gradient(90deg, #312e81 0%, #4c1d95 100%); }
        .carte { background: white; border-radius: 1rem; box-shadow: 0 4px 15px rgba(0,0,0,0.05); }
    </style>
</head>
<body>
    <nav class="navbar navbar-dark navbar-custom shadow-sm py-3">
        <div class="container">
            <span class="navbar-brand fw-bold">Tantara<span class="text-warning">SaaS</span> / Vocaux</span>
            <div class="d-flex align-items-center gap-3">
                <span id="qui" class="text-white-50 small"></span>
                <a href="/dashboard" class="btn btn-outline-light btn-sm rounded-pill px-3">Corpus</a>
                <a href="/login" onclick="localStorage.removeItem('access_token')"
                   class="btn btn-outline-light btn-sm rounded-pill px-3">Déconnexion</a>
            </div>
        </div>
    </nav>

    <main class="container my-4">
        <div class="carte p-4 mb-4">
            <h5 class="fw-semibold mb-3"><i class="bi bi-mic-fill text-primary me-2"></i>Enregistrer un vocal</h5>
            <div class="row g-3 align-items-end">
                <div class="col-md-4">
                    <label class="form-label small fw-semibold">Titre</label>
                    <input id="titre" class="form-control" maxlength="255" placeholder="Ex : Hira gasy, extrait">
                </div>
                <div class="col-md-8 d-flex flex-wrap gap-2">
                    <button id="btn-rec" class="btn btn-danger rounded-pill" onclick="basculerEnregistrement()">
                        <i class="bi bi-record-circle me-1"></i> Enregistrer
                    </button>
                    <span id="chrono" class="align-self-center text-muted small"></span>
                    <audio id="apercu" controls class="d-none"></audio>
                </div>
                <div class="col-md-8">
                    <label class="form-label small fw-semibold">Ou choisir un fichier audio (5 Mo maximum)</label>
                    <input id="fichier" type="file" accept="audio/*" class="form-control">
                </div>
                <div class="col-md-4 text-end">
                    <button id="btn-envoyer" class="btn btn-primary rounded-pill px-4" onclick="envoyer()">
                        Envoyer pour validation
                    </button>
                </div>
            </div>
            <div class="form-text mt-2">Votre vocal restera visible uniquement par vous et par les administrateurs jusqu'à sa validation.</div>
        </div>

        <div class="carte">
            <div class="d-flex justify-content-between align-items-center p-4 border-bottom">
                <h5 class="mb-0 fw-semibold">Vocaux</h5>
                <div class="d-flex gap-2">
                    <select id="filtre" class="form-select form-select-sm" onchange="charger()">
                        <option value="">Tous</option>
                        <option value="pending">En attente</option>
                        <option value="validated">Validés</option>
                        <option value="rejected">Rejetés</option>
                    </select>
                    <button class="btn btn-sm btn-outline-primary rounded-pill" onclick="charger()">Actualiser</button>
                </div>
            </div>
            <div class="table-responsive">
                <table class="table table-hover align-middle mb-0">
                    <thead class="table-light">
                        <tr><th class="ps-4">Titre</th><th id="col-auteur" class="d-none">Auteur</th><th>Date</th><th>Statut</th><th class="pe-4 text-end">Actions</th></tr>
                    </thead>
                    <tbody id="liste"><tr><td colspan="5" class="text-center text-muted py-4">Chargement...</td></tr></tbody>
                </table>
            </div>
        </div>
    </main>

    <script>
        const token = localStorage.getItem("access_token");
        if (!token) { window.location.href = "/login"; }
        const ENTETES = { "Authorization": "Bearer " + token };
        const STATUTS = {
            pending: ["bg-warning text-dark", "En attente de validation"],
            validated: ["bg-success", "Validé"],
            rejected: ["bg-danger", "Rejeté"]
        };
        let estAdmin = false, enregistreur = null, morceaux = [], blobEnregistre = null;
        let debut = 0, minuteur = null, audioCourant = null;

        function echapper(texte) {
            return String(texte == null ? "" : texte)
                .replace(/&/g, "&amp;").replace(/</g, "&lt;")
                .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
        }

        function sortir() {
            localStorage.removeItem("access_token");
            window.location.href = "/login";
        }

        async function initialiser() {
            const r = await fetch("/api/v1/auth/me", { headers: ENTETES });
            if (r.status === 401) { sortir(); return; }
            const moi = await r.json();
            const d = await fetch("/api/v1/audios/droits", { headers: ENTETES });
            estAdmin = d.ok && (await d.json()).peut_valider === true;
            document.getElementById("qui").textContent = moi.email + " (" + moi.role + ")";
            if (estAdmin) { document.getElementById("col-auteur").classList.remove("d-none"); }
            await charger();
        }

        async function charger() {
            const corps = document.getElementById("liste");
            const filtre = document.getElementById("filtre").value;
            const r = await fetch("/api/v1/audios" + (filtre ? "?statut=" + filtre : ""), { headers: ENTETES });
            if (r.status === 401) { sortir(); return; }
            if (!r.ok) {
                corps.innerHTML = '<tr><td colspan="5" class="text-center text-danger py-4">Erreur ' + r.status + "</td></tr>";
                return;
            }
            const audios = await r.json();
            if (audios.length === 0) {
                corps.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-4">Aucun vocal</td></tr>';
                return;
            }
            corps.innerHTML = audios.map(a => {
                const [classe, libelle] = STATUTS[a.statut] || ["bg-secondary", a.statut];
                const motif = a.motif_rejet ? '<div class="small text-danger">' + echapper(a.motif_rejet) + "</div>" : "";
                let actions = '<button class="btn btn-sm btn-outline-primary rounded-pill me-1" onclick="ecouter(' + a.id_audio + ')">Écouter</button>';
                if (estAdmin && a.statut === "pending") {
                    actions += '<button class="btn btn-sm btn-success rounded-pill me-1" onclick="decider(' + a.id_audio + ', \'valider\')">Valider</button>';
                    actions += '<button class="btn btn-sm btn-outline-danger rounded-pill" onclick="decider(' + a.id_audio + ', \'rejeter\')">Rejeter</button>';
                }
                return "<tr>" +
                    '<td class="ps-4 fw-semibold">' + echapper(a.titre || "Sans titre") + "</td>" +
                    (estAdmin ? "<td>" + echapper(a.auteur) + "</td>" : "") +
                    '<td class="text-muted small">' + new Date(a.created_at + "Z").toLocaleString() + "</td>" +
                    '<td><span class="badge rounded-pill ' + classe + '">' + libelle + "</span>" + motif + "</td>" +
                    '<td class="pe-4 text-end">' + actions + "</td></tr>";
            }).join("");
        }

        async function ecouter(id) {
            const r = await fetch("/api/v1/audios/" + id + "/fichier", { headers: ENTETES });
            if (!r.ok) { alert("Lecture impossible (code " + r.status + ")"); return; }
            const blob = await r.blob();
            if (audioCourant) { audioCourant.pause(); }
            audioCourant = new Audio(URL.createObjectURL(blob));
            audioCourant.play();
        }

        async function decider(id, action) {
            const options = { method: "POST", headers: Object.assign({}, ENTETES) };
            if (action === "rejeter") {
                const motif = prompt("Motif du rejet (3 caractères minimum) :");
                if (!motif) { return; }
                options.headers["Content-Type"] = "application/json";
                options.body = JSON.stringify({ motif: motif });
            }
            const r = await fetch("/api/v1/audios/" + id + "/" + action, options);
            if (!r.ok) {
                let detail = "code " + r.status;
                try { const e = await r.json(); detail = (e.detail && e.detail.message) || detail; } catch (_) {}
                alert("Action impossible : " + detail);
            }
            await charger();
        }

        async function basculerEnregistrement() {
            const bouton = document.getElementById("btn-rec");
            if (enregistreur && enregistreur.state === "recording") {
                enregistreur.stop();
                return;
            }
            try {
                const flux = await navigator.mediaDevices.getUserMedia({ audio: true });
                morceaux = [];
                enregistreur = new MediaRecorder(flux);
                enregistreur.ondataavailable = e => { if (e.data.size > 0) { morceaux.push(e.data); } };
                enregistreur.onstop = () => {
                    flux.getTracks().forEach(p => p.stop());
                    clearInterval(minuteur);
                    blobEnregistre = new Blob(morceaux, { type: enregistreur.mimeType || "audio/webm" });
                    const apercu = document.getElementById("apercu");
                    apercu.src = URL.createObjectURL(blobEnregistre);
                    apercu.classList.remove("d-none");
                    bouton.innerHTML = '<i class="bi bi-record-circle me-1"></i> Réenregistrer';
                    bouton.classList.replace("btn-secondary", "btn-danger");
                };
                enregistreur.start();
                debut = Date.now();
                minuteur = setInterval(() => {
                    document.getElementById("chrono").textContent = Math.round((Date.now() - debut) / 1000) + " s";
                }, 500);
                bouton.innerHTML = '<i class="bi bi-stop-circle me-1"></i> Arrêter';
                bouton.classList.replace("btn-danger", "btn-secondary");
            } catch (e) {
                alert("Micro inaccessible : " + e.message);
            }
        }

        async function envoyer() {
            const choisi = document.getElementById("fichier").files[0];
            const source = choisi || blobEnregistre;
            if (!source) { alert("Enregistrez un vocal ou choisissez un fichier audio."); return; }
            if (source.size > 5 * 1024 * 1024) { alert("Le vocal dépasse 5 Mo."); return; }

            const type = source.type || "";
            const extension = type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : type.includes("mpeg") ? "mp3" : "webm";
            const donnees = new FormData();
            donnees.append("fichier", source, choisi ? choisi.name : "vocal." + extension);
            donnees.append("titre", document.getElementById("titre").value.trim());
            if (!choisi && debut) { donnees.append("duree_s", ((Date.now() - debut) / 1000).toFixed(1)); }

            const r = await fetch("/api/v1/audios", { method: "POST", headers: ENTETES, body: donnees });
            if (r.status === 401) { sortir(); return; }
            if (!r.ok) {
                let detail = "code " + r.status;
                try { const e = await r.json(); detail = (e.detail && e.detail.message) || detail; } catch (_) {}
                alert("Envoi impossible : " + detail);
                return;
            }
            alert("Vocal envoyé : il sera visible par les autres utilisateurs après validation par un administrateur.");
            document.getElementById("titre").value = "";
            document.getElementById("fichier").value = "";
            document.getElementById("apercu").classList.add("d-none");
            document.getElementById("chrono").textContent = "";
            blobEnregistre = null;
            await charger();
        }

        initialiser();
    </script>
</body>
</html>"""


@page_router.get("/audios", response_class=HTMLResponse, include_in_schema=False)
async def page_audios():
    return HTMLResponse(content=PAGE)