"""Repeat the steering sweep on Linux and keep the measurements separately."""

import argparse
import csv
import subprocess
import tempfile
import time
from pathlib import Path


def measure(program, birds, raw):
    command = [
        program,
        "--seed",
        "9801",
        "--warmup",
        "60",
        "--ticks",
        "1800",
        "--birds",
        str(birds),
        "--samples",
        raw,
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as proc:
        peak = 0
        status = Path(f"/proc/{proc.pid}/status")
        while proc.poll() is None:
            try:
                for line in status.read_text().splitlines():
                    if line.startswith("VmHWM:"):
                        peak = max(peak, int(line.split()[1]))
            except (FileNotFoundError, ProcessLookupError):
                pass
            time.sleep(0.1)
        if proc.returncode or not peak:
            raise RuntimeError(f"could not measure {birds} birds")
        names, row = csv.reader(proc.stdout)
    values = list(map(int, raw.read_text().splitlines()))
    if len(values) != 1800:
        raise ValueError("incomplete timing series")
    return names, row, peak, values


def sweep(program, directory):
    directory.mkdir()
    durations = {}
    with (
        tempfile.TemporaryDirectory() as temp,
        (directory / "ticks.csv").open("w") as fp,
    ):
        output = csv.writer(fp, lineterminator="\n")
        for run in range(1, 4):
            for birds in (1024, 2048, 4096, 8192, 8193, 100000):
                names, row, peak, values = measure(program, birds, Path(temp) / "ns")
                if not durations:
                    output.writerow(["run", *names, "peak_rss_kib"])
                durations[f"{birds}_{run}"] = values
                output.writerow([run, *row, peak])
                fp.flush()
    with (directory / "durations.csv").open("w") as fp:
        output = csv.writer(fp, lineterminator="\n")
        output.writerow(durations)
        output.writerows(zip(*durations.values(), strict=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("directory", type=Path, help="new directory for both CSV files")
    args = parser.parse_args()
    sweep(args.program.resolve(), args.directory)
