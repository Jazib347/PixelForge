# Sharpen performance on a Linux test machine

The 1537 × 1025 RGB test image used pixels ((x + 2y) mod 256, (7x + y) mod 256,
(x XOR y) mod 256). This run used the integrated C++ code at c9767d1 with
g++ -O1, tile size 64 and nine CPUs visible to the process. CPU quota was
unavailable. These measurements are local, not a Codespaces performance guarantee.

| Workers | Timed processing samples (ms) | Median (ms) | Speedup |
| ---: | --- | ---: | ---: |
| 1 | 54.667, 55.552, 49.499 | 54.667 | 1.00× |
| 2 | 59.834, 67.511, 72.267 | 67.511 | 0.81× |
| 4 | 46.346, 35.451, 33.115 | 35.451 | 1.54× |
| 8 | 21.768, 38.803, 31.380 | 31.380 | 1.74× |

Each configuration used one untimed warm-up and three timed runs. All 16
decoded images matched. Eight workers had the lowest median here. Two
workers were slower than one, and the timings varied considerably. Repeat
on the target machine before choosing a worker count.

```mermaid
xychart-beta
    title "Speedup relative to one worker"
    x-axis "Workers" [1, 2, 4, 8]
    y-axis "Speedup" 0 --> 2
    bar [1, 0.81, 1.54, 1.74]
```

Run `bash scripts/benchmark.sh sample.png sharpen 64 out/measurements`
after building the core and installing Pillow. Use an empty output directory.
The script writes decoded-check inputs, benchmark.csv, machine.json and
speedup.png. Each ratio is the one-worker median divided by the current median.
