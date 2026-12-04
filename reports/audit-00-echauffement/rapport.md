# Rapport d'audit - `audit-00-echauffement`

- Date : 2026-12-04
- Fichiers analysés : 9
- Axes : Accessibilité, Sécurité, Green IT
- Méthode : règles statiques + agent OpenCode (ollama/qwen3.5:4b, 3 appel(s) modèle)
- Total : **14** mauvaise(s) pratique(s)

## Synthèse

| Axe | Critique | Majeure | Mineure | Total |
|---|---:|---:|---:|---:|
| Accessibilité | 0 | 5 | 1 | 6 |
| Sécurité | 0 | 1 | 1 | 2 |
| Green IT | 0 | 1 | 5 | 6 |

## Accessibilité (6)

### [MAJEURE] Balise <html> sans attribut lang

- Fichier : `index.html:2`
- Piste de correction : Ajouter lang="fr" (ou la langue réelle) sur <html>.
- Détecté par : statique

### [MAJEURE] Image sans attribut alt

- Fichier : `index.html:13`
- Extrait : `<img src="img/logo.png" class="logo">`
- Piste de correction : Ajouter un alt descriptif (ou alt="" si purement décorative).
- Détecté par : statique

### [MAJEURE] Élément non interactif cliquable, inutilisable au clavier

- Fichier : `index.html:40`
- Extrait : `<div class="bouton" onclick="ouvrirCommande()">Commander</div>`
- Piste de correction : Utiliser <button>/<a>, ou ajouter role, tabindex="0" et gestion des touches.
- Détecté par : statique

### [MAJEURE] Champ de formulaire sans label associé

- Fichier : `index.html:49`
- Extrait : `<input type="email" name="email" placeholder="Votre e-mail">`
- Piste de correction : Associer un <label for="id"> ou ajouter aria-label.
- Détecté par : statique

### [MAJEURE] Indicateur de focus supprimé (outline)

- Fichier : `style.css:64`
- Extrait : `outline: none;`
- Piste de correction : Fournir un style :focus-visible visible et contrasté.
- Détecté par : statique

### [MINEURE] Saut de niveau de titre (h1 -> h4)

- Fichier : `index.html:24`
- Piste de correction : Respecter une hiérarchie continue des titres.
- Détecté par : statique


## Sécurité (2)

### [MAJEURE] Insertion HTML non échappée (risque XSS)

- Fichier : `script.js:13`
- Extrait : `document.getElementById("message-accueil").innerHTML =`
- Piste de correction : Utiliser textContent ou assainir (DOMPurify).
- Détecté par : statique

### [MINEURE] Script tiers sans Subresource Integrity

- Fichier : `index.html:9`
- Extrait : `<script src="https://code.jquery.com/jquery-3.7.1.js"></script>`
- Piste de correction : Ajouter integrity + crossorigin, ou héberger le script.
- Détecté par : statique


## Green IT (6)

### [MAJEURE] Asset trop lourd (3920 Ko)

- Fichier : `img/devanture.png`
- Piste de correction : Compresser/redimensionner (WebP/AVIF, WOFF2, vidéo optimisée) et charger en lazy.
- Détecté par : statique

### [MINEURE] Asset trop lourd (775 Ko)

- Fichier : `img/logo.png`
- Piste de correction : Compresser/redimensionner (WebP/AVIF, WOFF2, vidéo optimisée) et charger en lazy.
- Détecté par : statique

### [MINEURE] Police tierce chargée depuis Google Fonts

- Fichier : `index.html:7`
- Extrait : `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@100..900&family=Lobster&family=Roboto:wght@100;3`
- Piste de correction : Héberger localement un sous-ensemble WOFF2 ou utiliser les polices système.
- Détecté par : statique

### [MINEURE] Script tiers chargé depuis un CDN externe

- Fichier : `index.html:9`
- Extrait : `<script src="https://code.jquery.com/jquery-3.7.1.js"></script>`
- Piste de correction : Supprimer ou embarquer uniquement le code utilisé.
- Détecté par : statique

### [MINEURE] jQuery embarqué (bibliothèque lourde pour quelques fonctions)

- Fichier : `index.html:9`
- Extrait : `<script src="https://code.jquery.com/jquery-3.7.1.js"></script>`
- Piste de correction : Remplacer par du JavaScript natif.
- Détecté par : statique

### [MINEURE] Traitement périodique (polling) potentiellement coûteux

- Fichier : `script.js:59`
- Extrait : `setInterval(rafraichirStatut, 1000);`
- Piste de correction : Vérifier la nécessité ; préférer événements/WebSocket ou allonger l'intervalle.
- Détecté par : statique

