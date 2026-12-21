"""Actual local Ollama acceptance: explicit backend, no offline fallback."""
import argparse
import json
import shutil
import subprocess
import time

from evercore import World
from evercore.narrative import dialogue_context, render
from evercore.prompt_world import plan_world


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen3:4b")
    parser.add_argument("--port", default=11434, type=int)
    parser.add_argument("--timeout", default=120, type=int)
    args = parser.parse_args()
    if not shutil.which("ollama"):
        raise SystemExit("BLOCKED: install Ollama and start a local daemon with the model already downloaded.")
    version = subprocess.run(["ollama", "--version"], check=True, capture_output=True, text=True, timeout=10)
    evidence = []
    for prompt, towns, population in [
        ("Create three river settlements, 90 inhabitants, cooperative trade.", 3, 90),
        ("Create five mountain settlements, 150 inhabitants, scarce supplies and dangerous roads.", 5, 150),
    ]:
        started = time.monotonic()
        plan = plan_world(prompt, seed=42, backend="ollama", model=args.model,
                          port=args.port, timeout=args.timeout, settlements=towns, population=population)
        if plan.backend != "ollama":
            raise RuntimeError("Actual model planning required")
        world = World(plan.scenario, seed=42)
        if len(world.towns) != towns or len(world.agents) != population:
            raise RuntimeError("Incorrect initial population or settlement count")
        world.advance(30)
        restored = World.restore(world.snapshot())
        world.advance(30)
        restored.advance(30)
        if world.digest() != restored.digest():
            raise RuntimeError("Non-deterministic replay")
        actor = next(a.id for a in world.agents.values() if a.alive)
        digest = world.digest()
        context = dialogue_context(world, actor, topic="self")
        narrative = render(context, backend="ollama", model=args.model, port=args.port, timeout=args.timeout)
        if narrative["backend"] != "ollama" or not narrative["evidence"]:
            raise RuntimeError("Actual model evidence selection required")
        if any(fact not in context["facts"] for fact in narrative["evidence"]) or digest != world.digest():
            raise RuntimeError("Ungrounded evidence or world mutation")
        evidence.append({"settlements": towns, "initial_population": population, "replay": "exact",
                         "narrative": "grounded", "digest": digest,
                         "seconds": round(time.monotonic()-started, 2)})
    print(json.dumps({"status": "PASS", "ollama_cli": version.stdout.strip(),
                      "model": args.model, "cases": evidence}, indent=2))


if __name__ == "__main__":
    main()
