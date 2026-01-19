import io
import logging
from pathlib import Path

from robotransform.main import MapleKStore, dump_messages, dump_logical, Store


def convert(path: Path):
    null_text_stream = io.StringIO()
    dump_messages(Store((path / Path("Types.rct"),)), null_text_stream)
    store = MapleKStore(
        path / Path("Adaptation_Monitor.rct"),
        path / Path("Adaptation_Analyse.rct"),
        path / Path("Adaptation_Plan.rct"),
        path / Path("Adaptation_Legitimate.rct"),
        path / Path("Adaptation_Execute.rct"),
        path / Path("Adaptation_Knowledge.rct"),
    )
    dump_logical(store, null_text_stream)


import time
import statistics
from functools import partial
from typing import Callable


def benchmark_function(
    function_to_benchmark: Callable[[], None],
    number_of_runs: int = 10,
) -> None:
    execution_times_seconds = []

    for _ in range(number_of_runs):
        start_time_seconds = time.perf_counter()
        function_to_benchmark()
        end_time_seconds = time.perf_counter()

        execution_times_seconds.append(
            end_time_seconds - start_time_seconds
        )

    mean_time_seconds = statistics.mean(execution_times_seconds)
    minimum_time_seconds = min(execution_times_seconds)
    maximum_time_seconds = max(execution_times_seconds)
    delta_time_seconds = maximum_time_seconds - minimum_time_seconds
    sigma_time_seconds = statistics.stdev(execution_times_seconds)

    sorted_times_seconds = sorted(execution_times_seconds)
    first_quartile = statistics.quantiles(sorted_times_seconds, n=4)[0]
    third_quartile = statistics.quantiles(sorted_times_seconds, n=4)[2]
    interquartile_range = third_quartile - first_quartile

    lower_fence = first_quartile - 1.5 * interquartile_range
    upper_fence = third_quartile + 1.5 * interquartile_range

    outliers_seconds = [
        time_seconds
        for time_seconds in execution_times_seconds
        if time_seconds < lower_fence or time_seconds > upper_fence
    ]

    print(f"Runs: {number_of_runs}")
    print(f"Mean:  {mean_time_seconds:.6f} s")
    print(f"Sigma: {sigma_time_seconds:.6f} s")
    print(f"Min:   {minimum_time_seconds:.6f} s")
    print(f"Max:   {maximum_time_seconds:.6f} s")
    print(f"Delta: {delta_time_seconds:.6f} s")
    print(f"Outliers ({len(outliers_seconds)}): {outliers_seconds}")


if __name__ == "__main__":
    logging.getLogger().handlers.clear()
    logging.getLogger("arklog").handlers.clear()
    logging.getLogger().addHandler(logging.NullHandler())
    datapath = Path(__file__).resolve().parent.parent / "tests" / "data"
    convert_turtle = partial(convert, path=datapath / "turtlebot")
    convert_screws = partial(convert, path=datapath / "screw")

    for f in (convert_screws, convert_turtle,):
        benchmark_function(
            function_to_benchmark=f,
            number_of_runs=250,
        )
