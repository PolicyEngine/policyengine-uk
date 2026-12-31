"""Command line: ``measure`` one checkout, then ``compare`` two measurements.

    python -m policyengine_uk.utils.aggregate_impact measure --label head \\
        --pin policyengine_uk/tests/certified_dataset.yaml --out out/head
    python -m policyengine_uk.utils.aggregate_impact compare \\
        --base out/base --head out/head --markdown comment.md --summary summary.json

``measure`` exits 1 if the measurement crashed, after writing a result that
records the crash; ``compare`` exits 1 when the change fails the report.

    python -m policyengine_uk.utils.aggregate_impact calibrate \
        out/2.130.1/result.json out/head/result.json

prints each standard reform's smallest yearly effect across the given
measurements and the minimum standard_reforms.yaml's calibration rule sets.

The workflow measures a checkout in two parts, on separate runners, and each
part in shares: ``measure --part model --share 2/6`` checks every sixth of
the partition's components from the second, and ``--part reforms --share
1/5`` costs the first fifth of the standard reforms. ``join`` combines them
into the result one whole measurement gives:

    python -m policyengine_uk.utils.aggregate_impact join --label head \
        --model parts/model-1/head --model parts/model-2/head \
        --reforms parts/reforms-1/head --out out/head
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
    provenance = {
        "git_sha": args.git_sha,
        "git_ref": args.git_ref,
        "tool": str(Path(__file__).resolve().parent),
        "model_loaded_before_fingerprint": loaded_first,
    }
    try:
        fingerprint_at_start = model_fingerprint()
        if args.part and (args.no_guard or args.no_reforms):
            raise ValueError("--part needs the full guard and reform definitions")
        if args.share != (1, 1) and not args.part:
            raise ValueError("--share needs --part")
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
        print(
            f"{args.label}: measured {len(result['metrics'])} figures in "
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
        if args.part:
            crash["part"] = args.part
            crash["share"] = dict(zip(("k", "n"), args.share))
        write_result(args.out, crash)
        print(crash["error"], file=sys.stderr)
        return 1


def peak_memory() -> str:
    """The most resident memory this process has held, for the run's log."""
    try:
        import resource
    except ImportError:  # Windows
        return "unknown"
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes and Linux kibibytes.
    return f"{peak / (2**30 if sys.platform == 'darwin' else 2**20):.1f} GiB"


def cmd_join(args) -> int:
    from .join import join
    from .measure import read_result, write_result

    def load(part, paths):
        """The results in ``paths``, one for each share of the part.

        A directory holding no result is left out: join names the share
        that is missing.
        """
        results = []
        for path in paths or []:
            try:
                result = read_result(path, load_households=False)[0]
            except (OSError, ValueError) as error:
                raise ValueError(
                    f"Cannot read {part} part in {path}: {error}"
                ) from error
            if result is not None:
                results.append(result)
        return results

    try:
        result = join(
            load("model", args.model), load("reforms", args.reforms), label=args.label
        )
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        result = {
            "schema": TOOL_SCHEMA,
            "status": "crashed",
            "label": args.label,
            "error": f"Could not join {args.label}: {error}",
        }
    write_result(args.out, result)
    return int(result["status"] == "crashed")


def share_argument(text: str) -> tuple:
    """``K/N``: share K of N of a part."""
    try:
        k, n = (int(number) for number in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected K/N, not {text!r}") from None
    if not 1 <= k <= n:
        raise argparse.ArgumentTypeError(f"expected 1 <= K <= N, not {text!r}")
    return k, n


def cmd_deciles(args) -> int:
    from .compare import decile_report
    from .measure import read_result

    base, base_households = read_result(args.base)
    head, head_households = read_result(args.head)
    rows = decile_report(
        base, head, base_households, head_households, (head or {}).get("years", [])
    )
    Path(args.out).write_text(json.dumps(rows))
    return 0


def cmd_compare(args) -> int:
    from .compare import compare
    from .measure import read_result
    from .render import render
    from .spec import DEFAULT_SPEC_PATH, load_spec

    spec = load_spec(Path(args.spec) if args.spec else DEFAULT_SPEC_PATH)
    base, base_households = (
        read_result(args.base, load_households=not args.deciles)
        if args.base
        else (None, None)
    )
    head, head_households = read_result(args.head, load_households=not args.deciles)
    decile_rows = None
    decile_error = None
    if args.deciles and all(
        (side or {}).get("status") == "ok" for side in (base, head)
    ):
        try:
            decile_rows = json.loads(Path(args.deciles).read_text())
            if (
                not isinstance(decile_rows, dict)
                or set(decile_rows) != {"deciles", "decile_notes"}
                or not isinstance(decile_rows["deciles"], dict)
                or not isinstance(decile_rows["decile_notes"], list)
            ):
                raise ValueError("expected decile rows and notes")
        except (OSError, ValueError) as error:
            decile_error = f"Cannot read the model's decile comparison: {error}"
            decile_rows = {"deciles": {}, "decile_notes": []}
    summary = compare(
        base,
        head,
        spec,
        base_households=base_households,
        head_households=head_households,
        strict=args.strict,
        axis=args.axis,
        decile_rows=decile_rows,
    )
    if decile_error:
        summary["failures"].append(decile_error)
        summary["status"] = "fail"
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
    m.add_argument(
        "--part", choices=("model", "reforms"), help="measure only this part"
    )
    m.add_argument(
        "--share",
        type=share_argument,
        default=(1, 1),
        metavar="K/N",
        help="measure share K of N of the part (measure.share_items)",
    )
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
    m.add_argument("--out", required=True)
    m.set_defaults(func=cmd_measure)

    j = sub.add_parser("join", help="join the parts of one measurement")
    j.add_argument("--label", required=True)
    j.add_argument(
        "--model", action="append", help="model result directory, one per share"
    )
    j.add_argument(
        "--reforms", action="append", help="reforms result directory, one per share"
    )
    j.add_argument("--out", required=True)
    j.set_defaults(func=cmd_join)

    d = sub.add_parser("deciles", help="write public decile rows and notes")
    d.add_argument("--base", required=True)
    d.add_argument("--head", required=True)
    d.add_argument("--out", required=True)
    d.set_defaults(func=cmd_deciles)

    c = sub.add_parser("compare", help="compare a base and a head measurement")
    c.add_argument("--base")
    c.add_argument("--head", required=True)
    c.add_argument("--deciles", help="decile rows and notes from the model runner")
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
