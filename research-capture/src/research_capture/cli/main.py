from __future__ import annotations
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Optional

import httpx
import typer
from rich.console import Console

from research_capture.cli.display import (
    console,
    print_error,
    print_header,
    print_info,
    print_success,
    print_visit_table,
)
from research_capture.config import Config, load_config, save_config

app = typer.Typer(name="rc", help="research-capture CLI", no_args_is_help=True)
server_app = typer.Typer(help="Server management commands", no_args_is_help=True)
config_app = typer.Typer(help="Configuration commands", no_args_is_help=True)
app.add_typer(server_app, name="server")
app.add_typer(config_app, name="config")

PID_FILE = Path.home() / ".wiki-agent" / "server.pid"
LAUNCHAGENT_LABEL = "com.research-capture.server"
LAUNCHAGENT_PLIST = (
    Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHAGENT_LABEL}.plist"
)


# ── Server commands ────────────────────────────────────────────────────────────

@server_app.command("start")
def server_start(
    background: bool = typer.Option(True, "--background/--foreground", help="Run in background"),
):
    """Start the local capture server."""
    cfg = load_config()
    if background:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "research_capture.server.app:app",
             "--host", "127.0.0.1", "--port", str(cfg.server_port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(proc.pid))
        print_success(f"Server started (PID {proc.pid}) on port {cfg.server_port}")
    else:
        subprocess.run(
            [sys.executable, "-m", "uvicorn", "research_capture.server.app:app",
             "--host", "127.0.0.1", "--port", str(cfg.server_port)]
        )


@server_app.command("stop")
def server_stop():
    """Stop the local capture server."""
    if not PID_FILE.exists():
        print_error("No PID file found — server may not be running.")
        raise typer.Exit(1)
    pid = int(PID_FILE.read_text().strip())
    try:
        os.kill(pid, signal.SIGTERM)
        PID_FILE.unlink(missing_ok=True)
        print_success(f"Server stopped (PID {pid})")
    except ProcessLookupError:
        print_error(f"Process {pid} not found.")
        PID_FILE.unlink(missing_ok=True)
        raise typer.Exit(1)


@server_app.command("status")
def server_status():
    """Show server status and visit count."""
    cfg = load_config()
    url = f"http://127.0.0.1:{cfg.server_port}"
    try:
        resp = httpx.get(f"{url}/health", timeout=3)
        resp.raise_for_status()
        print_success(f"Server running at {url}")
    except Exception:
        print_error("Server is not reachable.")
        raise typer.Exit(1)

    try:
        resp = httpx.get(f"{url}/visits", timeout=5)
        visits = resp.json()
        print_info(f"Total visits captured: {len(visits)}")
    except Exception:
        pass

    if PID_FILE.exists():
        print_info(f"PID: {PID_FILE.read_text().strip()}")


# ── Watch command ──────────────────────────────────────────────────────────────

@app.command()
def watch(
    minutes: int = typer.Option(30, "--minutes", "-m", help="Lookback window in minutes"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Identify candidates but do not write notes"),
    model: Optional[str] = typer.Option(None, "--model", help="Override Claude model"),
    merge: bool = typer.Option(False, "--merge", help="Merge notes into vault root instead of dated folder"),
):
    """Run the AI agent: capture → identify → approve → synthesize → write."""
    cfg = load_config()
    if model:
        cfg.claude_model = model

    if not cfg.vault_path:
        print_error("Vault path not set. Run: rc config set-vault PATH")
        raise typer.Exit(1)

    if "ANTHROPIC_API_KEY" not in os.environ:
        print_error("ANTHROPIC_API_KEY environment variable is not set.")
        raise typer.Exit(1)

    print_header(f"research-capture — last {minutes} minutes")

    from research_capture.agent.runner import AgentRunner
    from research_capture.cli.approval import run_approval

    def on_candidates(candidates: list[dict]) -> list[int]:
        if dry_run:
            console.print(f"[dim]Dry run — auto-approving {len(candidates)} candidate(s)[/dim]")
            return [c["visit_id"] for c in candidates]
        return run_approval(candidates)

    runner = AgentRunner(config=cfg, dry_run=dry_run)
    notes = runner.run(minutes=minutes, on_candidates=on_candidates)

    if dry_run:
        print_info(f"Dry run complete. {len(notes)} note(s) would be written.")
        for n in notes:
            print_info(f"  • {n.title}")
        return

    print_success(f"{len(notes)} note(s) written to vault.")


# ── Config commands ────────────────────────────────────────────────────────────

@config_app.command("init")
def config_init():
    """Interactive setup wizard."""
    cfg = load_config()
    vault = typer.prompt("Obsidian vault path", default=cfg.vault_path or str(Path.home() / "vault"))
    cfg.vault_path = vault
    port = typer.prompt("Server port", default=str(cfg.server_port))
    cfg.server_port = int(port)
    interval = typer.prompt("Screenshot interval (seconds)", default=str(cfg.screenshot_interval_seconds))
    cfg.screenshot_interval_seconds = int(interval)
    save_config(cfg)
    print_success(f"Config saved to ~/.wiki-agent/config.json")


@config_app.command("set-vault")
def config_set_vault(path: str = typer.Argument(..., help="Absolute path to Obsidian vault")):
    """Set the Obsidian vault path."""
    cfg = load_config()
    cfg.vault_path = path
    save_config(cfg)
    print_success(f"Vault path set to: {path}")


@config_app.command("show")
def config_show():
    """Show current configuration."""
    import json
    from dataclasses import asdict
    cfg = load_config()
    console.print_json(json.dumps(asdict(cfg), indent=2))


# ── History command ────────────────────────────────────────────────────────────

@app.command()
def history(
    limit: int = typer.Option(20, "--limit", "-n", help="Number of visits to show"),
    stats: bool = typer.Option(False, "--stats", help="Show aggregate stats"),
):
    """Show recent browser visits captured by the extension."""
    cfg = load_config()
    url = f"http://127.0.0.1:{cfg.server_port}/visits"
    try:
        resp = httpx.get(url, timeout=5)
        resp.raise_for_status()
        visits = resp.json()
    except Exception as e:
        print_error(f"Could not reach server: {e}")
        raise typer.Exit(1)

    if stats:
        from urllib.parse import urlparse
        from collections import Counter
        domains = Counter(urlparse(v["url"]).netloc for v in visits)
        print_info(f"Total visits: {len(visits)}")
        print_info("Top domains:")
        for domain, count in domains.most_common(10):
            console.print(f"  {count:4d}  {domain}")
        return

    print_visit_table(visits, limit=limit)


if __name__ == "__main__":
    app()
