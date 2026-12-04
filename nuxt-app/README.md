# Auditify

Application Nuxt pour auditer un dépôt GitHub public ou un dossier local, suivre les constats et comparer les audits d’un même projet.

## Prérequis

- Node.js et pnpm
- Python 3.10 à 3.12 pour EcoIndex Scraper
- Git installé et accessible dans le `PATH` pour cloner les dépôts GitHub
- OpenCode accessible dans le `PATH` et le fournisseur/modèle configuré dans `agent/opencode.json` pour l’analyse IA

## Installation

```sh
pnpm install
python3.12 -m pip install -r agent/requirements.txt
python3.12 -m camoufox fetch
```

Le navigateur Camoufox est utilisé par EcoIndex Scraper. La mesure EcoIndex reste facultative : elle est lancée uniquement si une URL HTTPS de site est renseignée dans le formulaire d’audit.

## Développement

```sh
PYTHON_BIN=python3.12 pnpm dev
```

Les rapports et journaux sont stockés sous `.data/runs/projects/<projet>/<audit>/`. Les sources envoyées par upload ou clonées depuis GitHub sont supprimées à la fin de l’analyse.

Le processus d’audit utilise l’interpréteur défini par `PYTHON_BIN`. EcoIndex Scraper n’est pas compatible avec Python 3.13 ou supérieur : le paquet et Camoufox doivent être installés avec le même Python 3.10–3.12. Si `ecoindex` est introuvable, relancez les commandes d’installation ci-dessus puis démarrez Nuxt avec `PYTHON_BIN=python3.12`.

Les dépôts GitHub doivent être publics et utiliser une URL HTTPS au format `https://github.com/proprietaire/depot`. Les dossiers uploadés sont limités à 30 Mo et 3 000 fichiers.

Le nom de projet sert à regrouper les imports GitHub et dossier local. Gardez le même nom lors des deux imports. Sur un constat, l’assistant IA peut générer une analyse et un patch à partir des informations conservées dans le rapport; il ne modifie aucun fichier automatiquement.
