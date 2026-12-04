"""Axe 2 - SÉCURITÉ : secrets, injections, XSS, CORS, TLS, Docker, nginx, dépendances à risque."""
import json
import re

import core

KEY = "securite"
LABEL = "Sécurité"
HINTS = ("secrets commités, injections SQL/commande/XSS, entrées non validées, "
         "configuration trop permissive (CORS, headers, Docker), dépendances à risque")

JS = {".js", ".mjs", ".cjs", ".ts"}
RULES = core.rules([
    (r"\b(?:api[_-]?key|secret|token|passwd|password|private[_-]?key|jwt[_-]?secret)\b[\"']?"
     r"\s*[:=]\s*[\"'][^\"'\s]{6,}[\"']", "critique", "Secret ou mot de passe en dur dans le code",
     "Révoquer le secret, le déplacer en variable d'environnement et purger l'historique git.",
     core.CODE_EXT | core.CONF_EXT),
    (r"AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{30,}|"
     r"sk-[A-Za-z0-9]{20,}", "critique", "Clé d'API ou clé privée commitée",
     "Révoquer la clé immédiatement et utiliser un gestionnaire de secrets.",
     core.CODE_EXT | core.CONF_EXT | {".pem", ".key", ".txt", ".md"}),
    (r"\.(?:query|run|get|all|exec|prepare)\(\s*(?:`[^`]*\$\{|[\"'][^\"']*[\"']\s*\+)", "critique",
     "Requête SQL construite par concaténation (injection SQL)",
     "Utiliser des requêtes paramétrées (placeholders ?).", JS),
    (r"\b(?:exec|execSync|spawn|spawnSync)\(\s*(?:`[^`]*\$\{|[\"'][^\"']*[\"']\s*\+)", "critique",
     "Commande système construite avec des données non contrôlées (injection de commande)",
     "Utiliser execFile avec un tableau d'arguments et valider les entrées.", JS),
    (r"os\.system\(|subprocess\.[a-z_]+\([^)]*shell\s*=\s*True", "majeure",
     "Exécution de commande via le shell", "Passer une liste d'arguments sans shell=True.", {".py"}),
    (r"\beval\s*\(|new\s+Function\s*\(", "majeure", "Évaluation dynamique de code (eval / new Function)",
     "Supprimer eval ; parser les données explicitement.", core.CODE_EXT),
    (r"\.innerHTML\s*[+]?=|document\.write\(|dangerouslySetInnerHTML", "majeure",
     "Insertion HTML non échappée (risque XSS)", "Utiliser textContent ou assainir (DOMPurify).", core.CODE_EXT),
    (r"<%-", "majeure", "Sortie EJS non échappée (<%-) (risque XSS)",
     "Utiliser <%= %> qui échappe le HTML.", {".ejs"}),
    (r"\bcors\(\s*\)|origin\s*:\s*[\"']\*[\"']|Access-Control-Allow-Origin[\"']?\s*[:,]\s*[\"']\*",
     "majeure", "CORS ouvert à toutes les origines", "Restreindre à une liste blanche d'origines.",
     core.CODE_EXT | {".conf"}),
    (r"createHash\(\s*[\"'](?:md5|sha1)[\"']", "mineure", "Algorithme de hachage faible (MD5/SHA-1)",
     "Utiliser bcrypt/argon2 pour les mots de passe, SHA-256+ sinon.", JS),
    (r"express\.static\(\s*(?:[\"'](?:\.|\./)[\"']|__dirname\s*\))", "majeure",
     "Racine du projet servie statiquement (fuite de fichiers sources/secrets)",
     "Servir uniquement un dossier public/ dédié.", JS),
    (r"rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED", "majeure",
     "Vérification TLS désactivée", "Réactiver la vérification des certificats.",
     core.CODE_EXT | core.CONF_EXT),
    (r"<script\b(?![^>]*\bintegrity\s*=)[^>]*\bsrc\s*=\s*[\"']https?://[^>]*>", "mineure",
     "Script tiers sans Subresource Integrity", "Ajouter integrity + crossorigin, ou héberger le script.",
     core.HTML_EXT),
    (r"autoindex\s+on|server_tokens\s+on", "mineure", "Configuration nginx trop bavarde",
     "Désactiver autoindex et server_tokens.", {".conf"}),
])

ABANDONED_DEPS = {"request": "Déprécié : utiliser fetch/undici", "node-sass": "Déprécié : utiliser sass",
                  "bcrypt-nodejs": "Abandonné : utiliser bcrypt/argon2", "left-pad": "Inutile : String.padStart"}


def applies(rel):
    return rel.suffix.lower() in core.CODE_EXT | core.CONF_EXT or rel.name == "Dockerfile"


def scan_repo(repo, tracked):
    out = []
    for rel in tracked:
        n = rel.name
        if (n == ".env" or n.startswith(".env.")) and not n.endswith((".example", ".sample")):
            out.append(core.F(KEY, "critique", "Fichier d'environnement commité", rel, None,
                              "Retirer du dépôt, révoquer les secrets, ajouter au .gitignore."))
    return out


def scan_file(rel, text):
    out = []
    if rel.name == "Dockerfile":
        out += docker_checks(rel, text)
    if rel.suffix.lower() == ".conf" and re.search(r"\bserver\s*\{", text) and \
            not re.search(r"Content-Security-Policy|X-Frame-Options", text, re.I):
        out.append(core.F(KEY, "majeure", "nginx sans en-têtes de sécurité (CSP, X-Frame-Options...)", rel, None,
                          "Ajouter add_header Content-Security-Policy, X-Frame-Options, X-Content-Type-Options."))
    if rel.name == "package.json":
        out += package_checks(rel, text)
    return out


def docker_checks(rel, text):
    out = []
    if not re.search(r"^USER\s+(?!root)\S+", text, re.M):
        out.append(core.F(KEY, "majeure", "Conteneur exécuté en root (pas de USER)", rel, None,
                          "Ajouter une instruction USER non privilégiée (ex. node)."))
    for m in re.finditer(r"^FROM\s+(\S+)", text, re.M):
        img = m.group(1)
        if img.endswith(":latest") or (":" not in img and "@" not in img and img.lower() != "scratch"):
            out.append(core.F(KEY, "mineure", f"Image de base non épinglée ({img})", rel,
                              core.line_of(text, m.start()),
                              "Épingler une version précise (et préférer une variante -slim/alpine)."))
    return out


def package_checks(rel, text):
    out = []
    try:
        pkg = json.loads(text)
    except Exception:
        return out
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    for d, fix in ABANDONED_DEPS.items():
        if d in deps:
            out.append(core.F(KEY, "majeure", f"Dépendance abandonnée/dépréciée « {d} »", rel,
                              core.json_line(text, d), fix))
    if "express" in deps and "helmet" not in deps:
        out.append(core.F(KEY, "mineure", "Express sans helmet (en-têtes de sécurité HTTP)", rel,
                          core.json_line(text, "express"), "Installer et activer helmet()."))
    return out