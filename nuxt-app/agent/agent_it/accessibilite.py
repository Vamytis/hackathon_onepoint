"""Axe 1 - ACCESSIBILITÉ : images sans alt, labels, titres, clavier, focus, zoom, langue."""
import re

import core

KEY = "accessibilite"
LABEL = "Accessibilité"
HINTS = ("images sans alt, champs sans label, titres incohérents, contrastes, "
         "éléments inutilisables au clavier, langue de la page")

H = core.HTML_EXT
RULES = core.rules([
    (r"<(?:div|span|li|img|td)\b[^>]*\bonclick\s*=", "majeure",
     "Élément non interactif cliquable, inutilisable au clavier",
     "Utiliser <button>/<a>, ou ajouter role, tabindex=\"0\" et gestion des touches.", H),
    (r"\btabindex\s*=\s*[\"']?[1-9]", "mineure", "tabindex positif qui casse l'ordre de tabulation",
     "Utiliser tabindex=\"0\" ou -1 uniquement.", H),
    (r"outline\s*:\s*(?:none|0)\b", "majeure", "Indicateur de focus supprimé (outline)",
     "Fournir un style :focus-visible visible et contrasté.", H | {".css"}),
    (r"user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*1(?:\.0)?\b", "majeure", "Zoom utilisateur bloqué",
     "Retirer user-scalable=no / maximum-scale=1 de la balise viewport.", H),
    (r"<iframe\b(?![^>]*\btitle\s*=)[^>]*>", "mineure", "iframe sans title",
     "Ajouter un attribut title décrivant le contenu.", H),
    (r"<(?:video|audio)\b[^>]*\bautoplay\b", "mineure", "Média en lecture automatique",
     "Désactiver l'autoplay ou fournir un contrôle de pause.", H),
])


def applies(rel):
    """Fichiers soumis à l'agent OpenCode pour cet axe."""
    return rel.suffix.lower() in H | {".css"}


def scan_repo(repo, tracked):
    return []


def scan_file(rel, text):
    if rel.suffix.lower() not in H:
        return []
    return img_checks(rel, text) + charset_checks(rel, text) + html_checks(rel, text)

"""checker differents alt"""

IMG_TAG = re.compile(r"""<img\b(?:"[^"]*"|'[^']*'|[^'">])*>""", re.I)

def attr(tag, name):
    """Valeur d'un attribut, ou None s'il est absent."""
    m = re.search(rf"""(?<![-\w]){name}\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", tag, re.I)
    return next((g for g in m.groups() if g is not None), "") if m else None


def has_alternative(tag):
    if attr(tag, "alt") is not None:
        return True
    if any((attr(tag, a) or "").strip() for a in ("aria-label", "aria-labelledby", "title")):
        return True
    return (attr(tag, "aria-hidden") or "").lower() == "true" or \
        (attr(tag, "role") or "").lower() in {"presentation", "none"}


def parent_control(text, start, end):
    """(balise ouvrante, contenu) du <a> ou <button> qui entoure l'image, sinon None."""
    for name in ("a", "button"):
        opens = list(re.finditer(rf"<{name}(?=[\s>])[^>]*>", text[:start], re.I))
        if not opens or f"</{name}>" in text[opens[-1].end():start].lower():
            continue
        close = text.lower().find(f"</{name}>", end)
        if close != -1:
            inner = text[opens[-1].end():start] + text[end:close]
            return opens[-1].group(0), re.sub(r"<[^>]+>", " ", inner).strip()
    return None


def suggest_alt(tag, parent):
    src = attr(tag, "src") or ""
    stem = src.split("?")[0].rsplit("/", 1)[-1].rsplit(".", 1)[0]
    hints = " ".join([stem, attr(tag, "class") or "", attr(tag, "id") or ""])
    hints = re.sub(r"([a-z])([A-Z])", r"\1 \2", hints).lower()
    words = set(re.findall(r"[a-z]+", hints))

    if parent:
        opening, label = parent
        if label or (attr(opening, "aria-label") or "").strip():
            return 'Le lien/bouton a déjà un nom : mettre alt="".'
        href = attr(opening, "href")
        if "logo" in words and href in ("/", "index.html", "./", "/index.html"):
            return 'Logo menant à l\'accueil : alt="[Nom de l\'organisation] - Accueil".'
        cible = f" ({href})" if href else ""
        return f"Image seule dans un lien/bouton : alt décrivant la destination ou l'action{cible}."
    if "logo" in words:
        return ('Logo : alt="[Nom de l\'organisation]". '
                'Si ce nom est déjà écrit juste à côté : alt="".')
    if words & {"bg", "background", "deco", "decor", "separator", "divider", "wave", "spacer", "pattern"}:
        return 'Image probablement décorative : alt="".'
    if words & {"icon", "icone", "ico", "picto"}:
        return 'Icône : alt="" si un texte voisin dit la même chose, sinon alt="[sens de l\'icône]".'
    if words & {"graph", "graphique", "chart", "schema", "diagram", "diagramme"}:
        return "Graphique/schéma : alt court avec l'idée principale, et détail dans le texte ou un tableau."
    if words & {"avatar", "portrait", "profil", "profile"}:
        return 'Portrait : alt="[Nom de la personne]", ou alt="" si le nom est affiché à côté.'
    return (f"Source « {src or 'inconnue'} » non reconnue : regarder l'image. "
            'Informative : alt="[information transmise]" ; décorative : alt="".')


def img_checks(rel, text):
    out = []
    for m in IMG_TAG.finditer(text):
        tag = m.group(0)
        if has_alternative(tag):
            continue
        ln = core.line_of(text, m.start())
        parent = parent_control(text, m.start(), m.end())
        out.append(core.F(KEY, "majeure", "Image sans attribut alt", rel, ln,
                          suggest_alt(tag, parent), extrait=core.snippet(text, ln)))
    return out

def charset_checks(rel, text):
    # Neutralise les commentaires en conservant les numéros de ligne
    clean = re.sub(r"<!--.*?-->", lambda c: re.sub(r"[^\n]", " ", c.group(0)), text, flags=re.S)
    root = re.search(r"<html\b[^>]*>", clean, re.I)
    if not root:  # fragment ou composant : pas de charset attendu
        return []
    # Couvre <meta charset="utf-8"> et la forme http-equiv="Content-Type"
    meta = re.search(r"""<meta\b[^>]*?(?<![-\w])charset\s*=\s*["']?\s*([\w-]+)""", clean, re.I)
    if meta and meta.group(1).lower() == "utf-8":
        return []
    if meta:
        titre = f"Encodage déclaré différent d'UTF-8 ({meta.group(1)})"
        pos = meta.start()
    else:
        titre = "Déclaration <meta charset> absente"
        pos = root.start()
    return [core.F(KEY, "mineure", titre, rel, core.line_of(text, pos),
                   'Placer <meta charset="utf-8"> au début de <head> '
                   "et enregistrer le fichier en UTF-8.")]


def html_checks(rel, text):
    out = []
    m = re.search(r"<html\b[^>]*>", text, re.I)
    if m and not re.search(r"\blang\s*=", m.group(0), re.I):
        out.append(core.F(KEY, "majeure", "Balise <html> sans attribut lang", rel,
                          core.line_of(text, m.start()), "Ajouter lang=\"fr\" (ou la langue réelle) sur <html>."))
    labels_for = set(re.findall(r"<label\b[^>]*\bfor\s*=\s*[\"']([^\"']+)[\"']", text, re.I))
    for m in re.finditer(r"<(input|select|textarea)\b[^>]*>", text, re.I):
        tag = m.group(0)
        if re.search(r"type\s*=\s*[\"']?(hidden|submit|button|image|reset)", tag, re.I):
            continue
        if re.search(r"aria-label(?:ledby)?\s*=|\btitle\s*=", tag, re.I):
            continue
        idm = re.search(r"\bid\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if idm and idm.group(1) in labels_for:
            continue
        before = text[:m.start()].lower()
        if before.rfind("<label") > before.rfind("</label"):
            continue
        ln = core.line_of(text, m.start())
        out.append(core.F(KEY, "majeure", "Champ de formulaire sans label associé", rel, ln,
                          "Associer un <label for=\"id\"> ou ajouter aria-label.",
                          extrait=core.snippet(text, ln)))
    prev, h1s = 0, 0
    for m in re.finditer(r"<h([1-6])\b", text, re.I):
        lvl = int(m.group(1))
        ln = core.line_of(text, m.start())
        if lvl == 1:
            h1s += 1
            if h1s > 1:
                out.append(core.F(KEY, "mineure", "Plusieurs titres <h1> sur la page", rel, ln,
                                  "Garder un seul <h1> par page."))
        if prev and lvl > prev + 1:
            out.append(core.F(KEY, "mineure", f"Saut de niveau de titre (h{prev} -> h{lvl})", rel, ln,
                              "Respecter une hiérarchie continue des titres."))
        prev = lvl
    return out
