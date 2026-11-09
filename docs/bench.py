import argparse
import json
import logging
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from robotransform.frontend.convert import generate_aadl_bundle
from robotransform.frontend.parser import Store


def convert(path: Path, out_file: Path | None = None) -> str:
    """Convert the dataset at `path` to AADL and return the generated text.

    If `out_file` is provided the text is also written to that file.
    """
    store = Store([
        path / Path("Adaptation_Monitor.rct"),
        path / Path("Adaptation_Analyse.rct"),
        path / Path("Adaptation_Plan.rct"),
        path / Path("Adaptation_Legitimate.rct"),
        path / Path("Adaptation_Execute.rct"),
        path / Path("Adaptation_Knowledge.rct"),
    ])
    bundle = generate_aadl_bundle(store)
    text = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl"))
    if out_file is not None:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(text, encoding="utf-8")
    return text


def benchmark_function(
    function_to_benchmark: Callable[[], None], number_of_runs: int = 10
) -> dict:
    """Run the provided callable `number_of_runs` times and return a stats dict."""
    if number_of_runs < 1:
        raise ValueError("The number of benchmark runs must be positive.")
    execution_times_seconds: list[float] = []

    for _ in range(number_of_runs):
        start_time_seconds = time.perf_counter()
        function_to_benchmark()
        end_time_seconds = time.perf_counter()
        execution_times_seconds.append(end_time_seconds - start_time_seconds)

    mean_time_seconds = statistics.mean(execution_times_seconds)
    minimum_time_seconds = min(execution_times_seconds)
    maximum_time_seconds = max(execution_times_seconds)
    delta_time_seconds = maximum_time_seconds - minimum_time_seconds
    sigma_time_seconds = (
        statistics.stdev(execution_times_seconds) if len(execution_times_seconds) > 1 else 0.0
    )

    sorted_times_seconds = sorted(execution_times_seconds)
    quartiles = statistics.quantiles(sorted_times_seconds, n=4) if number_of_runs > 1 else [sorted_times_seconds[0]] * 3
    first_quartile, third_quartile = quartiles[0], quartiles[2]
    interquartile_range = third_quartile - first_quartile

    lower_fence = first_quartile - 1.5 * interquartile_range
    upper_fence = third_quartile + 1.5 * interquartile_range

    outliers_seconds = [
        t for t in execution_times_seconds if t < lower_fence or t > upper_fence
    ]

    return {
        "runs": number_of_runs,
        "mean": mean_time_seconds,
        "sigma": sigma_time_seconds,
        "min": minimum_time_seconds,
        "max": maximum_time_seconds,
        "delta": delta_time_seconds,
        "outliers": outliers_seconds,
        "times": execution_times_seconds,
    }


def print_results(dataset: str, results: dict) -> None:
    print(f"Dataset: {dataset}")
    print(f"Runs: {results['runs']}")
    print(f"Mean:  {results['mean']:.6f} s")
    print(f"Sigma: {results['sigma']:.6f} s")
    print(f"Min:   {results['min']:.6f} s")
    print(f"Max:   {results['max']:.6f} s")
    print(f"Delta: {results['delta']:.6f} s")
    print(f"Outliers ({len(results['outliers'])}): {results['outliers']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark AADL conversion for datasets")
    parser.add_argument("--runs", type=int, default=250)
    parser.add_argument("--out-dir", type=Path, default=Path("bench_results"))
    parser.add_argument("--save-last", action="store_true")
    parser.add_argument("--save-results", action="store_true")
    parser.add_argument(
        "--datasets",
        nargs="*",
        default=["turtlebot", "screw"],
        help="Datasets under tests/fixtures/models to benchmark (default: turtlebot screw)",
    )
    args = parser.parse_args()

    logging.getLogger().handlers.clear()
    logging.getLogger("arklog").handlers.clear()
    logging.getLogger().addHandler(logging.NullHandler())

    datapath = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "models"
    out_dir: Path = args.out_dir
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    summary: dict = {"timestamp": timestamp, "datasets": {}}

    for dataset in args.datasets:
        ds_path = datapath / dataset
        if not ds_path.exists():
            print(f"Skipping missing dataset: {dataset} ({ds_path})")
            continue

        dataset_out_dir = out_dir / dataset

        def run_convert(ds_path=ds_path, dataset_out_dir=dataset_out_dir) -> None:
            # If save-last, write to file, otherwise discard
            if args.save_last:
                last_file = dataset_out_dir / "last_output.aadl"
                convert(ds_path, out_file=last_file)
            else:
                convert(ds_path, out_file=None)

        results = benchmark_function(run_convert, number_of_runs=args.runs)
        print_results(dataset, results)

        summary["datasets"][dataset] = results

        if args.save_results:
            dataset_out_dir.mkdir(parents=True, exist_ok=True)
            results_file = dataset_out_dir / f"results-{timestamp}.json"
            results_file.write_text(json.dumps(results, indent=2), encoding="utf-8")

    if args.save_results:
        out_dir.mkdir(parents=True, exist_ok=True)
        summary_file = out_dir / f"summary-{timestamp}.json"
        summary_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
