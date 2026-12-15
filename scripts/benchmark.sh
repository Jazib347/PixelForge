#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Usage: $0 INPUT_IMAGE FILTER TILE_SIZE OUTPUT_DIRECTORY" >&2
  exit 2
fi

input=$(realpath "$1")
filter=$2
tile_size=$3
output_dir=$(mkdir -p "$4" && cd "$4" && pwd)
binary=${PIXELFORGE_BINARY:-"$(cd "$(dirname "$0")/.." && pwd)/os-core/pixelforge"}

if [[ ! -x "$binary" ]]; then
  echo "Core executable is missing or not executable: $binary" >&2
  exit 1
fi
if [[ ! -f "$input" ]]; then
  echo "Input image is not a regular file: $input" >&2
  exit 1
fi
if [[ ! "$tile_size" =~ ^[1-9][0-9]*$ ]]; then
  echo "Tile size must be a positive integer" >&2
  exit 2
fi

echo "Machine: $(uname -a)"
echo "CPU: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | xargs || true)"
echo "Compiler: $(${CXX:-g++} --version | head -n1)"
echo "Input: $input"
echo "Filter: $filter; tile size: $tile_size"
echo "Timing boundary: core-reported processing_ms (tile dispatch through idle completion)"

for threads in 1 4; do
  samples=()
  for run in 0 1 2 3; do
    output="$output_dir/${filter}-${threads}-${run}.png"
    summary=$("$binary" --input "$input" --output "$output" --filter "$filter" \
      --threads "$threads" --tile-size "$tile_size")
    if (( run == 0 )); then
      printf 'Warm-up (%s workers): %s\n' "$threads" "$summary"
    else
      milliseconds=$(awk '{print $(NF-1)}' <<<"$summary")
      samples+=("$milliseconds")
    fi
  done
  median=$(printf '%s\n' "${samples[@]}" | sort -n | awk 'NR==2 {a=$1} NR==3 {b=$1} END {printf "%.3f", (a+b)/2}')
  printf 'workers=%s samples_ms=%s median_ms=%s\n' "$threads" "${samples[*]}" "$median"
  if [[ "$threads" == 1 ]]; then t1=$median; else t4=$median; fi
done
python3 -c 'from PIL import Image; import sys; a=Image.open(sys.argv[1]).convert("RGB"); b=Image.open(sys.argv[2]).convert("RGB"); assert a.size == b.size and a.tobytes() == b.tobytes(), "decoded outputs differ"; print("Decoded one/four-worker outputs match")' \
  "$output_dir/${filter}-1-3.png" "$output_dir/${filter}-4-3.png"
awk -v one="$t1" -v four="$t4" 'BEGIN { if (four > 0) printf "T1/T4=%.3fx\n", one/four; else print "T1/T4=undefined (zero median)" }'
