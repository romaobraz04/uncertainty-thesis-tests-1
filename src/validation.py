"""Run validation, export test outcomes, and render the CSV summaries."""

import argparse
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from .calibration import run_calibration


ROOT = Path(__file__).resolve().parents[1]
METHOD = """The calibration uses paired budgets on the same seeded instances. Each
robust case first solves a static subset of scenarios selected before optimization.
Exact separation evaluates the design over the full uncertainty set. The design is
certified when the subset MIP's lower bound agrees with the separation MIP's upper
bound plus first-stage cost within the recorded tolerance. If the certificate does
not close, the calibration tries larger subsets selected independently of the
solver results. The calibration records completed runs only after certification.

The opening cost multiplies the fixed-cost coefficient by the mean route cost and
total nominal demand divided by the facility count. The per-unit capacity cost
multiplies the capacity-cost coefficient by the mean route cost. The shortage
rate counts binary scenarios whose total demand exceeds installed capacity beyond
the recorded tolerance. Every generated shortage penalty exceeds all route costs
to its customer, so optimal recourse uses spare capacity before leaving demand
unmet. The report also counts designs with any shortage and designs with shortage
in the scenario returned by separation.

Run `python -m src.validation` to refresh these tables. Calibration appends each
finished run to its CSV and reuses matching rows on restart. The solver versions,
machine information, and tolerances are recorded with the results.
[Run metadata](../results/meta.json)

The tables are generated from the saved CSV summaries.
[Calibration runs](../results/calibration_runs.csv), [calibration summary](../results/calibration_summary.csv), and [test results](../results/test_results.csv)"""


def run_tests(results_dir: Path) -> int:
    """Run pytest and export each outcome, including failures, from JUnit XML."""
    failure_labels = {"error": "Error", "failure": "Failed", "skipped": "Skipped"}
    with TemporaryDirectory() as temporary_dir:
        junit_path = Path(temporary_dir) / "pytest.xml"
        process = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--junitxml", str(junit_path)],
            cwd=ROOT,
            check=False,
        )
        with (results_dir / "test_results.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["test", "status"])
            if junit_path.exists():
                for case in ElementTree.parse(junit_path).iter("testcase"):
                    status = next(
                        (label for tag, label in failure_labels.items() if case.find(tag) is not None),
                        "Passed",
                    )
                    writer.writerow([f"{case.get('classname')}::{case.get('name')}", status])
    return process.returncode


def csv_table(path: Path, labels: dict[str, str], empty_message: str) -> str:
    """Render a CSV as a Markdown table, relabeling its headers for display."""
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        rows = list(reader)
    if not rows:
        return empty_message

    headings = [labels.get(field, field.replace("gamma_", "Gamma = ")) for field in fields]
    lines = [
        "| " + " | ".join(headings) + " |",
        "| " + " | ".join(["---"] * len(fields)) + " |",
    ]
    for row in rows:
        cells = [row[field].replace("|", r"\|").replace("\n", " ") for field in fields]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> int:
    """Run calibration and tests and print and save their summary tables."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1, help="parallel calibration worker processes")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")

    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    pytest_exit = run_tests(results_dir)
    tests = csv_table(
        results_dir / "test_results.csv",
        {"test": "Test", "status": "Result"},
        "Pytest recorded no individual outcomes.",
    )

    calibration = "Calibration stopped before producing a summary. See the run output for details."
    try:
        run_calibration(results_dir, jobs=args.jobs)
        calibration = csv_table(
            results_dir / "calibration_summary.csv",
            {"metric": "Metric", "paired_check": "Paired check"},
            "Calibration recorded no summary rows.",
        )
    finally:
        tables = f"## Calibration check\n\n{calibration}\n\n## Test results\n\n{tests}\n"
        report_dir = ROOT / "report"
        report_dir.mkdir(exist_ok=True)
        (report_dir / "validation.md").write_text(
            f"# Model validation\n\n{METHOD}\n\n{tables}", encoding="utf-8"
        )
        print(tables, end="")
    return pytest_exit


if __name__ == "__main__":
    raise SystemExit(main())
