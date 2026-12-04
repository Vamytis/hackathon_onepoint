# Auditify

Auditify audite un dépôt de code sur trois axes : accessibilité, sécurité et Green IT. Pour chaque mauvaise pratique trouvée, il indique le fichier, la ligne, l'extrait de code concerné et une piste de correction. Le résultat est un rapport Markdown et JSON, consultable depuis un tableau de bord web.

La détection se fait en deux temps : des règles statiques d'abord, puis un agent IA piloté par OpenCode avec un modèle local (Ollama) qui relit le code morceau par morceau.

---

## Prérequis

| Outil | Version testée | Rôle |
|---|---|---|
| Node.js | 20+ | application Nuxt |
| pnpm | 10+ | gestionnaire de paquets |
| Python | 3.10+ | agent d'audit (aucune dépendance externe) |
| git | - | clonage des dépôts à auditer |
| [Ollama](https://ollama.com) | - | modèle local *(optionnel)* |

## Lancement

```bash
pnpm install      # première fois seulement
pnpm dev
```

Ouvrir ensuite **http://localhost:3000**.

Version de production :

```bash
pnpm build
pnpm preview
```

### Pour activer l'agent IA

```bash
ollama pull qwen3.5:4b   # modèle configuré dans agent/opencode.json
ollama serve             # si Ollama ne tourne pas déjà
```

## Utilisation

Depuis la page d'accueil :

1. Coller l'URL d'un dépôt GitHub public (`https://github.com/proprietaire/depot`) ou téléverser un dossier local
2. Donner un nom de projet. Tous les audits d'un même projet sont regroupés, même s'ils viennent de sources différentes.
3. Choisir les axes à auditer.
4. Dans les options avancées, choisir le modèle
5. Lancer l'audit.

Les choix du formulaire sont gardés dans le navigateur pour le prochain audit.

Une fois l'audit terminé, on peut :

- voir la synthèse par axe et les fichiers qui concentrent le plus de problèmes
- comparer avec un audit précédent du même projet : constats corrigés
- exporter l'audit en JSON, les constats affichés en CSV, ou télécharger le rapport Markdown.

### Propositions de correction

Pour un constat donné, l'IA renvoie une analyse, la ligne de l'extrait sur laquelle elle s'appuie, les étapes de correction, le code à reprendre et ce qu'il faut vérifier ensuite. Si la ligne citée ne correspond pas exactement à l'extrait, le code proposé n'est pas affiché : c'est souvent le signe que le modèle a inventé. Rien n'est jamais modifié automatiquement dans le projet audité.

### En ligne de commande

L'agent peut aussi tourner sans l'interface :

```bash
cd agent
python3 audit_agent.py ../../audit-02-api-node                # règles statiques + IA
python3 audit_agent.py https://github.com/org/repo --no-llm   # règles statiques seules
```

---

## Fonctionnement

L'audit suit trois étapes :

1. **Exploration** : le dépôt est cloné (ou lu depuis le dossier téléversé) et seuls les fichiers suivis par git sont gardés. `node_modules`, `dist`, les lockfiles et les fichiers minifiés sont ignorés.
2. **Détection** : chaque axe applique ses règles statiques, puis le code est découpé en petits morceaux envoyés un par un au modèle, avec une consigne limitée à un seul axe. Un modèle de 4 milliards de paramètres donne de bien meilleurs résultats sur des questions courtes que sur un fichier entier.
3. **Rapport** : les constats statiques et IA sont fusionnés (les doublons sur la même ligne sont retirés), triés par axe et par sévérité, puis écrits en Markdown et en JSON.

Organisation de l'agent :

- `agent/core.py` : exploration, découpage, appels à OpenCode, fusion et rendu du rapport ;
- `agent/agent_it/` : un fichier par axe (`accessibilite.py`, `security.py`, `green_it.py`) avec ses règles et ses consignes pour le modèle ;
- `agent/audit_agent.py` : point d'entrée ;
- `agent/suggest_fix.py` : génération des propositions de correction.

Quelques choix pour que l'audit ne plante pas en pleine démo :

- les réponses du modèle sont mises en cache (`agent/.audit_cache/`), donc relancer le même audit est immédiat ;
- après trois échecs de suite du modèle (timeout, mémoire insuffisante, modèle absent), l'agent se coupe et l'audit se termine avec les règles statiques ;
- l'agent Python est lancé sans shell, et le nom du modèle est vérifié avant d'être passé en argument.

---

## Stockage

- Les métadonnées, journaux et rapports de chaque audit sont rangés dans `.data/runs/projects/<projet>/<audit>/`.
- Après chaque audit réussi, le Markdown et le JSON sont aussi copiés dans `rapports/<projet>-<identifiant>/` à la racine.
- Les sources clonées ou téléversées sont supprimées à la fin de l'audit ; seuls les rapports et journaux restent.
- Les préférences du formulaire sont dans le `localStorage` du navigateur.

## API

| Route | Rôle |
|---|---|
| `GET /api/runs` | liste des audits |
| `POST /api/runs` | lance un audit (URL GitHub ou dossier téléversé) |
| `GET /api/runs/:id` | détail d'un audit : statut, journal, constats |
| `GET /api/runs/:id/export?format=json` ou `csv` | export de l'audit |
| `GET /api/runs/:id/markdown` | rapport Markdown |
| `POST /api/runs/:id/findings/:index/fix` | proposition de correction IA pour un constat |
