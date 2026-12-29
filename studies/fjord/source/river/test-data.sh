#!/usr/bin/env bash
# Build the three inputs read by the Node suite without Blender or landscape assets.
set -euo pipefail
cd "$(dirname "$0")/../.."

# Never replace an artist's working drafts.
mkdir drafts
g++ -std=c++20 -O3 -ffast-math -fopenmp source/steer.cpp -o drafts/steer
python3 source/path.py
OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}" drafts/steer drafts/wide-guides.bin drafts/wide-flight.bin
python3 source/flight_cache.py
python3 source/encounter.py
python3 source/river/traces.py
python3 source/plumage.py
python3 source/river/schools.py
python3 source/river/sprigs.py
