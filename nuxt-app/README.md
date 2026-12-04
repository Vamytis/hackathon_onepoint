# Auditify

Application Nuxt pour auditer un dépôt GitHub public ou un dossier local, suivre les constats et comparer les audits d’un même projet.

## Prérequis

- Node.js et pnpm
- Git installé et accessible dans le `PATH` pour cloner les dépôts GitHub
- OpenCode accessible dans le `PATH` et le fournisseur/modèle configuré dans `agent/opencode.json` pour l’analyse IA

## Installation

```sh
pnpm install
```

## Développement

```sh
pnpm dev
```

Les rapports et journaux internes sont stockés sous `.data/runs/projects/<projet>/<audit>/`. Après chaque audit réussi, les fichiers Markdown et JSON sont aussi copiés dans `rapports/<projet>-<identifiant>/` à la racine de l’application Nuxt. Ce dossier est créé automatiquement. Les sources envoyées par upload ou clonées depuis GitHub sont supprimées à la fin de l’analyse.

Les dépôts GitHub doivent être publics et utiliser une URL HTTPS au format `https://github.com/proprietaire/depot`. Les dossiers uploadés sont limités à 30 Mo et 3 000 fichiers.

Le nom de projet sert à regrouper les imports GitHub et dossier local. Gardez le même nom lors des deux imports. Sur un constat, l’assistant IA peut analyser l’extrait et ses lignes de contexte puis proposer du code à copier; il ne modifie aucun fichier automatiquement.
