"""Runs the three demo scenarios and saves a transcript for each under runs/.
Usage:  python run_samples.py
"""
from autofix.cli import main

SCENARIOS = [
    ("Fix buggy_average.py so that all of its checks pass.", []),
    ("buggy_wordcount.py crashes and also returns wrong results. Make it work.", []),
    ("Fix buggy_inventory.py so that all of its checks pass.", ["--inject-failure", "run_python:1"]),
]

for goal, extra in SCENARIOS:
    print("\n" + "=" * 70)
    main([goal, "--workdir", "samples", *extra])
