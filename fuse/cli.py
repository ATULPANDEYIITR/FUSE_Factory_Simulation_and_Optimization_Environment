"""Command-line interface for FUSE."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .models import ConfigurationError, load_config
from .optimizer import OBJECTIVES, PARETO_OBJECTIVES, optimize, pareto_frontier
from .simulator import POLICIES, simulate
from .verification import verify_schedule

LOGGER = logging.getLogger("fuse")


def _write_json(value: Any, destination: Path | None, compact: bool) -> None:
    indent = None if compact else 2
    payload = json.dumps(value, indent=indent, sort_keys=True, ensure_ascii=False) + "\n"
    if destination is None:
        sys.stdout.write(payload)
        return

    output = destination.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=output.parent,
            prefix=f".{output.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary_name = handle.name
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, output)
    except OSError:
        if temporary_name:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
        raise
    print(f"Wrote {output}")


def _add_output_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--output", type=Path, help="Write JSON to this path instead of stdout.")
    parser.add_argument("--compact", action="store_true", help="Emit compact JSON.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fuse",
        description="Simulate factory job flows and compare dispatch policies.",
        epilog="Time values are in hours. The simulation core has no third-party runtime dependencies.",
    )
    parser.add_argument("--version", action="version", version=f"FUSE {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    validate_parser = commands.add_parser("validate", help="Validate a factory scenario JSON file.")
    validate_parser.add_argument("--config", required=True, type=Path, help="Scenario JSON file.")
    _add_output_options(validate_parser)

    simulate_parser = commands.add_parser("simulate", help="Run one discrete-event simulation.")
    simulate_parser.add_argument("--config", required=True, type=Path, help="Scenario JSON file.")
    simulate_parser.add_argument("--policy", choices=POLICIES, default="spt", help="Dispatching rule.")
    _add_output_options(simulate_parser)

    optimize_parser = commands.add_parser("optimize", help="Compare dispatch rules against an objective.")
    optimize_parser.add_argument("--config", required=True, type=Path, help="Scenario JSON file.")
    optimize_parser.add_argument("--objective", choices=OBJECTIVES, default="makespan", help="Metric to minimize.")
    optimize_parser.add_argument(
        "--policies", nargs="+", choices=POLICIES, default=list(POLICIES),
        help="Candidate dispatch rules (default: all supported rules).",
    )
    _add_output_options(optimize_parser)

    pareto_parser = commands.add_parser("pareto", help="Identify non-dominated policy trade-offs.")
    pareto_parser.add_argument("--config", required=True, type=Path, help="Scenario JSON file.")
    pareto_parser.add_argument(
        "--objectives", nargs="+", choices=PARETO_OBJECTIVES,
        default=list(PARETO_OBJECTIVES[:3]),
        help="Metrics to minimize (default: makespan, weighted tardiness, energy cost).",
    )
    pareto_parser.add_argument(
        "--policies", nargs="+", choices=POLICIES, default=list(POLICIES),
        help="Candidate dispatch rules (default: all supported rules).",
    )
    _add_output_options(pareto_parser)

    verify_parser = commands.add_parser("verify", help="Verify a schedule result against its source scenario.")
    verify_parser.add_argument("--config", required=True, type=Path, help="Source scenario JSON file.")
    verify_parser.add_argument("--result", required=True, type=Path, help="Simulation result JSON file.")
    _add_output_options(verify_parser)

    serve_parser = commands.add_parser("serve", help="Launch the local browser dashboard and JSON API.")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: loopback only).")
    serve_parser.add_argument("--port", type=int, default=8765, help="TCP port (default: 8765).")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    level_name = os.environ.get("FUSE_LOG_LEVEL", "WARNING").upper()
    level = getattr(logging, level_name, logging.WARNING)
    if not isinstance(level, int):
        level = logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "serve":
            from .server import serve

            serve(args.host, args.port)
            return 0

        config = load_config(args.config)
        verification_failed = False
        if args.command == "validate":
            report = {
                "valid": True,
                "machines": len(config.machines),
                "jobs": len(config.jobs),
                "operations": sum(len(job.operations) for job in config.jobs),
            }
        elif args.command == "simulate":
            report = simulate(config, args.policy)
        elif args.command == "optimize":
            report = optimize(config, args.objective, args.policies)
        elif args.command == "pareto":
            report = pareto_frontier(config, args.objectives, args.policies)
        else:
            try:
                result_data = json.loads(args.result.expanduser().read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON in result file '{args.result}': {exc.msg}") from exc
            report = verify_schedule(config, result_data)
            verification_failed = not report["valid"]
        _write_json(report, args.output, args.compact)
        return 3 if verification_failed else 0
    except (ConfigurationError, ValueError, RuntimeError, OSError) as exc:
        LOGGER.debug("Command failed", exc_info=True)
        print(f"FUSE error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
