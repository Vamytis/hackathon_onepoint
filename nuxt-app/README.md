# Auditify

Auditify est un tableau de bord Nuxt pour analyser des projets web, suivre les constats et comparer les audits au fil du temps. L’interface est en français et s’adapte aux écrans mobiles et desktop.

## Fonctionnalités

### Lancer un audit

- Importer un dépôt GitHub public avec son URL HTTPS ou téléverser directement un dossier local.
- Choisir un nom de projet pour regrouper ses audits, même lorsque les sources d’import diffèrent.
- Sélectionner un ou plusieurs axes : **Accessibilité**, **Sécurité** et **Green IT**.
- Utiliser les règles statiques seules ou les compléter par l’analyse IA via OpenCode.
- Consulter l’état de l’audit et son journal d’exécution; l’avancement est actualisé automatiquement.
- Les paramètres du formulaire (source, dépôt, nom du projet, axes, modèle et mode statique) sont mémorisés dans le navigateur.

Limites d’import : **30 Mo et 3 000 fichiers** pour un dossier. Les dépôts GitHub doivent être publics et au format `https://github.com/proprietaire/depot`.

### Explorer les rapports

- Voir l’historique des audits, regroupé par projet, avec leur date, leur statut, leur modèle et le nombre de constats.
- Ouvrir un audit et consulter les constats avec leur sévérité, leur axe, leur fichier, leur ligne, leur extrait de code et leur piste de correction.
- Filtrer les constats par axe, sévérité, source (règles statiques ou IA), fichier ou texte recherché.
- Repérer les fichiers prioritaires et consulter une synthèse par axe.
- Comparer un audit avec un autre audit du même projet pour voir les constats corrigés, nouveaux ou persistants.

### Obtenir une aide IA et exporter

- Demander une proposition de correction IA pour chaque constat : analyse, preuve citée dans l’extrait, étapes de correction, code à copier et vérifications à effectuer.
- Le code proposé est masqué si la preuve citée ne correspond pas exactement à l’extrait disponible. Les suggestions ne modifient jamais automatiquement les fichiers du projet.
- Exporter les données d’un audit en **JSON** ou les constats affichés en **CSV**.
- Générer un rapport **Markdown** et un fichier **JSON** pour chaque audit réussi.

## Installation et lancement

### Prérequis

- Node.js et pnpm.
- Python 3.10 ou plus récent.
- Git dans le `PATH` pour cloner les dépôts GitHub.
- OpenCode installé et accessible dans le `PATH` pour les audits IA et les suggestions de correction.

La configuration OpenCode du dépôt est dans [`agent/opencode.json`](./agent/opencode.json). Elle utilise par défaut le modèle `ollama/qwen3.5:4b` via l’API locale Ollama à `http://127.0.0.1:11434/v1`. Assurez-vous que le fournisseur et le modèle choisis sont disponibles; vous pouvez sélectionner un autre modèle dans les options avancées.

```sh
pnpm install
pnpm dev
```

Pour compiler et prévisualiser la version de production :

```sh
pnpm build
pnpm preview
```

Pour lancer un audit sans appeler OpenCode, activez **Règles statiques seules, sans modèle IA** dans les options avancées.

## Stockage des données

- Les métadonnées, journaux et rapports internes sont stockés sous `.data/runs/projects/<projet>/<audit>/`.
- Après chaque audit réussi, les fichiers Markdown et JSON sont également copiés sous `rapports/<projet>-<identifiant>/` à la racine de l’application. Le dossier est créé automatiquement.
- Les sources téléversées ou clonées sont temporaires et supprimées après l’audit. Les rapports et journaux sont conservés.
- Les préférences du formulaire sont enregistrées dans le `localStorage` du navigateur; les fichiers du projet ne le sont pas.

## Configuration serveur

Les variables d’environnement suivantes sont facultatives :

| Variable | Valeur par défaut | Rôle |
| --- | --- | --- |
| `PYTHON_BIN` | `python3` | Commande ou chemin de l’interpréteur Python. |
| `AGENT_DIR` | `agent/` | Dossier contenant les scripts d’audit et la configuration OpenCode. |
| `DATA_DIR` | `.data/runs/` | Dossier de stockage des métadonnées, journaux et rapports internes. |

## API utilisée par l’interface

- `GET /api/runs` : liste des audits.
- `POST /api/runs` : lance un audit à partir d’un dépôt GitHub ou d’un dossier téléversé.
- `GET /api/runs/:id` : détail d’un audit, journal et constats.
- `GET /api/runs/:id/export?format=json` ou `?format=csv` : export d’un audit.
- `GET /api/runs/:id/markdown` : téléchargement du rapport Markdown.
- `POST /api/runs/:id/findings/:index/fix` : génération d’une proposition de correction IA.
