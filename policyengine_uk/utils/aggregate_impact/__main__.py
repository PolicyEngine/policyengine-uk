"""Command line: ``measure`` one checkout, then ``compare`` two measurements.

    python -m policyengine_uk.utils.aggregate_impact measure --label head \\
        --pin policyengine_uk/tests/certified_dataset.yaml --out out/head
    python -m policyengine_uk.utils.aggregate_impact compare \\
        --base out/base --head out/head --markdown comment.md --summary summary.json

``measure`` exits 1 if the measurement crashed, after writing a result that
records the crash; ``compare`` exits 1 when the change fails the report.

``measure --part`` measures one part of that on a runner of its own:
``current-law``, or share K of N (``--share K/N``) of the counted-once check
(``counted-once``) or of the standard reforms (``reforms``). ``merge``
combines one side's parts into the result of measuring it in one process:

    python -m policyengine_uk.utils.aggregate_impact merge \
        --current-law out/head --parts parts/head-* --out out/head

It exits 1, after writing a result that records a crash, when the parts are
not every part of one measurement or one of them crashed.

    python -m policyengine_uk.utils.aggregate_impact calibrate \
        out/2.130.1/result.json out/head/result.json

prints each standard reform's smallest yearly effect across the given
measurements and the minimum standard_reforms.yaml's calibration rule sets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import traceback
from pathlib import Path

from . import TOOL_SCHEMA


def _sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cmd_measure(args) -> int:
    from .dataset import load_pin, materialise, sha256_file, verify_file
    from .measure import model_fingerprint, model_loaded, write_result

    # First of all, before anything imports the model or caches its
    # parameters (Sol re-reviews 5 and 6 of #2425). Entered from inside
    # policyengine_uk, the package has built the model already: that is
    # recorded, and the data axis refuses it (Sol re-review 7 of #2425).
    loaded_first = model_loaded()
    fingerprint_at_start = model_fingerprint()

    provenance = {
        "git_sha": args.git_sha,
        "git_ref": args.git_ref,
        "tool": str(Path(__file__).resolve().parent),
        "model_loaded_before_fingerprint": loaded_first,
    }
    try:
        from .measure import measure
        from .partition import default_partition_path, load_partition
        from .spec import DEFAULT_SPEC_PATH, load_spec

        spec_path = Path(args.spec) if args.spec else DEFAULT_SPEC_PATH
        spec = load_spec(spec_path, years=args.years)
        provenance["spec_sha256"] = _sha256(spec_path)

        if args.pin:
            pin = load_pin(args.pin)
            if args.dataset_file:
                dataset_path = Path(args.dataset_file)
                verified = verify_file(dataset_path, pin.sha256)
            else:
                dataset_path = materialise(pin)
                verified = pin.sha256
            provenance["dataset"] = {**pin.as_dict(), "verified_sha256": verified}
        elif args.dataset_file:
            # A dataset no pin names, such as a uk-data pull request's build:
            # record the bytes measured, for a comparison on the data axis.
            dataset_path = Path(args.dataset_file)
            provenance["dataset"] = {
                "path": dataset_path.name,
                "data_package": "unpinned build",
                "data_version": args.dataset_label or "",
                "verified_sha256": sha256_file(dataset_path),
            }
        else:
            raise ValueError("measure needs --pin, --dataset-file or both")

        if args.partition:
            partition_path, partition_source = Path(args.partition), "given"
        else:
            partition_path = default_partition_path()
            partition_source = "measured model"
            if partition_path is None:
                if not args.fallback_partition:
                    raise FileNotFoundError(
                        "the measured policyengine_uk ships no fiscal partition; "
                        "pass --fallback-partition"
                    )
                partition_path, partition_source = (
                    Path(args.fallback_partition),
                    "fallback",
                )
        partition = load_partition(partition_path)
        provenance["partition_source"] = partition_source

        from .reforms import DEFAULT_REFORMS_PATH, load_reforms

        reforms = []
        if not args.no_reforms:
            reforms_path = Path(args.reforms) if args.reforms else DEFAULT_REFORMS_PATH
            reforms = load_reforms(reforms_path)
            provenance["reforms_sha256"] = _sha256(reforms_path)

        from policyengine_uk import Microsimulation

        sim = Microsimulation(dataset=str(dataset_path))
        dataset_object = sim.dataset

        def factory(reform=None):
            return Microsimulation(dataset=dataset_object, reform=reform or None)

        result, households = measure(
            sim,
            factory,
            partition,
            spec,
            label=args.label,
            reforms=reforms,
            run_guard=not args.no_guard,
            provenance=provenance,
            fingerprint_at_start=fingerprint_at_start,
            part=args.part,
            share=args.share,
        )
        write_result(args.out, result, households)
        measured = "" if args.part == "all" else f" ({part_name(args)})"
        print(
            f"{args.label}{measured}: measured {len(result['metrics'])} figures in "
            f"{result['timings']['total']}s, peak memory {peak_memory()}"
        )
        return 0
    except Exception:  # noqa: BLE001 - recorded for the comparison, then reported
        crash = {
            "schema": TOOL_SCHEMA,
            "status": "crashed",
            "label": args.label,
            "provenance": provenance,
            "error": traceback.format_exc(),
        }
        if args.part != "all":
            # So that merge can name the part that crashed.
            crash["part"] = {"name": args.part, "share": list(args.share)}
        write_result(args.out, crash)
        print(crash["error"], file=sys.stderr)
        return 1


def part_name(args) -> str:
    k, n = args.share
    return args.part if args.part in ("all", "current-law") else f"{args.part} {k}/{n}"


def share_argument(text: str) -> tuple:
    """``K/N`` as ``(K, N)``; ``measure`` checks that 1 <= K <= N."""
    k, separator, n = text.partition("/")
    try:
        if separator:
            return int(k), int(n)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError(f"a share is K/N, such as 2/5, not {text!r}")


def cmd_merge(args) -> int:
    from .measure import read_result, write_result
    from .parts import PartsError, merge_parts

    current_law, households = read_result(args.current_law)
    if current_law is None:
        print(f"{args.current_law} holds no result to combine", file=sys.stderr)
        return 1
    if current_law.get("status") != "ok":
        # Not measured (a Dependabot run), or crashed: compare reports it.
        print(f"{current_law.get('label')}: {current_law.get('status')}, not combined")
        if Path(args.out) != Path(args.current_law):
            write_result(args.out, current_law)
        return 0 if current_law.get("status") == "skipped" else 1
    problems, parts = [], []
    for directory in args.parts:
        try:
            result, _ = read_result(directory)
        except ValueError as read_error:  # not JSON: a part stopped while writing
            problems.append(f"{Path(directory).name} cannot be read: {read_error}")
            continue
        if result is None:
            problems.append(f"{Path(directory).name} has no result")
        else:
            parts.append(result)
    side = current_law.get("label")
    error = ""
    try:
        merged = merge_parts(current_law, parts)
    except PartsError as parts_error:
        problems.append(str(parts_error))
    except Exception:  # noqa: BLE001 - recorded for the comparison, then reported
        error = traceback.format_exc()
    if problems or error:
        # The problems on one line, so that the report's crash message, the
        # error's last line, shows them all.
        problems_line = (
            f"The {side} side's parts were not combined: " + "; ".join(problems)
            if problems
            else ""
        )
        crash = {
            "schema": TOOL_SCHEMA,
            "status": "crashed",
            "label": side,
            "provenance": current_law.get("provenance"),
            "error": "\n".join(text for text in (problems_line, error) if text),
        }
        write_result(args.out, crash)
        print(crash["error"], file=sys.stderr)
        return 1
    write_result(args.out, merged, households)
    print(f"{merged['label']}: combined {len(parts)} parts with current law")
    return 0


def peak_memory() -> str:
    """The most resident memory this process has held, for the run's log."""
    try:
        import resource
    except ImportError:  # Windows
        return "unknown"
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes and Linux kibibytes.
    return f"{peak / (2**30 if sys.platform == 'darwin' else 2**20):.1f} GiB"


def cmd_compare(args) -> int:
    from .compare import compare
    from .measure import read_result
    from .render import render
    from .spec import DEFAULT_SPEC_PATH, load_spec

    spec = load_spec(Path(args.spec) if args.spec else DEFAULT_SPEC_PATH)
    base, base_households = read_result(args.base) if args.base else (None, None)
    head, head_households = read_result(args.head)
    summary = compare(
        base,
        head,
        spec,
        base_households=base_households,
        head_households=head_households,
        strict=args.strict,
        axis=args.axis,
    )
    markdown = render(summary, spec, context={"run_url": args.run_url})
    if args.markdown:
        Path(args.markdown).write_text(markdown)
    if args.summary:
        with open(args.summary, "w") as f:
            json.dump(summary, f, indent=1, allow_nan=True, default=str)
    print(f"aggregate impact: {summary['status']}")
    for failure in summary["failures"]:
        print(f"FAIL: {failure}")
    return 1 if summary["status"] == "fail" else 0


def cmd_calibrate(args) -> int:
    import yaml

    from .reforms import DEFAULT_REFORMS_PATH, calibrate, parse_reforms

    path = Path(args.reforms or DEFAULT_REFORMS_PATH)
    raw = yaml.safe_load(path.read_text())
    fraction = float((raw.get("calibration") or {}).get("fraction") or args.fraction)
    results = [json.loads(Path(p).read_text()) for p in args.results]
    reforms = parse_reforms({"reforms": raw.get("reforms")})
    for reform_id, row in calibrate(reforms, results, fraction).items():
        print(
            f"{reform_id}: smallest_effect {row['smallest_effect']:.0f} "
            f"({row['year']}), minimum {row['minimum']:.0f}"
        )
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m policyengine_uk.utils.aggregate_impact"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    m = sub.add_parser("measure", help="measure one model checkout")
    m.add_argument("--label", required=True)
    m.add_argument("--pin", help="dataset pin YAML")
    m.add_argument(
        "--dataset-file",
        help="local copy of the pinned file (verified), or with no --pin a "
        "dataset to measure as it is",
    )
    m.add_argument(
        "--dataset-label", help="what an unpinned --dataset-file is, for the report"
    )
    m.add_argument("--partition", help="fiscal partition YAML to use")
    m.add_argument(
        "--fallback-partition",
        help="partition to use if the measured model ships none",
    )
    m.add_argument("--spec", help="report spec YAML")
    m.add_argument("--years", help="override the horizon, e.g. 2025-2031")
    m.add_argument(
        "--reforms",
        help="reform YAML to cost instead of the standard set (standard_reforms.yaml)",
    )
    m.add_argument("--no-reforms", action="store_true", help="cost no reforms")
    m.add_argument("--git-sha", default="")
    m.add_argument("--git-ref", default="")
    m.add_argument(
        "--no-guard", action="store_true", help="skip the counted-once check"
    )
    m.add_argument(
        "--part",
        choices=("all", "current-law", "counted-once", "reforms"),
        default="all",
        help="measure one part, for merge to combine: current law over the "
        "horizon, or a share of the counted-once check or of the reforms",
    )
    m.add_argument(
        "--share",
        type=share_argument,
        default=(1, 1),
        help="K/N: the share of the counted-once check or of the reforms to measure",
    )
    m.add_argument("--out", required=True)
    m.set_defaults(func=cmd_measure)

    g = sub.add_parser("merge", help="combine one side's parts into one measurement")
    g.add_argument(
        "--current-law", required=True, help="the side's current-law measurement"
    )
    g.add_argument(
        "--parts",
        nargs="*",
        default=[],
        help="the side's counted-once and reforms shares' measurements",
    )
    g.add_argument("--out", required=True)
    g.set_defaults(func=cmd_merge)

    c = sub.add_parser("compare", help="compare a base and a head measurement")
    c.add_argument("--base")
    c.add_argument("--head", required=True)
    c.add_argument("--spec")
    c.add_argument("--markdown")
    c.add_argument("--summary")
    c.add_argument("--run-url", default="")
    c.add_argument(
        "--strict", action="store_true", help="fail on checks failing on both sides"
    )
    c.add_argument(
        "--axis",
        choices=("model", "data"),
        default="model",
        help="model: same dataset, the model changes (pull requests here); "
        "data: same model, the dataset changes (uk-data pull requests)",
    )
    c.set_defaults(func=cmd_compare)

    k = sub.add_parser(
        "calibrate", help="recalibrate the reform responsiveness minimums"
    )
    k.add_argument("results", nargs="+", help="measurement result.json files")
    k.add_argument("--reforms", help="reform YAML (default standard_reforms.yaml)")
    k.add_argument(
        "--fraction",
        type=float,
        default=0.2,
        help="used when the reform YAML declares no calibration.fraction",
    )
    k.set_defaults(func=cmd_calibrate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
