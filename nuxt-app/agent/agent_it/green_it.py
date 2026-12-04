"""Axe 3 - GREEN IT : assets lourds, dépendances obèses, ressources tierces, requêtes/boucles coûteuses."""
import json

import core

KEY = "green"
LABEL = "Green IT"
HINTS = ("assets trop lourds, dépendances inutiles, requêtes réseau inutiles ou répétées, "
         "boucles coûteuses, polices et scripts tiers superflus")
EXCLUDE = ("TOUTE la sécurité (injections, secrets, mots de passe, hachage, jetons, CVE, sérialisation) : "
           "c'est un autre axe ; ne propose jamais d'affaiblir la cryptographie ; ne propose pas de "
           "supprimer une fonctionnalité métier (envoi de mail, authentification)")

RULES = core.rules([
    (r"fonts\.googleapis\.com", "mineure", "Police tierce chargée depuis Google Fonts",
     "Héberger localement un sous-ensemble WOFF2 ou utiliser les polices système.",
     core.HTML_EXT | {".css"}),
    (r"<script\b[^>]*\bsrc\s*=\s*[\"']https?://[^>]*>", "mineure", "Script tiers chargé depuis un CDN externe",
     "Supprimer ou embarquer uniquement le code utilisé.", core.HTML_EXT),
    (r"jquery[^\"'\s]*\.js", "mineure", "jQuery embarqué (bibliothèque lourde pour quelques fonctions)",
     "Remplacer par du JavaScript natif.", core.HTML_EXT),
    (r"SELECT\s+\*", "mineure", "SELECT * (données superflues transférées)",
     "Sélectionner uniquement les colonnes nécessaires.", {".js", ".mjs", ".ts", ".py", ".sql"}),
    (r"\bsetInterval\s*\(", "mineure", "Traitement périodique (polling) potentiellement coûteux",
     "Vérifier la nécessité ; préférer événements/WebSocket ou allonger l'intervalle.",
     {".js", ".mjs", ".ts", ".html", ".ejs"}),
    (r"limit\s*:\s*[\"']\d{2,}\s*mb[\"']", "mineure", "Taille maximale des requêtes excessive",
     "Réduire la limite (ex. 100kb–1mb) au strict besoin de l'API.", {".js", ".mjs", ".ts"}),
])

HEAVY_DEPS = {"moment": "Remplacer par Intl/date-fns ou dayjs",
              "lodash": "Importer les fonctions unitaires ou utiliser le JS natif",
              "jquery": "Remplacer par du JS natif", "underscore": "Utiliser le JS natif"}


def applies(rel):
    return rel.suffix.lower() in core.HTML_EXT | {".css", ".js", ".mjs", ".ts", ".sql"} \
        or rel.name in ("Dockerfile", "package.json")


def scan_repo(repo, tracked):
    out = []
    top_dirs = {p.parts[0] for p in tracked if len(p.parts) > 1}
    for d in ("dist", "build", "node_modules"):
        if d in top_dirs:
            out.append(core.F(KEY, "majeure", f"Dossier généré « {d}/ » versionné dans le dépôt", d + "/", None,
                              f"Ajouter {d}/ au .gitignore et le retirer de l'index (git rm -r --cached)."))
    for rel in tracked:
        if rel.suffix.lower() not in core.ASSET_EXT or any(p in core.SKIP_DIRS for p in rel.parts[:-1]):
            continue
        try:
            size = (repo / rel).stat().st_size
        except OSError:
            continue
        if size > 200_000:
            sev = "majeure" if size > 800_000 else "mineure"
            out.append(core.F(KEY, sev, f"Asset trop lourd ({size // 1024} Ko)", rel, None,
                              "Compresser/redimensionner (WebP/AVIF, WOFF2, vidéo optimisée) et charger en lazy."))
    return out


def scan_file(rel, text):
    out = []
    if rel.name == "package.json":
        try:
            pkg = json.loads(text)
        except Exception:
            return out
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        for d, fix in HEAVY_DEPS.items():
            if d in deps:
                out.append(core.F(KEY, "mineure", f"Dépendance lourde « {d} »", rel, core.json_line(text, d), fix))
    return out