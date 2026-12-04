#!/usr/bin/env python3

"""
Socle commun de l'agent d'audit
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = "ollama/qwen3.5:4b"
REPORT_DIR = "audit-report"  # dossier créé DANS le dépôt testé
SEVERITIES = ["critique", "majeure", "mineure"]

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", "__pycache__", ".venv",
             "venv", "coverage", ".cache", REPORT_DIR}
HTML_EXT = {".html", ".htm", ".ejs", ".jsx", ".tsx", ".vue"}
CODE_EXT = {".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx", ".py", ".ejs", ".html", ".htm", ".vue"}
CONF_EXT = {".json", ".yml", ".yaml", ".conf", ".env", ".sql", ".toml"}
ASSET_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".mp4", ".mov", ".webm",
             ".woff", ".woff2", ".ttf", ".otf", ".mp3", ".wav", ".pdf", ".zip", ".ico"}
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


# --------------------------------------------------------------------------- #
# Outils partagés par les axes
# --------------------------------------------------------------------------- #
def rules(raw):
    """Compile une liste (regex, sévérité, titre, correction, extensions)."""
    return [(re.compile(p, re.I | re.S), s, t, c, e) for p, s, t, c, e in raw]


def F(axe, sev, titre, fichier, ligne, correction, source="statique", extrait=""):
    return {"axe": axe, "severite": sev, "titre": titre, "fichier": str(fichier).replace("\\", "/"),
            "ligne": ligne, "correction": correction, "source": source, "extrait": extrait}


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def snippet(text: str, line: int) -> str:
    lines = text.splitlines()
    return lines[line - 1].strip()[:140] if 0 < line <= len(lines) else ""


def json_line(text: str, key: str):
    m = re.search(r"[\"']" + re.escape(key) + r"[\"']\s*:", text)
    return line_of(text, m.start()) if m else None


# --------------------------------------------------------------------------- #
# 1. EXPLORER
# --------------------------------------------------------------------------- #
def prepare_repo(target: str) -> Path:
    if target.startswith(("http://", "https://", "git@")):
        name = target.rstrip("/").split("/")[-1].removesuffix(".git")
        dest = HERE / "work" / name
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "clone", "--depth", "1", target, str(dest)], check=True)
        return dest
    p = Path(target).resolve()
    if not p.is_dir():
        sys.exit(f"Dépôt introuvable : {p}")
    return p


def list_tracked(repo: Path):
    try:
        out = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True,
                             text=True, check=True).stdout.splitlines()
        if out:
            return [Path(x) for x in out]
    except Exception:
        pass
    files = []
    for root, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            files.append(Path(root, n).relative_to(repo))
    return files


def is_skipped(rel: Path) -> bool:
    return any(part in SKIP_DIRS for part in rel.parts[:-1]) or rel.name in LOCKFILES \
        or rel.name.endswith(".min.js") or rel.name.endswith(".map")


def read_text(path: Path):
    try:
        if path.stat().st_size > 2_000_000:
            return None
        return path.read_text(encoding="utf-8")
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# 2a. DETECTER - règles statiques (fournies par chaque axe)
# --------------------------------------------------------------------------- #
def static_scan(repo: Path, tracked, axes):
    findings = []
    for ax in axes:
        findings += ax.scan_repo(repo, tracked)
    for rel in tracked:
        if is_skipped(rel):
            continue
        text = read_text(repo / rel)
        if text is None:
            continue
        ext = rel.suffix.lower() or rel.name.lower()  # ".env" -> ".env"
        for ax in axes:
            for rx, sev, titre, corr, exts in ax.RULES:
                if ext not in exts:
                    continue
                for m in rx.finditer(text):
                    ln = line_of(text, m.start())
                    findings.append(F(ax.KEY, sev, titre, rel, ln, corr, extrait=snippet(text, ln)))
            findings += ax.scan_file(rel, text)
    return findings


# --------------------------------------------------------------------------- #
# 2b. DETECTER - agent OpenCode (une tâche courte à la fois)
# --------------------------------------------------------------------------- #
def chunks(text: str, max_chars=5000, max_lines=120):
    lines, cur, start, size = text.splitlines(), [], 1, 0
    for i, l in enumerate(lines, 1):
        if cur and (size + len(l) > max_chars or len(cur) >= max_lines):
            yield start, cur
            cur, start, size = [], i, 0
        cur.append(l)
        size += len(l) + 1
    if cur:
        yield start, cur


def build_prompt(ax, rel, start, lines):
    numbered = "\n".join(f"{start + i}| {l}" for i, l in enumerate(lines))
    return (
        f"Tu es un auditeur de code. Axe unique : {ax.LABEL}. Fichier : {rel}.\n"
        f"Pistes : {ax.HINTS}.\n"
        f"HORS SUJET pour cet axe (ne pas signaler) : {getattr(ax, 'EXCLUDE', 'les autres axes')}.\n"
        "N'utilise aucun outil, ne modifie aucun fichier : analyse uniquement le code ci-dessous.\n"
        "Ne signale que des problèmes concrets visibles dans ce code. Ne signale jamais une ligne "
        "require/import seule, une accolade, une ligne vide, ni une hypothèse non visible dans le code.\n"
        "Le champ correction est une action concrète commençant par un verbe à l'infinitif "
        "(ex. « Utiliser des requêtes paramétrées »), jamais une recopie des pistes ci-dessus.\n"
        "Sévérité : critique = exploitable ou bloquant, majeure = impact réel, mineure = amélioration.\n"
        "Réponds UNIQUEMENT par un tableau JSON (pas de texte autour), [] si rien. "
        'Élément : {"ligne": <numéro>, "titre": "<court>", "severite": "critique|majeure|mineure", '
        '"correction": "<action>"}.\n'
        f"Code :\n{numbered}\n"
    )


def parse_agent_output(out: str, lo: int, hi: int):
    out = ANSI.sub("", out)
    items = None
    m = re.search(r"\[.*\]", out, re.S)
    if m:
        try:
            items = json.loads(m.group(0))
        except Exception:
            items = None
    if items is None:
        items = []
        for o in re.findall(r"\{[^{}]*\}", out, re.S):
            try:
                items.append(json.loads(o))
            except Exception:
                pass
    res = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        try:
            ln = int(it.get("ligne"))
        except (TypeError, ValueError):
            continue
        titre = str(it.get("titre", "")).strip()
        if not titre or not (lo <= ln <= hi):
            continue
        sev = str(it.get("severite", "mineure")).lower().strip()
        sev = sev if sev in SEVERITIES else "mineure"
        res.append((ln, titre[:140], sev, str(it.get("correction", "")).strip()[:300]))
    return res[:8]


class Agent:
    def __init__(self, model, config, repo, cache_dir, timeout, first_timeout):
        self.model, self.repo, self.cache_dir = model, repo, cache_dir
        self.timeout, self.first_timeout = timeout, first_timeout
        self.bin = shutil.which("opencode") or shutil.which("opencode.cmd")
        self.env = {**os.environ, "OPENCODE_CONFIG": str(config)}
        self.calls = self.failures = 0
        self.enabled = self.bin is not None
        cache_dir.mkdir(parents=True, exist_ok=True)

    def ask(self, prompt):
        key = hashlib.sha1((self.model + prompt).encode()).hexdigest()
        cf = self.cache_dir / f"{key}.txt"
        if cf.exists():
            return cf.read_text(encoding="utf-8")
        timeout = self.first_timeout if self.calls == 0 else self.timeout
        self.calls += 1
        try:
            r = subprocess.run([self.bin, "run", "--model", self.model, prompt], cwd=self.repo,
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=timeout, env=self.env)
            if r.returncode != 0 and not r.stdout.strip():
                raise RuntimeError(r.stderr.strip()[:200])
            cf.write_text(r.stdout, encoding="utf-8")
            self.failures = 0
            return r.stdout
        except Exception as e:  # timeout, crash, modèle absent...
            self.failures += 1
            print(f"   ! appel agent échoué : {str(e)[:120]}")
            if self.failures >= 3:
                print("   ! 3 échecs consécutifs : agent désactivé, on continue en statique.")
                self.enabled = False
            return None


def agent_scan(repo, tracked, agent: Agent, axes, max_calls):
    findings, tasks = [], []
    for rel in tracked:
        if is_skipped(rel):
            continue
        text = read_text(repo / rel)
        if text is None or len(text) > 60_000:
            continue
        for ax in axes:
            if ax.applies(rel):
                for start, lines in chunks(text):
                    tasks.append((ax, rel, start, lines))
    if max_calls:
        tasks = tasks[:max_calls]
    print(f"[agent] {len(tasks)} tâche(s) courte(s) à confier à OpenCode ({agent.model})")
    for i, (ax, rel, start, lines) in enumerate(tasks, 1):
        if not agent.enabled:
            break
        print(f"[agent] {i}/{len(tasks)} {ax.KEY:<13} {rel}:{start}")
        out = agent.ask(build_prompt(ax, rel, start, lines))
        if out is None:
            continue
        for ln, titre, sev, corr in parse_agent_output(out, start, start + len(lines) - 1):
            findings.append(F(ax.KEY, sev, titre, rel, ln, corr or "À corriger.",
                              source=f"agent ({agent.model})", extrait=lines[ln - start].strip()[:140]))
    return findings


# --------------------------------------------------------------------------- #
# 3. RAPPORTER
# --------------------------------------------------------------------------- #
def merge(static, agent_f, axis_order):
    keep = list(static)
    for f in agent_f:
        dup = any(s["fichier"] == f["fichier"] and s["axe"] == f["axe"] and s["ligne"] is not None
                  and abs(s["ligne"] - f["ligne"]) <= 1 for s in static) or \
            any(k["fichier"] == f["fichier"] and k["axe"] == f["axe"] and k["ligne"] == f["ligne"]
                and k["titre"].lower() == f["titre"].lower() for k in keep)
        if not dup:
            keep.append(f)
    seen, out = set(), []
    for f in keep:
        k = (f["axe"], f["fichier"], f["ligne"], f["titre"])
        if k not in seen:
            seen.add(k)
            out.append(f)
    out.sort(key=lambda f: (axis_order.index(f["axe"]), SEVERITIES.index(f["severite"]),
                            f["fichier"], f["ligne"] or 0))
    return out


def render_report(repo_name, findings, meta, axes):
    L = [f"# Rapport d'audit - `{repo_name}`", "",
         f"- Date : {date.today().isoformat()}",
         f"- Fichiers analysés : {meta['files']}",
         f"- Axes : {', '.join(ax.LABEL for ax in axes)}",
         f"- Méthode : règles statiques + agent OpenCode ({meta['model']}, {meta['calls']} appel(s) modèle)",
         f"- Total : **{len(findings)}** mauvaise(s) pratique(s)", "",
         "## Synthèse", "", "| Axe | Critique | Majeure | Mineure | Total |", "|---|---:|---:|---:|---:|"]
    for ax in axes:
        c = Counter(f["severite"] for f in findings if f["axe"] == ax.KEY)
        L.append(f"| {ax.LABEL} | {c['critique']} | {c['majeure']} | {c['mineure']} | {sum(c.values())} |")
    crit = [f for f in findings if f["severite"] == "critique"]
    if crit:
        L += ["", "## À corriger en priorité", ""]
        for f in crit[:10]:
            loc = f"{f['fichier']}:{f['ligne']}" if f["ligne"] else f["fichier"]
            L.append(f"- **{f['titre']}** - `{loc}`")
    rv = meta.get("review")
    if rv:
        L += ["", "## Contrôle qualité du rapport", "",
              f"- Constats bruts (statique + agent) : {rv['bruts']}",
              f"- Rejetés par les garde-fous (ligne vide, simple import, hors axe) : {rv['rejetes_garde_fou']}",
              f"- Doublons supprimés : {rv['doublons_supprimes']}",
              f"- Reclassés dans le bon axe : {rv['reclasses']}",
              f"- Corrections réécrites : {rv['corrections_reecrites']}",
              f"- Relecture IA : {rv['tours_relecture']} tour(s), {rv['relus']} relecture(s), "
              f"{rv['rejetes_relecture']} faux positif(s) rejeté(s)",
              f"- Constats retenus : {rv['final']}"]
        res = rv.get("problemes_residuels") or []
        L.append(f"- Défauts résiduels détectés par le contrôle final : {len(res) or 'aucun'}")
        L += [f"  - {r}" for r in res[:15]]
    for ax in axes:
        items = [f for f in findings if f["axe"] == ax.KEY]
        L += ["", f"## {ax.LABEL} ({len(items)})", ""]
        if not items:
            L.append("_Aucun problème détecté._")
        for f in items:
            loc = f"{f['fichier']}:{f['ligne']}" if f["ligne"] else f["fichier"]
            L += [f"### [{f['severite'].upper()}] {f['titre']}", "", f"- Fichier : `{loc}`"]
            if f["extrait"]:
                L.append(f"- Extrait : `{f['extrait'].replace('`', chr(39))}`")
            L += [f"- Piste de correction : {f['correction']}", f"- Détecté par : {f['source']}"]
            if f.get("revue"):
                L.append(f"- Relecture : {f['revue']}")
            L.append("")
    return "\n".join(L) + "\n"
