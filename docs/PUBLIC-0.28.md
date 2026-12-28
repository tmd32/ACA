# ACA 0.28 · Repeated patterns with byte offsets

[한국어](PUBLIC-0.28.ko.md) · [Interactive results](PUBLIC-0.28.html) · [Method](SHIFTS.md) · [CSV](results/public-0.28.csv) · [All observations](results/public-0.28.json)

The three new views of the same music collection test full MIDI files, pitches and velocities. Each view restores a different input. Keep their totals separate. Single-stream comparisons count the entire ACA archive including names and integrity data. Direct XZ and Zstd compress just the file contents.

## Size and speed of 0.28 Deep

| Suite | Method | Input B | Stored B | Of input | Files MiB/s | Memory MiB/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Pitch | 0.28 Deep | 2,576,031 | 657,603 | 25.53% | 94.73 | 146.09 |
| Pitch | 0.27 Deep | 2,576,031 | 713,113 | 27.68% | 64.99 | 83.92 |
| Pitch | 0.28 Balanced | 2,576,031 | 772,215 | 29.98% | 168.78 | 430.92 |
| Pitch | 0.28 Fast | 2,576,031 | 772,215 | 29.98% | 170.22 | 453.34 |
| Pitch | 0.28 Balanced + phrases + shifts | 2,576,031 | 662,820 | 25.73% | 105.59 | 171.20 |
| Pitch | XZ 9e | 2,576,031 | 719,480 | 27.93% | 70.12 | 80.48 |
| Pitch | Zstd 22 | 2,576,031 | 771,767 | 29.96% | 254.48 | 414.65 |
| Pitch | Zstd 6 | 2,576,031 | 846,743 | 32.87% | 296.17 | 537.19 |
| Velocity | 0.28 Deep | 2,576,031 | 349,155 | 13.55% | 94.19 | 149.65 |
| Velocity | 0.27 Deep | 2,576,031 | 349,155 | 13.55% | 94.30 | 145.10 |
| Velocity | 0.28 Balanced | 2,576,031 | 394,738 | 15.32% | 175.44 | 440.49 |
| Velocity | 0.28 Fast | 2,576,031 | 398,380 | 15.46% | 186.10 | 565.24 |
| Velocity | 0.28 Balanced + phrases + shifts | 2,576,031 | 369,138 | 14.33% | 126.92 | 239.22 |
| Velocity | XZ 9e | 2,576,031 | 354,856 | 13.78% | 109.93 | 132.71 |
| Velocity | Zstd 22 | 2,576,031 | 397,920 | 15.45% | 329.32 | 607.88 |
| Velocity | Zstd 6 | 2,576,031 | 435,585 | 16.91% | 337.69 | 594.99 |
| MIDI | 0.28 Deep | 22,743,771 | 3,805,844 | 16.73% | 124.88 | 138.11 |
| MIDI | 0.27 Deep | 22,743,771 | 3,805,844 | 16.73% | 122.25 | 138.16 |
| MIDI | 0.28 Balanced | 22,743,771 | 3,805,844 | 16.73% | 122.78 | 135.84 |
| MIDI | 0.28 Fast | 22,743,771 | 4,505,789 | 19.81% | 361.01 | 499.87 |
| MIDI | 0.28 Balanced + phrases + shifts | 22,743,771 | 3,805,844 | 16.73% | 123.57 | 138.43 |
| MIDI | XZ 9e | 22,743,771 | 3,805,524 | 16.73% | 119.71 | 128.77 |
| MIDI | Zstd 22 | 22,743,771 | 4,505,294 | 19.81% | 406.52 | 491.05 |
| MIDI | Zstd 6 | 22,743,771 | 5,600,256 | 24.62% | 465.13 | 589.38 |

The next table gives relative changes for 0.28 Deep. Smaller archives have a negative change, faster readers a positive one. The general suite also has a separate breakdown below excluding its largest file, enwik9.

| Input | Reference | Size change | File rate | Memory rate |
| --- | --- | ---: | ---: | ---: |
| Pitch | 0.27 Deep | -7.78% | +45.77% | +74.08% |
| Pitch | XZ 9e | -8.60% | +35.09% | +81.53% |
| Pitch | Zstd 22 | -14.79% | -62.77% | -64.77% |
| Velocity | 0.27 Deep | +0.00% | -0.13% | +3.14% |
| Velocity | XZ 9e | -1.61% | -14.32% | +12.76% |
| Velocity | Zstd 22 | -12.25% | -71.40% | -75.38% |
| MIDI | 0.27 Deep | +0.00% | +2.15% | -0.04% |
| MIDI | XZ 9e | +0.01% | +4.31% | +7.25% |
| MIDI | Zstd 22 | -15.53% | -69.28% | -71.88% |
| Generated | 0.27 Deep | -19.40% | +100.76% | +183.45% |
| Generated | XZ 9e | -30.38% | +340.96% | +691.54% |
| Generated | Zstd 22 | -30.16% | -56.50% | -63.16% |
| Separate files | 0.27 Deep | -1.35% | +15.43% | +18.05% |
| Separate files | XZ 9e | -8.01% | +49.10% | +50.36% |
| Separate files | Zstd 22 | -11.54% | -57.82% | -64.21% |
| One bundle | 0.27 Deep | -3.06% | +100.62% | +23.26% |
| One bundle | TAR + XZ 9e | -6.31% | +185.88% | +47.95% |
| One bundle | TAR + Zstd 22 | -9.87% | -35.65% | -64.86% |
| Earlier texts | 0.27 Deep | +0.00% | +2.79% | +0.53% |
| Earlier texts | XZ 9e | -12.94% | +41.36% | +79.76% |
| Earlier texts | Zstd 22 | -14.49% | -60.32% | -61.87% |
| Histories | 0.27 Deep | +0.00% | +0.31% | +0.71% |
| Histories | TAR + XZ 9e | -23.96% | +20.65% | +19.69% |
| Histories | TAR + Zstd 22 | -26.88% | -21.40% | -64.33% |
| General | 0.27 Deep | +0.00% | -0.84% | -0.52% |
| General | TAR + XZ 9e | -10.63% | +229.34% | +48.76% |
| General | TAR + Zstd 22 | -13.28% | -5.24% | -67.45% |

## Where translated copies were chosen

AC24 checks for runs that repeat with one offset. For example, adding three to 10, 11, 15 produces 13, 14, 18. The reader can reconstruct the sequence from a distance, length and offset. The encoder accepts it only when the complete candidate beats the ordinary group payload. Deep searches automatically. Balanced and Fast keep their existing defaults. The additional Balanced profile opts into phrases and shifts.

Isolation counts files grouped separately. Repricing measures bytes saved over a first translated path. Group gain measures savings against the previous ordinary candidate on the same bytes. These figures overlap. Isolation can change group boundaries, so use complete archives for release comparisons.

| Suite | Profile | Isolated files | Groups | Tried | Used | Tables B | Repriced picks | Repricing gain B | Group gain B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pitch | 0.28 Deep | 1 | 3 | 2 | 2 | 9,672 | 2 | 6,705 | 55,510 |
| Pitch | 0.28 Balanced + phrases + shifts | 1 | 3 | 2 | 2 | 9,672 | 2 | 6,705 | 109,395 |
| Velocity | 0.28 Deep | 0 | 3 | 1 | 0 | 0 | 0 | 0 | 0 |
| Velocity | 0.28 Balanced + phrases + shifts | 0 | 3 | 1 | 1 | 7,517 | 1 | 6,423 | 25,600 |
| MIDI | 0.28 Deep | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| MIDI | 0.28 Balanced + phrases + shifts | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| Generated | 0.28 Deep | 2 | 4 | 2 | 2 | 3,816 | 2 | 4,451 | 592,338 |
| Generated | 0.28 Balanced + phrases + shifts | 2 | 4 | 2 | 2 | 3,816 | 2 | 4,451 | 621,890 |
| Separate files | 0.28 Deep | 1 | 4 | 1 | 1 | 45,381 | 1 | 209,967 | 476,607 |
| Separate files | 0.28 Balanced + phrases + shifts | 1 | 4 | 1 | 1 | 45,381 | 1 | 209,967 | 1,305,608 |
| One bundle | 0.28 Deep | 1 | 4 | 1 | 1 | 45,381 | 1 | 209,967 | 476,607 |
| One bundle | 0.28 Balanced + phrases + shifts | 1 | 4 | 1 | 1 | 45,381 | 1 | 209,967 | 1,305,608 |
| Earlier texts | 0.28 Deep | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Earlier texts | 0.28 Balanced + phrases + shifts | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Histories | 0.28 Deep | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 |
| Histories | 0.28 Balanced + phrases + shifts | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 |
| General | 0.28 Deep | 0 | 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| General | 0.28 Balanced + phrases + shifts | 0 | 30 | 0 | 0 | 0 | 0 | 0 | 0 |

## Wins on the new inputs

Count each partition or synthetic control once. Ties are excluded from wins. The three metrics are size, file restore rate and memory restore rate.

| Suite | ACA | Reference | Smaller | Faster files | Faster memory | Size + files | Size + memory | All three |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pitch | 0.28 Deep | 0.27 Deep | 2/3 | 2/3 | 3/3 | 2/3 | 2/3 | 2/3 |
| Pitch | 0.28 Deep | XZ 9e | 3/3 | 2/3 | 3/3 | 2/3 | 3/3 | 2/3 |
| Pitch | 0.28 Deep | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Deep | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced | 0.27 Balanced | 0/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced | XZ 9e | 0/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced | Zstd 22 | 0/3 | 0/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Fast | 0.27 Fast | 0/3 | 2/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Fast | XZ 9e | 0/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Fast | Zstd 22 | 0/3 | 0/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Fast | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced + phrases + shifts | 0.27 Balanced + phrases | 2/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced + phrases + shifts | XZ 9e | 2/3 | 2/3 | 3/3 | 1/3 | 2/3 | 1/3 |
| Pitch | 0.28 Balanced + phrases + shifts | Zstd 22 | 2/3 | 0/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Pitch | 0.28 Balanced + phrases + shifts | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Deep | 0.27 Deep | 0/3 | 1/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Deep | XZ 9e | 2/3 | 0/3 | 3/3 | 0/3 | 2/3 | 0/3 |
| Velocity | 0.28 Deep | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Deep | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced | 0.27 Balanced | 0/3 | 1/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced | XZ 9e | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced | Zstd 22 | 1/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Fast | 0.27 Fast | 0/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Fast | XZ 9e | 0/3 | 2/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Fast | Zstd 22 | 0/3 | 0/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Fast | Zstd 6 | 3/3 | 0/3 | 1/3 | 0/3 | 1/3 | 0/3 |
| Velocity | 0.28 Balanced + phrases + shifts | 0.27 Balanced + phrases | 1/3 | 2/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced + phrases + shifts | XZ 9e | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced + phrases + shifts | Zstd 22 | 2/3 | 0/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Velocity | 0.28 Balanced + phrases + shifts | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Deep | 0.27 Deep | 0/3 | 3/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Deep | XZ 9e | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Deep | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Deep | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced | 0.27 Balanced | 0/3 | 1/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced | XZ 9e | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Fast | 0.27 Fast | 0/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Fast | XZ 9e | 0/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Fast | Zstd 22 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Fast | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced + phrases + shifts | 0.27 Balanced + phrases | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced + phrases + shifts | XZ 9e | 0/3 | 1/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced + phrases + shifts | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| MIDI | 0.28 Balanced + phrases + shifts | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Generated | 0.28 Deep | 0.27 Deep | 2/4 | 3/4 | 2/4 | 2/4 | 2/4 | 2/4 |
| Generated | 0.28 Deep | XZ 9e | 3/4 | 3/4 | 4/4 | 3/4 | 3/4 | 3/4 |
| Generated | 0.28 Deep | Zstd 22 | 3/4 | 0/4 | 1/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Deep | Zstd 6 | 2/4 | 0/4 | 1/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Balanced | 0.27 Balanced | 0/4 | 4/4 | 3/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Balanced | XZ 9e | 2/4 | 3/4 | 4/4 | 2/4 | 2/4 | 2/4 |
| Generated | 0.28 Balanced | Zstd 22 | 1/4 | 0/4 | 2/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Balanced | Zstd 6 | 2/4 | 0/4 | 2/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Fast | 0.27 Fast | 0/4 | 2/4 | 2/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Fast | XZ 9e | 2/4 | 3/4 | 4/4 | 2/4 | 2/4 | 2/4 |
| Generated | 0.28 Fast | Zstd 22 | 0/4 | 0/4 | 4/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Fast | Zstd 6 | 2/4 | 0/4 | 3/4 | 0/4 | 1/4 | 0/4 |
| Generated | 0.28 Balanced + phrases + shifts | 0.27 Balanced + phrases | 2/4 | 3/4 | 2/4 | 1/4 | 1/4 | 1/4 |
| Generated | 0.28 Balanced + phrases + shifts | XZ 9e | 3/4 | 3/4 | 4/4 | 3/4 | 3/4 | 3/4 |
| Generated | 0.28 Balanced + phrases + shifts | Zstd 22 | 2/4 | 0/4 | 2/4 | 0/4 | 0/4 | 0/4 |
| Generated | 0.28 Balanced + phrases + shifts | Zstd 6 | 2/4 | 0/4 | 2/4 | 0/4 | 0/4 | 0/4 |

## Pitch

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 772,215 | 29.98% | 159.44 | 405.14 | 15.41 |
| 0.28 Balanced | 772,215 | 29.98% | 168.78 | 430.92 | 14.56 |
| 0.27 Fast | 772,215 | 29.98% | 159.12 | 438.70 | 15.44 |
| 0.28 Fast | 772,215 | 29.98% | 170.22 | 453.34 | 14.43 |
| 0.27 Deep | 713,113 | 27.68% | 64.99 | 83.92 | 37.80 |
| 0.28 Deep | 657,603 | 25.53% | 94.73 | 146.09 | 25.93 |
| 0.27 Balanced + phrases | 772,215 | 29.98% | 174.82 | 439.98 | 14.05 |
| 0.28 Balanced + phrases + shifts | 662,820 | 25.73% | 105.59 | 171.20 | 23.27 |
| TAR + Zstd 6 | 847,219 | 32.89% | 62.19 | 480.79 | 39.50 |
| TAR + Zstd 22 | 771,630 | 29.95% | 61.95 | 423.58 | 39.66 |
| TAR + XZ 9e | 719,836 | 27.94% | 39.14 | 79.09 | 62.76 |
| Zstd 6 | 846,743 | 32.87% | 296.17 | 537.19 | 8.29 |
| Zstd 22 | 771,767 | 29.96% | 254.48 | 414.65 | 9.65 |
| XZ 9e | 719,480 | 27.93% | 70.12 | 80.48 | 35.03 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 75,705 | 72,573 | 76,460 | -5.08% | 57.72 | 56.80 | 142.30 | 83.39 |
| validation | 226,912 | 63,103 | 63,103 | 63,588 | -0.76% | 41.06 | 52.70 | 78.28 | 76.29 |
| train | 2,069,678 | 574,305 | 521,927 | 579,432 | -9.92% | 123.01 | 75.24 | 162.07 | 80.58 |

## Velocity

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 394,738 | 15.32% | 174.93 | 439.02 | 14.04 |
| 0.28 Balanced | 394,738 | 15.32% | 175.44 | 440.49 | 14.00 |
| 0.27 Fast | 398,380 | 15.46% | 196.40 | 563.40 | 12.51 |
| 0.28 Fast | 398,380 | 15.46% | 186.10 | 565.24 | 13.20 |
| 0.27 Deep | 349,155 | 13.55% | 94.30 | 145.10 | 26.05 |
| 0.28 Deep | 349,155 | 13.55% | 94.19 | 149.65 | 26.08 |
| 0.27 Balanced + phrases | 394,738 | 15.32% | 164.39 | 471.86 | 14.94 |
| 0.28 Balanced + phrases + shifts | 369,138 | 14.33% | 126.92 | 239.22 | 19.36 |
| TAR + Zstd 6 | 435,308 | 16.90% | 65.53 | 642.24 | 37.49 |
| TAR + Zstd 22 | 397,832 | 15.44% | 67.05 | 630.39 | 36.64 |
| TAR + XZ 9e | 354,556 | 13.76% | 47.92 | 132.41 | 51.27 |
| Zstd 6 | 435,585 | 16.91% | 337.69 | 594.99 | 7.27 |
| Zstd 22 | 397,920 | 15.45% | 329.32 | 607.88 | 7.46 |
| XZ 9e | 354,856 | 13.78% | 109.93 | 132.71 | 22.35 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 35,232 | 35,232 | 35,136 | +0.27% | 62.29 | 85.62 | 156.61 | 148.86 |
| validation | 226,912 | 29,707 | 29,707 | 29,964 | -0.86% | 49.21 | 77.83 | 161.52 | 131.76 |
| train | 2,069,678 | 284,216 | 284,216 | 289,756 | -1.91% | 113.39 | 119.95 | 147.58 | 130.90 |

## MIDI

Logical input 22,743,771 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 3,805,844 | 16.73% | 123.45 | 137.37 | 175.70 |
| 0.28 Balanced | 3,805,844 | 16.73% | 122.78 | 135.84 | 176.66 |
| 0.27 Fast | 4,505,789 | 19.81% | 366.26 | 500.35 | 59.22 |
| 0.28 Fast | 4,505,789 | 19.81% | 361.01 | 499.87 | 60.08 |
| 0.27 Deep | 3,805,844 | 16.73% | 122.25 | 138.16 | 177.43 |
| 0.28 Deep | 3,805,844 | 16.73% | 124.88 | 138.11 | 173.69 |
| 0.27 Balanced + phrases | 3,805,844 | 16.73% | 124.66 | 137.88 | 174.00 |
| 0.28 Balanced + phrases + shifts | 3,805,844 | 16.73% | 123.57 | 138.43 | 175.53 |
| TAR + Zstd 6 | 5,600,004 | 24.62% | 352.14 | 581.50 | 61.60 |
| TAR + Zstd 22 | 4,504,876 | 19.81% | 309.00 | 485.24 | 70.19 |
| TAR + XZ 9e | 3,806,152 | 16.73% | 113.67 | 128.72 | 190.82 |
| Zstd 6 | 5,600,256 | 24.62% | 465.13 | 589.38 | 46.63 |
| Zstd 22 | 4,505,294 | 19.81% | 406.52 | 491.05 | 53.36 |
| XZ 9e | 3,805,524 | 16.73% | 119.71 | 128.77 | 181.18 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 2,310,707 | 380,370 | 380,370 | 380,276 | +0.02% | 112.53 | 115.71 | 140.05 | 126.97 |
| validation | 2,102,396 | 357,584 | 357,584 | 357,484 | +0.03% | 112.06 | 114.54 | 136.37 | 126.03 |
| train | 18,330,668 | 3,067,890 | 3,067,890 | 3,067,764 | +0.00% | 128.34 | 120.87 | 138.07 | 129.32 |

## Generated

Logical input 4,194,304 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 3,083,027 | 73.51% | 201.65 | 666.53 | 19.84 |
| 0.28 Balanced | 3,083,027 | 73.51% | 213.86 | 650.22 | 18.70 |
| 0.27 Fast | 3,523,289 | 84.00% | 222.33 | 889.96 | 17.99 |
| 0.28 Fast | 3,523,289 | 84.00% | 221.81 | 887.45 | 18.03 |
| 0.27 Deep | 3,052,746 | 72.78% | 79.72 | 103.12 | 50.18 |
| 0.28 Deep | 2,460,408 | 58.66% | 160.04 | 292.31 | 24.99 |
| 0.27 Balanced + phrases | 3,083,027 | 73.51% | 208.26 | 648.13 | 19.21 |
| 0.28 Balanced + phrases + shifts | 2,461,137 | 58.68% | 163.46 | 311.10 | 24.47 |
| TAR + Zstd 6 | 3,661,334 | 87.29% | 84.22 | 917.43 | 47.50 |
| TAR + Zstd 22 | 3,523,785 | 84.01% | 81.47 | 802.25 | 49.10 |
| TAR + XZ 9e | 3,536,240 | 84.31% | 28.41 | 35.91 | 140.78 |
| Zstd 6 | 3,665,102 | 87.38% | 382.54 | 892.48 | 10.46 |
| Zstd 22 | 3,522,759 | 83.99% | 367.88 | 793.35 | 10.87 |
| XZ 9e | 3,534,128 | 84.26% | 36.29 | 36.93 | 110.21 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed offsets | 1,048,576 | 326,282 | 69,776 | 790,348 | -91.17% | 221.87 | 29.40 | 570.13 | 29.66 |
| Perturbed offsets | 1,048,576 | 890,980 | 555,148 | 890,896 | -37.69% | 90.07 | 27.48 | 113.18 | 27.86 |
| 64 random symbols | 1,048,576 | 786,763 | 786,763 | 804,196 | -2.17% | 183.07 | 26.77 | 378.79 | 26.52 |
| 256 random symbols | 1,048,576 | 1,048,721 | 1,048,721 | 1,048,688 | +0.00% | 255.04 | 409.42 | 2,197.80 | 1,007.86 |

## Separate files

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 37,597,218 | 17.93% | 305.67 | 441.61 | 654.30 |
| 0.28 Balanced | 37,597,218 | 17.93% | 299.18 | 439.12 | 668.48 |
| 0.27 Fast | 38,710,301 | 18.46% | 293.80 | 440.80 | 680.74 |
| 0.28 Fast | 38,710,301 | 18.46% | 300.02 | 438.31 | 666.62 |
| 0.27 Deep | 35,182,445 | 16.78% | 147.34 | 189.52 | 1,357.41 |
| 0.28 Deep | 34,705,838 | 16.55% | 170.07 | 223.73 | 1,175.97 |
| 0.27 Balanced + phrases | 36,461,742 | 17.39% | 243.33 | 344.79 | 821.91 |
| 0.28 Balanced + phrases + shifts | 35,156,134 | 16.76% | 183.48 | 245.56 | 1,090.05 |
| TAR + Zstd 6 | 48,300,141 | 23.03% | 661.24 | 669.09 | 302.46 |
| TAR + Zstd 22 | 39,236,688 | 18.71% | 554.51 | 625.50 | 360.68 |
| TAR + XZ 9e | 37,726,896 | 17.99% | 140.36 | 149.21 | 1,424.88 |
| Zstd 6 | 48,297,708 | 23.03% | 432.44 | 673.92 | 462.50 |
| Zstd 22 | 39,234,414 | 18.71% | 403.21 | 625.10 | 496.02 |
| XZ 9e | 37,727,844 | 17.99% | 114.06 | 148.79 | 1,753.41 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 52,428,800 | 9,065,172 | 9,065,172 | 10,450,292 | -13.25% | 201.34 | 115.14 | 260.15 | 161.80 |
| Source code | 52,428,800 | 7,847,880 | 7,847,880 | 8,372,116 | -6.26% | 185.96 | 127.08 | 250.09 | 167.54 |
| DBLP XML | 52,428,800 | 5,017,947 | 5,017,947 | 5,610,332 | -10.56% | 220.72 | 173.27 | 311.48 | 239.86 |
| Pitch values | 52,428,800 | 13,251,446 | 12,774,839 | 13,295,104 | -3.91% | 115.68 | 78.48 | 146.50 | 94.65 |

## One bundle

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 38,464,067 | 18.34% | 572.22 | 409.27 | 349.52 |
| 0.28 Balanced | 38,464,067 | 18.34% | 583.00 | 416.02 | 343.05 |
| 0.27 Fast | 38,587,261 | 18.40% | 702.93 | 380.25 | 284.52 |
| 0.28 Fast | 38,587,261 | 18.40% | 709.63 | 379.77 | 281.84 |
| 0.27 Deep | 36,452,155 | 17.38% | 203.36 | 154.91 | 983.48 |
| 0.28 Deep | 35,337,265 | 16.85% | 407.98 | 190.94 | 490.22 |
| 0.27 Balanced + phrases | 37,835,721 | 18.04% | 464.14 | 351.48 | 430.90 |
| 0.28 Balanced + phrases + shifts | 35,785,488 | 17.06% | 427.49 | 208.74 | 467.84 |
| TAR + Zstd 6 | 48,296,108 | 23.03% | 752.39 | 605.39 | 265.82 |
| TAR + Zstd 22 | 39,205,740 | 18.69% | 634.01 | 543.33 | 315.45 |
| TAR + XZ 9e | 37,715,484 | 17.98% | 142.71 | 129.06 | 1,401.43 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Four-file bundle | 209,715,200 | 36,452,155 | 35,337,265 | 37,715,484 | -6.31% | 407.98 | 142.71 | 190.94 | 129.06 |

### Separate archives and a bundle of the same four files

Bundling changes both shared history and startup costs. The separate totals are the reference.

| Method | Separate B | Bundle B | Δ | Files each | Files bundle | Δ | Memory each | Memory bundle | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 37,597,218 | 38,464,067 | +2.31% | 305.67 | 572.22 | +87.20% | 441.61 | 409.27 | -7.32% |
| 0.28 Balanced | 37,597,218 | 38,464,067 | +2.31% | 299.18 | 583.00 | +94.86% | 439.12 | 416.02 | -5.26% |
| 0.27 Fast | 38,710,301 | 38,587,261 | -0.32% | 293.80 | 702.93 | +139.26% | 440.80 | 380.25 | -13.74% |
| 0.28 Fast | 38,710,301 | 38,587,261 | -0.32% | 300.02 | 709.63 | +136.52% | 438.31 | 379.77 | -13.36% |
| 0.27 Deep | 35,182,445 | 36,452,155 | +3.61% | 147.34 | 203.36 | +38.02% | 189.52 | 154.91 | -18.26% |
| 0.28 Deep | 34,705,838 | 35,337,265 | +1.82% | 170.07 | 407.98 | +139.89% | 223.73 | 190.94 | -14.65% |
| 0.27 Balanced + phrases | 36,461,742 | 37,835,721 | +3.77% | 243.33 | 464.14 | +90.74% | 344.79 | 351.48 | +1.94% |
| 0.28 Balanced + phrases + shifts | 35,156,134 | 35,785,488 | +1.79% | 183.48 | 427.49 | +132.99% | 245.56 | 208.74 | -14.99% |
| TAR + Zstd 6 | 48,300,141 | 48,296,108 | -0.01% | 661.24 | 752.39 | +13.78% | 669.09 | 605.39 | -9.52% |
| TAR + Zstd 22 | 39,236,688 | 39,205,740 | -0.08% | 554.51 | 634.01 | +14.34% | 625.50 | 543.33 | -13.14% |
| TAR + XZ 9e | 37,726,896 | 37,715,484 | -0.03% | 140.36 | 142.71 | +1.67% | 149.21 | 129.06 | -13.51% |

## Earlier texts

Logical input 14,541,373 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 3,584,520 | 24.65% | 190.94 | 337.06 | 72.63 |
| 0.28 Balanced | 3,584,520 | 24.65% | 194.87 | 345.68 | 71.16 |
| 0.27 Fast | 3,739,525 | 25.72% | 190.21 | 349.15 | 72.91 |
| 0.28 Fast | 3,709,074 | 25.51% | 185.76 | 344.30 | 74.66 |
| 0.27 Deep | 3,329,280 | 22.90% | 122.44 | 177.60 | 113.27 |
| 0.28 Deep | 3,329,280 | 22.90% | 125.85 | 178.55 | 110.19 |
| 0.27 Balanced + phrases | 3,462,632 | 23.81% | 161.95 | 266.27 | 85.63 |
| 0.28 Balanced + phrases + shifts | 3,462,632 | 23.81% | 163.30 | 263.42 | 84.92 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 99.48 | 463.84 | 139.40 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 102.71 | 468.63 | 135.02 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 60.76 | 99.03 | 228.25 |
| Zstd 6 | 4,487,753 | 30.86% | 300.27 | 470.74 | 46.18 |
| Zstd 22 | 3,893,571 | 26.78% | 317.17 | 468.27 | 43.72 |
| XZ 9e | 3,824,020 | 26.30% | 89.03 | 99.32 | 155.76 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean KAIST | 2,698,954 | 606,634 | 606,634 | 710,696 | -14.64% | 147.31 | 93.29 | 185.28 | 104.15 |
| Korean GSD | 496,817 | 151,206 | 151,206 | 174,704 | -13.45% | 84.00 | 64.02 | 195.96 | 75.71 |
| Japanese GSD | 809,626 | 233,408 | 233,408 | 271,444 | -14.01% | 111.55 | 71.20 | 216.95 | 78.90 |
| Chinese GSD | 446,122 | 167,859 | 167,859 | 190,324 | -11.80% | 75.06 | 54.22 | 186.77 | 58.62 |
| Russian GSD | 813,539 | 173,606 | 173,606 | 194,616 | -10.80% | 120.03 | 88.80 | 258.63 | 111.05 |
| English EWT | 1,008,492 | 291,095 | 291,095 | 326,360 | -10.81% | 93.65 | 71.22 | 131.05 | 80.66 |
| German GSD | 1,614,383 | 503,339 | 503,339 | 545,164 | -7.67% | 96.16 | 73.52 | 120.68 | 82.01 |
| Vietnamese VTB | 132,648 | 36,322 | 36,322 | 40,180 | -9.60% | 32.76 | 46.82 | 141.25 | 78.66 |
| bible.txt | 4,047,392 | 737,126 | 737,126 | 885,680 | -16.77% | 175.61 | 112.19 | 210.70 | 119.29 |
| world192.txt | 2,473,400 | 428,685 | 428,685 | 484,852 | -11.58% | 148.37 | 108.25 | 178.52 | 118.19 |

## Histories

Logical input 65,801,445 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 3,686,060 | 5.60% | 269.56 | 524.48 | 232.80 |
| 0.28 Balanced | 3,686,060 | 5.60% | 265.65 | 514.87 | 236.22 |
| 0.27 Fast | 4,753,305 | 7.22% | 241.89 | 426.52 | 259.42 |
| 0.28 Fast | 4,753,305 | 7.22% | 239.78 | 418.44 | 261.71 |
| 0.27 Deep | 3,481,816 | 5.29% | 207.86 | 331.27 | 301.90 |
| 0.28 Deep | 3,481,816 | 5.29% | 208.51 | 333.62 | 300.96 |
| 0.27 Balanced + phrases | 3,626,586 | 5.51% | 254.13 | 469.19 | 246.93 |
| 0.28 Balanced + phrases + shifts | 3,626,586 | 5.51% | 252.24 | 469.04 | 248.78 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 250.81 | 595.07 | 250.20 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 265.29 | 935.24 | 236.54 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 172.82 | 278.73 | 363.11 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C | 42,884,251 | 1,844,738 | 1,844,738 | 1,919,584 | -3.90% | 299.67 | 401.59 | 434.25 | 387.96 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 128.08 | 77.21 | 400.66 | 477.39 |
| ICU resources | 3,279,984 | 365,499 | 365,499 | 366,764 | -0.34% | 96.23 | 59.91 | 167.49 | 144.97 |
| UnicodeData | 7,901,059 | 179,174 | 179,174 | 185,092 | -3.20% | 352.49 | 284.39 | 520.50 | 452.97 |
| Time zone text | 3,360,164 | 229,214 | 229,214 | 237,752 | -3.59% | 144.79 | 83.82 | 363.02 | 256.63 |
| Time zone .tar.gz | 1,803,305 | 730,519 | 730,519 | 1,731,200 | -57.80% | 43.50 | 27.24 | 47.39 | 30.77 |

### Excluding the gzip distribution

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 2,906,185 | 4.54% | 279.66 | 557.15 | 218.24 |
| 0.28 Balanced | 2,906,185 | 4.54% | 275.82 | 545.80 | 221.28 |
| 0.27 Fast | 3,020,464 | 4.72% | 242.50 | 418.67 | 251.68 |
| 0.28 Fast | 3,020,464 | 4.72% | 239.61 | 410.83 | 254.71 |
| 0.27 Deep | 2,751,297 | 4.30% | 234.02 | 400.55 | 260.81 |
| 0.28 Deep | 2,751,297 | 4.30% | 233.46 | 402.05 | 261.43 |
| 0.27 Balanced + phrases | 2,846,711 | 4.45% | 262.79 | 493.36 | 232.25 |
| 0.28 Balanced + phrases + shifts | 2,846,711 | 4.45% | 261.19 | 491.91 | 233.67 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 259.68 | 585.65 | 235.03 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 276.46 | 932.07 | 220.77 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 203.47 | 360.62 | 299.96 |

## General

Logical input 1,297,263,073 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 256,735,219 | 19.79% | 619.86 | 360.62 | 1,995.87 |
| 0.28 Balanced | 256,735,219 | 19.79% | 611.72 | 362.32 | 2,022.44 |
| 0.27 Fast | 259,877,057 | 20.03% | 663.65 | 418.98 | 1,864.19 |
| 0.28 Fast | 259,877,715 | 20.03% | 679.48 | 422.94 | 1,820.75 |
| 0.27 Deep | 241,221,178 | 18.59% | 395.56 | 195.62 | 3,127.61 |
| 0.28 Deep | 241,221,178 | 18.59% | 392.23 | 194.61 | 3,154.18 |
| 0.27 Balanced + phrases | 245,938,603 | 18.96% | 490.68 | 257.00 | 2,521.33 |
| 0.28 Balanced + phrases + shifts | 245,938,603 | 18.96% | 480.01 | 259.59 | 2,577.40 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 432.33 | 670.88 | 2,861.62 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 413.90 | 597.79 | 2,989.02 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 119.09 | 130.82 | 10,388.12 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.27 Deep B | 0.28 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 189,638,859 | 189,638,859 | 211,773,576 | -10.45% | 486.34 | 133.20 | 211.28 | 131.17 |
| Silesia | 211,938,580 | 46,157,324 | 46,157,324 | 48,408,536 | -4.65% | 342.78 | 122.26 | 130.86 | 114.97 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 445.11 | 101.23 | 203.95 | 96.79 |
| CPython | 26,921,242 | 3,069,973 | 3,069,973 | 3,429,892 | -10.49% | 138.86 | 53.35 | 207.38 | 199.31 |
| CLDR | 32,692,659 | 394,145 | 394,145 | 539,856 | -26.99% | 85.75 | 36.60 | 568.76 | 670.02 |

### Excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 53,564,402 | 18.02% | 347.74 | 292.15 | 815.24 |
| 0.28 Balanced | 53,564,402 | 18.02% | 344.94 | 292.33 | 821.86 |
| 0.27 Fast | 55,467,020 | 18.66% | 396.27 | 568.41 | 715.40 |
| 0.28 Fast | 55,467,678 | 18.66% | 400.99 | 574.26 | 706.97 |
| 0.27 Deep | 51,582,319 | 17.35% | 239.53 | 154.01 | 1,183.56 |
| 0.28 Deep | 51,582,319 | 17.35% | 237.58 | 153.79 | 1,193.24 |
| 0.27 Balanced + phrases | 52,746,013 | 17.74% | 332.77 | 271.08 | 851.92 |
| 0.28 Balanced + phrases + shifts | 52,746,013 | 17.74% | 333.67 | 268.76 | 849.62 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 185.07 | 725.42 | 1,531.84 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 179.35 | 669.53 | 1,580.70 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 87.81 | 129.64 | 3,228.45 |

## Measurement and verification

**Benchmark correction**. The bundle TAR exceeds the 128 MiB ACA frame limit. The Zstd 6 and 22 memory controls use the existing standalone large-TAR decoder. The JSON records the two driver hashes in `frozen.control_correction`. The inputs, compressors and archives are unchanged.

**File restoration** covers reading, decoding, checking and writing. ACA uses up to four group workers with a 512 MiB scheduling target. Direct XZ and Zstd baselines read the stream, check SHA-256 and write the file in process. TAR timings include bsdtar startup. Directory creation and startup can dominate small cases.

**Memory restoration** decodes preloaded data with one worker and SHA-256, with no writes. ACA expands unique groups and external references. TAR includes headers and padding. Direct streams yield just the input bytes. See `decoded_bytes` in the JSON for expanded amounts. Rates use the logical size of the inputs, including duplicated bytes.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates across nine rounds on each suite except the general corpora, which use five. Size and speed come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 4,370 file trials and 4,370 memory trials, plus 612 same-archive trials in each mode. Each run rechecks file sizes and SHA-256 outside the timer. Compatibility controls read 156 archives from 0.27 with the new extension and 156 from 0.28 without ACA kernels.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 117 component hashes `8427bfcd18c22d597e616a4dbef0d269cdb97ad249d2fed5c273ecb1499ef1e0`

SHA-256 including build identities, the input hash module and measurement settings `2c7555d740c714e52d978dbf0632aa3a87a3b2f67ff862a82a1452320a1201ec`

## Comparing readers on the same bytes

Both readers restore the very same 0.27 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.27.

| Suite | Stored B | 0.27 files | 0.28 files | Δ | 0.27 memory | 0.28 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pitch | 772,215 | 188.99 | 188.40 | -0.32% | 532.26 | 536.97 | +0.89% |
| Velocity | 394,738 | 199.80 | 197.92 | -0.94% | 526.68 | 518.89 | -1.48% |
| MIDI | 3,805,844 | 125.24 | 125.54 | +0.24% | 135.85 | 136.75 | +0.66% |
| Generated | 3,083,027 | 239.32 | 238.72 | -0.25% | 848.73 | 859.96 | +1.32% |
| Separate files | 37,597,218 | 353.38 | 356.68 | +0.94% | 440.07 | 441.34 | +0.29% |
| One bundle | 38,464,067 | 598.64 | 603.11 | +0.75% | 473.19 | 467.41 | -1.22% |
| Earlier texts | 3,584,520 | 223.03 | 223.36 | +0.15% | 450.20 | 451.85 | +0.37% |
| Histories | 3,686,060 | 285.10 | 283.59 | -0.53% | 623.65 | 623.12 | -0.08% |

## Compression time in seconds

Compression totals use one wall time per archive under concurrent load. ACA used up to four workers. Times exclude planning, canonical TAR creation and separate final checks. We created 286 of the 510 archives in this study. We checked input and archive hashes for the remaining 224 against the previous report and retained their historical pack times. All restore times were measured again.

| Method | Pitch | Velocity | MIDI | Generated | Separate files | One bundle | Earlier texts | Histories | General |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.27 Balanced | 2.15 | 2.16 | 32.90 | 1.27 | 272.78 | 185.74 | 7.51 | 83.97 | 532.26 |
| 0.28 Balanced | 2.04 | 2.28 | 33.43 | 1.05 | 202.79 | 173.36 | 7.71 | 66.28 | 476.81 |
| 0.27 Fast | 2.06 | 2.15 | 34.28 | 1.13 | 276.95 | 179.80 | 7.86 | 74.50 | 523.51 |
| 0.28 Fast | 1.97 | 2.23 | 34.00 | 1.07 | 198.93 | 171.33 | 7.83 | 54.83 | 402.52 |
| 0.27 Deep | 2.84 | 3.39 | 33.51 | 1.47 | 497.90 | 564.26 | 17.86 | 177.26 | 1,211.69 |
| 0.28 Deep | 7.65 | 8.68 | 33.27 | 7.08 | 533.28 | 605.98 | 18.10 | 144.60 | 1,024.08 |
| 0.27 Balanced + phrases | 2.24 | 2.26 | 33.53 | 1.09 | 335.24 | 300.87 | 8.81 | 130.79 | 1,246.18 |
| 0.28 Balanced + phrases + shifts | 7.02 | 8.45 | 33.56 | 6.80 | 378.68 | 496.21 | 8.93 | 103.32 | 927.66 |
| TAR + Zstd 6 | 0.04 | 0.03 | 0.20 | 0.04 | 2.24 | 2.23 | 0.27 | 0.49 | 16.02 |
| TAR + Zstd 22 | 0.69 | 0.97 | 6.39 | 0.44 | 110.92 | 129.34 | 4.55 | 7.92 | 894.77 |
| TAR + XZ 9e | 0.43 | 0.60 | 4.41 | 0.73 | 94.30 | 101.62 | 4.67 | 18.35 | 661.54 |
| Zstd 6 | 0.03 | 0.02 | 0.20 | 0.02 | 2.22 | — | 0.21 | — | — |
| Zstd 22 | 0.69 | 0.97 | 6.42 | 0.36 | 112.05 | — | 4.46 | — | — |
| XZ 9e | 0.42 | 0.58 | 4.41 | 0.71 | 99.79 | — | 4.45 | — | — |

## Separate reader trial on 0.25 terrain archives

Both versions read the same six 0.25 Balanced terrain archives. They store 155,606,412 bytes in 20,651,123 bytes. All 24 group hashes and restored files were checked. On supported x86 processors the new AVX2 path advances eight rows in a diagonal pattern to preserve dependencies. Other CPUs retain the earlier path. This comparison measures the complete readers.

Speeds are in MiB/s with four workers for files and one for preloaded memory. Each file and reader was measured nine times per mode in rotating order. The aggregate uses the sum of per-file median durations. These 216 restorations are separate from the main counts.

| Case | Files 0.25 | Files 0.28 | Change | Memory 0.25 | Memory 0.28 | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| hn37e126 | 823.65 | 891.33 | +8.22% | 390.56 | 470.15 | +20.38% |
| hn35e138 | 770.73 | 873.58 | +13.35% | 360.40 | 421.67 | +17.00% |
| hn46e008 | 757.15 | 870.78 | +15.01% | 346.73 | 410.34 | +18.35% |
| hn36w113 | 818.08 | 886.37 | +8.35% | 363.87 | 429.85 | +18.14% |
| hn52e013 | 857.85 | 942.46 | +9.86% | 400.25 | 476.28 | +19.00% |
| hs28e153 | 855.95 | 936.25 | +9.38% | 399.45 | 479.76 | +20.11% |
| All | 812.05 | 899.23 | +10.74% | 375.72 | 446.24 | +18.77% |

[Prepare the terrain inputs](PUBLIC-0.25.md) · [Runner](../examples/compare_wave.py) · [All 216 observations](results/wave-0.28.json)

Use a trusted 0.25.0 installation for this replay. The runner packs once. Compare archive hashes with the original record.

```sh
python -m examples.compare_wave --inputs tiles --reference ../ACA-0.25-install --rounds 9
```

## Source material and derived files

All 1,113 files across three partitions come from TiMauzi’s [IMSLP MIDI CC0 dataset](https://huggingface.co/datasets/TiMauzi/imslp-midi-cc0-1.0). See the [source notes](https://huggingface.co/datasets/TiMauzi/imslp-midi-cc0-1.0/blob/main/README.md) for provenance and the [preparer](../examples/sequence_inputs.py) for the pinned revision. We fixed the test code, file digests and protocol in advance. Train, validation and test are catalog labels. No external model was trained on this collection.

| Partition | Files | Parquet B | Note events | MIDI input B | SHA-256 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [test](https://huggingface.co/datasets/TiMauzi/imslp-midi-cc0-1.0/resolve/703e983510885d9833dd1c534900e0eb258b69af/data/test-00000-of-00001.parquet) | 112 | 4,982,411 | 279,441 | 2,310,707 | `bb8bb5a313554091172e4138c4d2a54dca80268d32791f864e09d40f5ebc0f5b` |
| [validation](https://huggingface.co/datasets/TiMauzi/imslp-midi-cc0-1.0/resolve/703e983510885d9833dd1c534900e0eb258b69af/data/validation-00000-of-00001.parquet) | 111 | 4,646,013 | 226,912 | 2,102,396 | `344b9f438d470e87e7be22ba751714093eee83648b2288810941970b482955f7` |
| [train](https://huggingface.co/datasets/TiMauzi/imslp-midi-cc0-1.0/resolve/703e983510885d9833dd1c534900e0eb258b69af/data/train-00000-of-00001.parquet) | 890 | 40,891,079 | 2,069,678 | 18,330,668 | `548d312b7781703ca8533e04300fa0bf028aab67914e21b92d853a89a899106e` |

**MIDI** concatenates every original MIDI byte string in Parquet row order with a four-byte little-endian length before each file. **Pitch** and **velocity** contain one byte each per positive-velocity note-on event, ordered by row, track and event. Report all three views separately. Each codec restores its input byte for byte. The pitch stream alone cannot reconstruct the original MIDI files.

Each synthetic control contains 1 MiB. One draws from 96 profiles with random constant offsets. The second perturbs one value per full group of eight in each profile. The other two use uniform alphabets of 64 and 256 bytes. Keep these controls separate from actual files. The [catalog](../examples/sequence_digests.json) records the input hashes. No datasets are bundled.

All 26 existing cases follow the [0.27 definitions and credits](PUBLIC-0.27.md). We used the four Pizza & Chili prefixes and their bundle during development. Do not add the separate and bundled totals. The six downloads for the general corpora follow.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.28.0 source root. Set `--reference` to a trusted separate installation of 0.27.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Use a separate Python 3.14 environment with PyArrow and Mido for preparing the new datasets. The benchmark and decoder work without these packages.

Prepare each suite in a fresh directory. If you already have the three original Parquet files, replace `--fetch` in the first command with `--downloads` and their directory. The driver produces JSON Lines.

```sh
python -m pip install pyarrow==27.0.0 mido==1.3.3
python -m examples.sequence_inputs sequences --fetch
python -m examples.prefix_inputs prefixes --fetch
python -m examples.fetch_texts texts
python -m examples.history_inputs versions --fetch
python -m examples.compare_sequences pitch --inputs sequences --reference ../ACA-0.27-install --portable --memory-test --same-archive > pitch.jsonl
python -m examples.compare_sequences velocity --inputs sequences --reference ../ACA-0.27-install --portable --memory-test --same-archive > velocity.jsonl
python -m examples.compare_sequences midi --inputs sequences --reference ../ACA-0.27-install --portable --memory-test --same-archive > midi.jsonl
python -m examples.compare_sequences generated --inputs sequences --reference ../ACA-0.27-install --portable --memory-test --same-archive > generated.jsonl
python -m examples.compare_sequences prefixes --inputs prefixes --reference ../ACA-0.27-install --portable --memory-test --same-archive > prefixes.jsonl
python -m examples.compare_sequences texts --inputs texts --reference ../ACA-0.27-install --portable --memory-test --same-archive > texts.jsonl
python -m examples.compare_sequences history --inputs versions --reference ../ACA-0.27-install --portable --memory-test --same-archive > history.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca28-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_sequences bundle --inputs prefixes --reference ../ACA-0.27-install --portable --memory-test --same-archive > bundle.jsonl
    python -m examples.compare_sequences macro --inputs downloads --reference ../ACA-0.27-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `sequences`, `prefixes`, `texts`, `versions` and output logs stay in place.

Run `python -m unittest tests.test_results28` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
