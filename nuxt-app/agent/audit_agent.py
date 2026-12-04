#!/usr/bin/env python3

import argparse
import json
from pathlib import Path

import core
from agent_it import accessibilite
from agent_it import security as securite
from agent_it import green_it as green

AXES = {m.KEY: m for m in (accessibilite, securite, green)}


def main():
    ap = argparse.ArgumentParser(description="Agent d'audit de dépôt piloté via OpenCode")
    ap.add_argument("repo", help="chemin local ou URL GitHub du dépôt à auditer")
    ap.add_argument("--out", help="rapport Markdown de sortie (défaut : <dépôt testé>/audit-report/<repo>.md)")
    ap.add_argument("--model", default=core.DEFAULT_MODEL, help=f"provider/modèle OpenCode (défaut {core.DEFAULT_MODEL})")
    ap.add_argument("--config", default=str(core.HERE / "opencode.json"), help="fichier opencode.json")
    ap.add_argument("--work-dir", help="dossier temporaire pour cloner un dépôt distant")
    ap.add_argument("--ecoindex-url", help="URL publique du site à mesurer avec EcoIndex Scraper")
    ap.add_argument("--axes", default=",".join(AXES), help="axes à auditer, séparés par des virgules")
    ap.add_argument("--no-llm", action="store_true", help="statique seul, sans appeler OpenCode")
    ap.add_argument("--max-calls", type=int, default=0, help="limite d'appels modèle (0 = illimité)")
    ap.add_argument("--timeout", type=int, default=300, help="timeout par appel (s)")
    ap.add_argument("--first-timeout", type=int, default=900, help="timeout du 1er appel (prompt système lent)")
    a = ap.parse_args()

    keys = [k.strip() for k in a.axes.split(",") if k.strip() in AXES]
    if not keys:
        raise SystemExit(f"Aucun axe valide. Choix : {', '.join(AXES)}")
    axes = [AXES[k] for k in keys]

    repo = core.prepare_repo(a.repo, Path(a.work_dir) if a.work_dir else None)
    print(f"[1/3] Exploration de {repo}")
    tracked = core.list_tracked(repo)
    print(f"      {len(tracked)} fichier(s) suivi(s) - axes : {', '.join(keys)}")

    print("[2/3] Détection")
    static = core.static_scan(repo, tracked, axes)
    print(f"      règles statiques : {len(static)} résultat(s)")
    agent_f, calls = [], 0
    if not a.no_llm:
        agent = core.Agent(a.model, Path(a.config).resolve(), repo, core.HERE / ".audit_cache",
                           a.timeout, a.first_timeout)
        if not agent.bin:
            raise SystemExit("Commande `opencode` introuvable : installez/configurez OpenCode ou activez explicitement le mode statique.")
        agent_f = core.agent_scan(repo, tracked, agent, axes, a.max_calls)
        calls = agent.calls
        if agent.failures and not agent_f:
            raise SystemExit("OpenCode n’a fourni aucun constat IA : vérifiez le modèle et sa disponibilité.")
    findings = core.merge(static, agent_f, keys)

    print("[3/3] Rapport")
    base = Path(a.out) if a.out else core.HERE / "reports"
    if base.suffix == ".md":
        base = base.parent
    out_dir = base / repo.name
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = {
        "files": len(tracked),
        "model": a.model if not a.no_llm else "désactivé",
        "calls": calls
    }
    ecoindex = None
    ecoindex_error = None
    if a.ecoindex_url:
        try:
            ecoindex = core.scrape_ecoindex(a.ecoindex_url)
        except Exception as e:
            ecoindex_error = str(e)[:300]
            print(f"      ! mesure EcoIndex impossible : {ecoindex_error}")

    (out_dir / "rapport.md").write_text(
        core.render_report(repo.name, findings, meta, axes),
        encoding="utf-8"
    )
    (out_dir / "rapport.json").write_text(json.dumps({
        "repo": repo.name,
        "meta": meta,
        "findings": findings,
        "ecoindex": ecoindex,
        "ecoindexError": ecoindex_error,
    },
                                           ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"      {len(findings)} problème(s) -> {out_dir}/")


if __name__ == "__main__":
    main()
