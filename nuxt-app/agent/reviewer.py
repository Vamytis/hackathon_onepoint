"""
Relecteur du rapport : contrôle qualité en deux temps.

1. Garde-fous déterministes (toujours actifs, même sans modèle) :
   - rejette les constats de l'agent posés sur une ligne vide / une accolade / un simple require ;
   - reclasse dans « Sécurité » ce qui relève de la sécurité mais a été rangé ailleurs ;
   - plafonne les « critique » hors sécurité ;
   - répare les corrections qui ne sont qu'une recopie des pistes du prompt ;
   - supprime les doublons (même axe, même fichier, même ligne ou ligne voisine).
2. Relecture IA en boucle : le modèle relit chaque constat de l'agent avec le code sous les yeux
   (garder / rejeter, axe, sévérité, correction). Les constats qu'il a modifiés sont renvoyés
   au tour suivant pour être revérifiés, jusqu'à stabilité ou nombre de tours maximum.
Enfin `quality_check` contrôle le rapport final et liste les défauts résiduels.
"""
import json
import re

import core

SEC = "securite"

# Vocabulaire qui signe un problème de sécurité (pour reclasser les constats mal rangés)
SECURITY_WORDS = re.compile(
    r"injection|\bxss\b|secret|mot de passe|password|credential|identifiant|\bcve\b|vuln|"
    r"hach|md5|sha-?1\b|\bjwt\b|jeton|token|\bcsp\b|\bcors\b|s[ée]riali|prototype pollution|"
    r"\brce\b|ex[ée]cution de code|authentif|cryptograph|chiffr", re.I)

# Verbes d'action : une correction utile commence par (ou contient) une action concrète
ACTION = re.compile(
    r"\b(utiliser|remplacer|ajouter|supprimer|retirer|passer|valider|[ée]chapper|restreindre|limiter|"
    r"r[ée]duire|[ée]pingler|d[ée]placer|r[ée]voquer|filtrer|s[ée]lectionner|activer|d[ée]sactiver|"
    r"associer|fournir|h[ée]berger|compresser|installer|exiger|regrouper|mettre|[ée]viter|configurer|"
    r"masquer|param[ée]trer|convertir|charger|importer|garder|respecter|forcer|d[ée]finir|copier|"
    r"optimiser|allonger|pr[ée]f[ée]rer|migrer|baliser|structurer|renseigner|nettoyer|journaliser|"
    r"lazy|redimensionner|mutualiser|mettre en cache|cacher)\b", re.I)

# Base de corrections fiables, utilisée quand la correction proposée par le modèle est inexploitable
FIX_KB = [
    (r"injection sql|requ[êe]te sql|\bsql\b.*concat", "Utiliser des requêtes paramétrées (placeholders ?) au lieu de concaténer les entrées."),
    (r"node-serialize|unserialize|d[ée]s[ée]riali", "Supprimer node-serialize : utiliser JSON.parse/JSON.stringify avec validation de schéma."),
    (r"secret|mot de passe|password|smtp|\bjwt\b|\bcl[ée]\b", "Supprimer la valeur par défaut codée en dur, exiger la variable d'environnement au démarrage et révoquer le secret exposé."),
    (r"\bxss\b|[ée]chapp", "Échapper le HTML des valeurs insérées dans le modèle (ou utiliser un moteur de templates qui échappe)."),
    (r"\bexec\b|child_process|injection de commande", "Utiliser execFile/spawn avec un tableau d'arguments et valider le nom de fichier (liste blanche)."),
    (r"md5|sha-?1|hachage", "Hacher les mots de passe avec bcrypt ou argon2."),
    (r"\blog|journal|console\.log", "Ne pas journaliser l'objet utilisateur complet : masquer mot de passe, e-mail et jetons."),
    (r"select \*", "Sélectionner uniquement les colonnes nécessaires."),
    (r"\bmoment", "Remplacer moment par Intl/Date natif, date-fns ou dayjs."),
    (r"lodash", "Supprimer lodash ou importer uniquement les fonctions utilisées."),
    (r"\balt\b|image sans", "Ajouter un attribut alt descriptif (alt=\"\" si décorative)."),
    (r"cliquez ici|\blien\b", "Rendre l'intitulé du lien explicite hors contexte (ex. « Suivre ou annuler ma réservation »)."),
]

TRIVIAL_LINE = re.compile(r"^[\s{}()\[\];,]*$|^<meta\s+charset|^<!doctype|^<\/?(html|head|body)>?$", re.I)
BARE_IMPORT = re.compile(
    r"^(?:(?:const|let|var)\s+[\w${}\s,:]+=\s*)?require\(\s*[\"'][^\"']+[\"']\s*\)(?:\.\w+\(\s*\))?;?$|"
    r"^import\s.+\sfrom\s+[\"'][^\"']+[\"'];?$|^import\s+[\"'][^\"']+[\"'];?$")
UNUSED = re.compile(r"non utilis|inutilis|jamais utilis|import inutile", re.I)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _is_agent(f) -> bool:
    return f["source"].startswith("agent")


def is_hint_echo(correction: str, hints: str) -> bool:
    """La correction n'est qu'un morceau recopié des pistes du prompt (ex. « CORS/Headers/Docker »)."""
    c = _norm(correction)
    return len(c) >= 4 and c in _norm(hints)


def actionable(correction: str) -> bool:
    return bool(correction) and len(correction) >= 12 and bool(ACTION.search(correction))


# Constat agent mineur purement spéculatif (« potentiellement », « à vérifier »...) : bruit
SPECULATIVE = re.compile(r"potentiel|[àa] v[ée]rifier|non valid[ée]|insuffis|au risque|risque de", re.I)
STOP = {"utilisation", "dépendance", "dependance", "avec", "sans", "dans", "pour", "non", "des", "une"}


def weakens_security(f) -> bool:
    """La correction proposée affaiblit la sécurité (ex. « randomBytes(16) au lieu de 32 »)."""
    c = f["correction"]
    m = re.search(r"(\d+)\D{0,40}?au lieu de\D{0,15}?(\d+)", c, re.I)
    if m and int(m.group(1)) < int(m.group(2)) and re.search(r"random|cl[ée]|jeton|token|bits?|octets|bytes|hach",
                                                           f"{c} {f['titre']}", re.I):
        return True
    return bool(re.search(r"(supprimer|d[ée]sactiver|retirer)\s+(l'|la |le )?(authentification|v[ée]rification|chiffrement|csrf)", c, re.I))


def _words(t):
    return {w for w in re.findall(r"[a-zà-ÿ0-9_-]{4,}", t.lower()) if w not in STOP}


def kb_fix(f):
    text = f["titre"].lower()
    for pat, fix in FIX_KB:
        if re.search(pat, text):
            return fix
    return None


# --------------------------------------------------------------------------- #
# 1. Garde-fous déterministes
# --------------------------------------------------------------------------- #
def guard(findings, axes, stats):
    """Nettoie la liste de constats. `axes` : modules d'axes actifs. Met à jour `stats`."""
    by_key = {ax.KEY: ax for ax in axes}
    out = []
    for f in findings:
        f = dict(f)
        if _is_agent(f):
            ext = f["extrait"].strip()
            if TRIVIAL_LINE.match(ext) or (BARE_IMPORT.match(ext) and not UNUSED.search(f["titre"])) \
                    or weakens_security(f) \
                    or (f["severite"] == "mineure" and SPECULATIVE.search(f["titre"])):
                stats["rejetes_garde_fou"] += 1
                continue
            # Mauvais axe : un problème de sécurité rangé en Green IT / Accessibilité
            if f["axe"] != SEC and SECURITY_WORDS.search(f"{f['titre']} {f['correction']}"):
                if SEC not in by_key:
                    stats["rejetes_garde_fou"] += 1
                    continue
                f["axe"] = SEC
                f["revue"] = "reclassé en Sécurité (garde-fou)"
                stats["reclasses"] += 1
            if f["axe"] != SEC and f["severite"] == "critique":
                f["severite"] = "majeure"
            ax = by_key.get(f["axe"])
            hints = ax.HINTS if ax else ""
            if is_hint_echo(f["correction"], hints) or not actionable(f["correction"]):
                fix = kb_fix(f)
                if fix:
                    f["correction"] = fix
                    stats["corrections_reecrites"] += 1
                else:
                    f["correction_a_revoir"] = True
        out.append(f)
    before = len(out)
    out = dedupe(out)
    stats["doublons_supprimes"] += before - len(out)
    return out


def dedupe(findings):
    """Statique d'abord (fiable), puis agent ; un constat agent est un doublon s'il tombe sur la même
    ligne (ou la ligne voisine) d'un constat déjà gardé du même axe."""
    ordered = [f for f in findings if not _is_agent(f)] + [f for f in findings if _is_agent(f)]
    kept, seen = [], set()
    for f in ordered:
        k = (f["axe"], f["fichier"], f["ligne"], _norm(f["titre"]))
        if k in seen:
            continue
        # même ligne qu'un constat statique d'un AUTRE axe, sur le même sujet (ex. node:latest)
        if _is_agent(f) and any(
                not _is_agent(g) and g["axe"] != f["axe"] and g["fichier"] == f["fichier"]
                and g["ligne"] == f["ligne"] and _words(g["titre"]) & _words(f["titre"]) for g in kept):
            continue
        if _is_agent(f) and any(
                g["axe"] == f["axe"] and g["fichier"] == f["fichier"] and
                (g["ligne"] == f["ligne"] or (g["ligne"] is not None and f["ligne"] is not None
                                              and abs(g["ligne"] - f["ligne"]) <= 1))
                for g in kept):
            continue
        seen.add(k)
        kept.append(f)
    return kept


# --------------------------------------------------------------------------- #
# 2. Relecture IA en boucle
# --------------------------------------------------------------------------- #
def _context(repo, rel, lines_wanted, radius=3):
    text = core.read_text(repo / rel)
    if text is None:
        return ""
    src = text.splitlines()
    keep = set()
    for ln in lines_wanted:
        if ln:
            keep.update(range(max(1, ln - radius), min(len(src), ln + radius) + 1))
    if not keep:  # constat sans ligne : début du fichier
        keep = set(range(1, min(len(src), 40) + 1))
    out, prev = [], 0
    for n in sorted(keep):
        if prev and n != prev + 1:
            out.append("...")
        out.append(f"{n}| {src[n - 1]}")
        prev = n
    return "\n".join(out)


def build_review_prompt(rel, context, items, axes):
    ax_desc = "\n".join(f"- {ax.KEY} : {ax.LABEL} ({ax.HINTS})" for ax in axes)
    lst = "\n".join(
        f'{i}. axe={f["axe"]} severite={f["severite"]} ligne={f["ligne"]} titre="{f["titre"]}" '
        f'correction="{f["correction"]}"' for i, f in items)
    return (
        "Tu es RELECTEUR d'un rapport d'audit de code. Un premier auditeur (petit modèle) a produit les "
        "constats ci-dessous ; beaucoup sont faux, en double, mal classés ou ont une correction absurde.\n"
        "N'utilise aucun outil et ne modifie aucun fichier.\n"
        f"Axes autorisés :\n{ax_desc}\n"
        "Le Green IT concerne la sobriété (poids, requêtes, calculs, dépendances lourdes) : JAMAIS la sécurité.\n"
        "Pour chaque constat, vérifie dans le code :\n"
        "- verdict \"rejeter\" si le problème n'est pas réellement visible dans le code, s'il s'agit "
        "seulement d'une ligne require/import, si c'est vague ou spéculatif, ou si la correction "
        "affaiblirait la sécurité (ex. raccourcir une clé, supprimer l'authentification) ;\n"
        "- sinon verdict \"garder\", en corrigeant l'axe et la sévérité si besoin "
        "(critique = exploitable/bloquant, majeure = impact réel, mineure = amélioration) ;\n"
        "- titre court et précis ; correction = action concrète commençant par un verbe à l'infinitif.\n"
        "Réponds UNIQUEMENT par un tableau JSON, un élément par constat : "
        '[{"id": <n>, "verdict": "garder|rejeter", "axe": "<axe>", "severite": "critique|majeure|mineure", '
        '"titre": "<court>", "correction": "<action>"}]\n'
        f"Fichier : {rel}\nCode :\n{context}\n\nConstats :\n{lst}\n"
    )


def parse_review(out: str):
    out = core.ANSI.sub("", out or "")
    m = re.search(r"\[.*\]", out, re.S)
    items = []
    if m:
        try:
            items = json.loads(m.group(0))
        except Exception:
            items = []
    if not items:
        for o in re.findall(r"\{[^{}]*\}", out, re.S):
            try:
                items.append(json.loads(o))
            except Exception:
                pass
    res = {}
    for it in items if isinstance(items, list) else []:
        if isinstance(it, dict):
            try:
                res[int(it.get("id"))] = it
            except (TypeError, ValueError):
                pass
    return res


def apply_verdict(f, v, axes, stats):
    """Applique la réponse du relecteur à un constat. Renvoie (constat|None, modifié?)."""
    if str(v.get("verdict", "")).lower().startswith("rejet"):
        stats["rejetes_relecture"] += 1
        return None, False
    keys = {ax.KEY for ax in axes}
    g, changed = dict(f), False
    axe = str(v.get("axe", "")).strip().lower()
    if axe in keys and axe != g["axe"]:
        g["axe"], changed = axe, True
        stats["reclasses"] += 1
    sev = str(v.get("severite", "")).strip().lower()
    if sev in core.SEVERITIES and sev != g["severite"]:
        g["severite"], changed = sev, True
    if g["axe"] != SEC and g["severite"] == "critique":
        g["severite"] = "majeure"
    titre = str(v.get("titre", "")).strip()
    if 4 <= len(titre) <= 140 and _norm(titre) != _norm(g["titre"]):
        g["titre"], changed = titre, True
    corr = str(v.get("correction", "")).strip()[:300]
    ax = next((a for a in axes if a.KEY == g["axe"]), None)
    if actionable(corr) and not is_hint_echo(corr, ax.HINTS if ax else "") and _norm(corr) != _norm(g["correction"]):
        g["correction"], changed = corr, True
        g.pop("correction_a_revoir", None)
        stats["corrections_reecrites"] += 1
    g["revue"] = "corrigé puis revérifié par relecture IA" if changed else "validé par relecture IA"
    return g, changed


def llm_review(findings, agent, repo, axes, max_rounds, stats, max_batch=8):
    """Boucle relecture -> correction -> re-relecture. Seuls les constats de l'agent sont relus
    (les règles statiques sont déterministes) ; un constat modifié est relu de nouveau au tour suivant."""
    static = [f for f in findings if not _is_agent(f)]
    pending = [f for f in findings if _is_agent(f)]
    final = []
    for rnd in range(1, max_rounds + 1):
        if not pending or not agent.enabled:
            break
        stats["tours_relecture"] = rnd
        print(f"[relecture] tour {rnd} : {len(pending)} constat(s) à relire")
        by_file = {}
        for f in pending:
            by_file.setdefault(f["fichier"], []).append(f)
        nxt = []
        for rel, fs in by_file.items():
            for b in range(0, len(fs), max_batch):
                batch = fs[b:b + max_batch]
                if not agent.enabled:
                    final += batch
                    continue
                ctx = _context(repo, rel, [f["ligne"] for f in batch])
                items = list(enumerate(batch, 1))
                out = agent.ask(build_review_prompt(rel, ctx, items, axes))
                verdicts = parse_review(out) if out else {}
                for i, f in items:
                    v = verdicts.get(i)
                    if v is None:  # pas de réponse exploitable : on garde tel quel
                        final.append(f)
                        continue
                    stats["relus"] += 1
                    g, changed = apply_verdict(f, v, axes, stats)
                    if g is None:
                        continue
                    (nxt if changed else final).append(g)
        pending = nxt
    final += pending  # encore modifiés au dernier tour : gardés, version corrigée
    return static + final


# --------------------------------------------------------------------------- #
# 3. Contrôle qualité du rapport final
# --------------------------------------------------------------------------- #
def quality_check(findings, axes):
    by_key = {ax.KEY: ax for ax in axes}
    issues = []
    seen = {}
    for f in findings:
        loc = f"{f['fichier']}:{f['ligne']}" if f["ligne"] else f["fichier"]
        if f["axe"] not in by_key:
            issues.append(f"Axe inconnu « {f['axe']} » : {loc}")
        if f["severite"] not in core.SEVERITIES:
            issues.append(f"Sévérité invalide : {loc}")
        if f["axe"] != SEC and f["severite"] == "critique":
            issues.append(f"Critique hors sécurité : {loc}")
        ax = by_key.get(f["axe"])
        if f.get("correction_a_revoir") or (ax and is_hint_echo(f["correction"], ax.HINTS)):
            issues.append(f"Correction peu exploitable : {loc} ({f['titre']})")
        # deux règles statiques distinctes sur une même ligne ne sont pas un doublon
        k = (f["axe"], f["fichier"], f["ligne"])
        if f["ligne"] is not None and k in seen and (_is_agent(f) or _is_agent(seen[k])):
            issues.append(f"Doublon possible : {loc} ({seen[k]['titre']} / {f['titre']})")
        seen.setdefault(k, f)
    return issues


def review(findings, axes, agent, repo, rounds):
    """Point d'entrée : garde-fous -> relecture IA (boucle) -> garde-fous -> contrôle qualité."""
    stats = {"bruts": len(findings), "rejetes_garde_fou": 0, "rejetes_relecture": 0, "reclasses": 0,
             "corrections_reecrites": 0, "doublons_supprimes": 0, "tours_relecture": 0, "relus": 0}
    out = guard(findings, axes, stats)
    if agent is not None and agent.enabled and rounds > 0:
        out = llm_review(out, agent, repo, axes, rounds, stats)
        out = guard(out, axes, stats)  # la relecture peut avoir créé des doublons (reclassement)
    order = [ax.KEY for ax in axes]
    out.sort(key=lambda f: (order.index(f["axe"]), core.SEVERITIES.index(f["severite"]),
                            f["fichier"], f["ligne"] or 0))
    stats["final"] = len(out)
    stats["problemes_residuels"] = quality_check(out, axes)
    return out, stats
