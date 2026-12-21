"""Optional cohort analysis. Core commands do not import its scientific stack."""

from pathlib import Path
import sys


def register(commands):
    p = commands.add_parser(
        "cohort",
        help="estimate cell composition and compare CpG methylation across groups",
        description="Analyze a GRCh38 nanopore cohort. Install oncotracer[cohort] for this command.",
    )
    p.add_argument("--samples", type=Path, help="tab-separated cohort manifest")
    p.add_argument("--outdir", type=Path, help="private results and resumable count cache")
    p.add_argument("--model", type=Path, help="offline copy of the pinned cohort reference")
    p.add_argument(
        "--fetch-only", action="store_true", help="download and verify the reference, then exit"
    )
    p.add_argument(
        "--contrast",
        nargs=2,
        metavar=("FIRST", "SECOND"),
        help="blood factor comparison within specimen types",
    )
    p.add_argument(
        "--cell-contrast",
        nargs=2,
        metavar=("FIRST", "SECOND"),
        help="unpaired comparison of blood fractions",
    )
    p.add_argument(
        "--pooled",
        action="store_true",
        help="also combine factor effects stratified by study and specimen",
    )
    p.add_argument("--discovery", help="select factors in one study and show them across cohorts")
    p.add_argument("--jobs", type=int, default=1, help="concurrent libraries (default 1)")
    p.add_argument(
        "--permutations", type=int, default=99999, help="draws when exact enumeration is too large"
    )
    p.add_argument("--seed", type=int, default=43451, help="randomization seed")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="check the manifest and local paths without a download",
    )
    p.set_defaults(func=run)


def run(args):
    try:
        from .reference import resolve

        if args.fetch_only:
            if args.dry_run:
                raise ValueError("Choose --fetch-only or --dry-run")
            print(resolve(args.model))
            return 0
        if not args.samples or (not args.outdir and not args.dry_run):
            raise ValueError("Specify --samples and --outdir")
        if args.jobs < 1 or args.permutations < 1 or args.seed < 0:
            raise ValueError("Use positive jobs and permutations, and a nonnegative seed")
        from .workflow import analyze

        analyze(args)
        return 0
    except ImportError as exc:
        print(f"Missing cohort dependency ({exc}). Install 'oncotracer[cohort]'.", file=sys.stderr)
    except (ValueError, ArithmeticError, RuntimeError, OSError) as exc:
        print(f"Cohort analysis failed. {exc}", file=sys.stderr)
    return 2
