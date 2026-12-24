"""Command-line interface for lenswright."""

from __future__ import annotations

import argparse
import json
import sys

from .digitize import load_json, validate_profile
from .profile import generate_presets, load_profile, preset_from_profile
from .vectorize import candidate_curves, trace_drawing


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lenswright",
        description="Digitise lens datasheets and author spektrafilm-8bf presets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    survey = subparsers.add_parser("survey", help="list vector curve-like paths in a PDF")
    survey.add_argument("pdf")
    survey.add_argument("--page", type=int, help="zero-based page index; default scans all pages")

    trace = subparsers.add_parser("trace", help="trace one explicitly selected vector drawing")
    trace.add_argument("pdf")
    trace.add_argument("--page", type=int, required=True, help="zero-based page index")
    trace.add_argument("--drawing", type=int, required=True, help="zero-based drawing index")
    trace.add_argument("--x-origin", type=float, required=True)
    trace.add_argument("--x-scale", type=float, required=True)
    trace.add_argument("--y-origin", type=float, required=True)
    trace.add_argument("--y-scale", type=float, required=True)
    trace.add_argument("--samples", type=int, default=48)
    trace.add_argument("--x-min", type=float)
    trace.add_argument("--x-max", type=float)

    validate = subparsers.add_parser("validate", help="validate a lenswright profile")
    validate.add_argument("profile")

    generate = subparsers.add_parser("generate", help="generate one preset per aperture")
    generate.add_argument("profile")
    generate.add_argument("--output", required=True, help="preset output directory")
    generate.add_argument("--base", help="optional complete base preset JSON")

    preset = subparsers.add_parser("preset", help="write one aperture preset to stdout")
    preset.add_argument("profile")
    preset.add_argument("aperture")
    preset.add_argument("--base", help="optional complete base preset JSON")

    build = subparsers.add_parser("build-leica", help="rebuild the included Leica proof of concept")
    build.add_argument("pdf")
    build.add_argument("--profile", default="profiles/leica_summicron_m_35mm_f2_asph.json")
    build.add_argument("--presets", default="presets", help="preset directory; use an empty value to skip")
    build.add_argument("--local-fit", action="store_true", help="use faster multi-start local fitting")
    return parser


def _calibration(origin: float, scale: float) -> dict[str, float]:
    return {"origin": origin, "scale": scale}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "survey":
            for candidate in candidate_curves(args.pdf, args.page):
                print(json.dumps(candidate, ensure_ascii=False))
            return 0
        if args.command == "trace":
            if (args.x_min is None) != (args.x_max is None):
                raise ValueError("--x-min and --x-max must be supplied together")
            x_range = None if args.x_min is None else (args.x_min, args.x_max)
            points = trace_drawing(
                args.pdf,
                args.page,
                args.drawing,
                _calibration(args.x_origin, args.x_scale),
                _calibration(args.y_origin, args.y_scale),
                samples=args.samples,
                x_range=x_range,
            )
            print(json.dumps({"points": points}, indent=2, ensure_ascii=False))
            return 0
        if args.command == "validate":
            profile = load_json(args.profile)
            errors = validate_profile(profile, require_presets=True)
            if errors:
                for error in errors:
                    print(error, file=sys.stderr)
                return 1
            print(f"OK: {profile.get('name', args.profile)}")
            return 0
        if args.command == "generate":
            profile = load_profile(args.profile)
            base = load_json(args.base) if args.base else None
            paths = generate_presets(profile, args.output, base=base)
            for path in paths:
                print(path)
            return 0
        if args.command == "preset":
            profile = load_profile(args.profile)
            base = load_json(args.base) if args.base else None
            print(json.dumps(preset_from_profile(profile, args.aperture, base=base), indent=2, ensure_ascii=False))
            return 0
        if args.command == "build-leica":
            from .poc import write_leica_build

            presets = None if not args.presets else args.presets
            profile_path, paths = write_leica_build(
                args.pdf,
                profile_path=args.profile,
                presets_directory=presets,
                global_search=not args.local_fit,
            )
            print(profile_path)
            for path in paths:
                print(path)
            return 0
        raise ValueError(f"unknown command {args.command}")
    except (OSError, TypeError, ValueError, IndexError, json.JSONDecodeError) as error:
        print(f"lenswright: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
