"""Gestion des comptes : lister, créer, changer l'email, changer le mot de passe, désactiver.

À placer dans apps/api/scripts/utilisateur.py. Depuis apps/api, avec DATABASE_URL défini
(et NEW_PASSWORD pour « creer » et « mdp ») :

    python -m scripts.utilisateur lister
    python -m scripts.utilisateur creer --email prenom.nom@gmail.com --role reviewer
    python -m scripts.utilisateur email --ancien willah@tantara.mg --nouveau vrai.email@gmail.com
    python -m scripts.utilisateur mdp --email vrai.email@gmail.com
    python -m scripts.utilisateur desactiver --email lecteur@tantara.mg

Rôles : admin, reviewer, reader.
Le mot de passe est lu dans la variable NEW_PASSWORD (jamais en argument de commande,
pour ne pas le laisser dans l'historique du terminal).
"""
import argparse
import asyncio
import os
import re
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Organisation, Role, User

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROLES = ("admin", "reviewer", "reader")


def email_valide(email: str) -> str:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        sys.exit(f"Adresse email invalide : {email}")
    return email


def mot_de_passe() -> str:
    pwd = os.environ.get("NEW_PASSWORD", "")
    if len(pwd) < 8:
        sys.exit("Définissez NEW_PASSWORD (8 caractères minimum).")
    return pwd


async def trouver(db, email: str) -> User | None:
    return (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()


async def lister(db) -> None:
    roles = {r.id_role: r.code for r in (await db.execute(select(Role))).scalars()}
    users = (await db.execute(select(User).order_by(User.id_user))).scalars().all()
    print(f"{'ID':>3}  {'Email':<38} {'Rôle':<9} Statut")
    for u in users:
        statut = "actif" if u.is_active else "INACTIF"
        print(f"{u.id_user:>3}  {u.email:<38} {roles.get(u.id_role, '?'):<9} {statut}")


async def creer(db, email: str, role: str) -> None:
    email = email_valide(email)
    pwd = mot_de_passe()
    if await trouver(db, email):
        sys.exit(f"Ce compte existe déjà : {email}")
    role_obj = (await db.execute(select(Role).where(Role.code == role))).scalar_one_or_none()
    if role_obj is None:
        sys.exit(f"Rôle introuvable : {role}")
    org = (await db.execute(select(Organisation).order_by(Organisation.id_org).limit(1))).scalar_one_or_none()
    if org is None:
        sys.exit("Aucune organisation : lancez d'abord scripts.seed")
    db.add(User(email=email, password_hash=hash_password(pwd),
                id_role=role_obj.id_role, id_org=org.id_org))
    await db.commit()
    print(f"Compte créé : {email} ({role})")


async def changer_email(db, ancien: str, nouveau: str) -> None:
    ancien, nouveau = ancien.strip().lower(), email_valide(nouveau)
    user = await trouver(db, ancien)
    if user is None:
        # les anciens comptes peuvent avoir une casse différente : essai sans normalisation
        user = await trouver(db, ancien.strip())
    if user is None:
        sys.exit(f"Compte introuvable : {ancien}")
    if await trouver(db, nouveau):
        sys.exit(f"Cette adresse est déjà utilisée : {nouveau}")
    user.email = nouveau
    await db.commit()
    print(f"Email modifié : {ancien} -> {nouveau}")


async def changer_mdp(db, email: str) -> None:
    email = email.strip().lower()
    pwd = mot_de_passe()
    user = await trouver(db, email)
    if user is None:
        sys.exit(f"Compte introuvable : {email}")
    user.password_hash = hash_password(pwd)
    await db.commit()
    print(f"Mot de passe mis à jour : {email}")


async def desactiver(db, email: str) -> None:
    email = email.strip().lower()
    user = await trouver(db, email)
    if user is None:
        sys.exit(f"Compte introuvable : {email}")
    user.is_active = False
    await db.commit()
    print(f"Compte désactivé : {email}")


async def main(args: argparse.Namespace) -> None:
    async with SessionLocal() as db:
        if args.action == "lister":
            await lister(db)
        elif args.action == "creer":
            await creer(db, args.email, args.role)
        elif args.action == "email":
            await changer_email(db, args.ancien, args.nouveau)
        elif args.action == "mdp":
            await changer_mdp(db, args.email)
        elif args.action == "desactiver":
            await desactiver(db, args.email)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gestion des comptes Tantara SaaS")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("lister")
    p = sub.add_parser("creer")
    p.add_argument("--email", required=True)
    p.add_argument("--role", choices=ROLES, default="reader")
    p = sub.add_parser("email")
    p.add_argument("--ancien", required=True)
    p.add_argument("--nouveau", required=True)
    p = sub.add_parser("mdp")
    p.add_argument("--email", required=True)
    p = sub.add_parser("desactiver")
    p.add_argument("--email", required=True)
    asyncio.run(main(parser.parse_args()))