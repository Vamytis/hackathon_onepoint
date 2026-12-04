"""Axe 1 - ACCESSIBILITÉ : images sans alt, labels, titres, clavier, focus, zoom, langue."""
import re

import core

KEY = "accessibilite"
LABEL = "Accessibilité"
HINTS = ("images sans alt, champs sans label, titres incohérents, contrastes, "
         "éléments inutilisables au clavier, langue de la page, liens non explicites (« cliquez ici »), "
         "information portée par la couleur seule")
EXCLUDE = "sécurité (XSS, CSP, URL, secrets), performance, poids des images, dépendances"

H = core.HTML_EXT
RULES = core.rules([
    (r"<img\b(?![^>]*\balt\s*=)[^>]*>", "majeure", "Image sans attribut alt",
     "Ajouter un alt descriptif (ou alt=\"\" si purement décorative).", H),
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
    return html_checks(rel, text) if rel.suffix.lower() in H else []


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
