import argparse
import re
from pathlib import Path

from engine import check_log


def verify(report):
    stages = re.findall(
        r"InternalLoadLibrary: '(?:Lookout|CascadeRuntime)'|"
        r"LogInit: XR: Instanced Stereo Rendering|LogEngine: Initializing Engine",
        report,
    )
    if stages != [
        "InternalLoadLibrary: 'Lookout'",
        "InternalLoadLibrary: 'CascadeRuntime'",
        "LogInit: XR: Instanced Stereo Rendering",
        "InternalLoadLibrary: 'CascadeRuntime'",
        "LogEngine: Initializing Engine",
    ]:
        raise ValueError("Check the Cascade runtime load order in a graphical launch")
    if "LogLoad: (Engine Initialization) Total time:" not in report:
        raise ValueError("Engine initialization did not finish")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("logs", type=Path, nargs="+")
    args = parser.parse_args()
    for log in args.logs:
        verify(check_log(log))
    print(f"Verified the Cascade preload in {len(args.logs)} graphical launches")


if __name__ == "__main__":
    main()
