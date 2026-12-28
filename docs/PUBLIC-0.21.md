# ACA 0.21 · Multilingual texts and larger public corpora

[한국어](PUBLIC-0.21.ko.md) · [HTML](PUBLIC-0.21.html) · [CSV](results/public-0.21.csv) · [JSON](results/public-0.21.json) · [AC18](PHRASES.md)

**On nine held-out texts, 0.21 Deep reduced 11,842,419 bytes to 2,773,646.** It used 5.82% fewer bytes than 0.20 Deep and 10.94% fewer than TAR + XZ 9e. File extraction measured 149.69 MiB/s for 0.21 Deep, 88.18 for 0.20 Deep and 66.45 for XZ 9e.

**Five previously used corpora were measured separately.** 0.21 Deep reduced 1,297,263,073 bytes to 241,998,207, using 3.51% fewer bytes than 0.20 Deep and 10.34% fewer than XZ 9e. It extracted at 474.67 MiB/s. On the same inputs 0.21 Fast reached 801.72 MiB/s.

**How to compare speeds.** File extraction lets ACA run up to four groups concurrently and invokes a TAR process for external archives. Preloading the five larger corpora and using a single worker gave 644.41 MiB/s with Zstd 22, 209.03 with 0.21 Deep and 144.79 with XZ 9e. Choose the table closest to how you restore files.

## Settings and reading the tables

All ACA runs used `--optimize`. Balanced is the default goal. Fast uses `--goal fast`. Deep uses `--goal smallest --deep`. Balanced + phrases enables the full 0.21 feature list including phrase search. Smaller outputs may take longer to read. Both the native and the portable ACA readers restore without AI or training samples.

External compressors used the same TAR per case. Smaller stored byte counts and higher original MiB/s are better. Signed changes compare the first method to the second. Use the offline HTML to inspect individual cases and rounds.

## Nine held-out texts

The input list, 0.21 encoder and reader code, native module, methods and round counts were fixed before obtaining these texts. The Korean Kaist development sample appears separately.

**0.21 Deep** had the smallest total at 2,773,646 bytes. **0.21 Fast** led file extraction at 225.00 MiB/s. **TAR + Zstd 22** led memory decoding at 709.08 MiB/s.

| Method | Stored B | Of input | Files MiB/s | Memory MiB/s | File time ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.20 Balanced | 3,034,141 | 25.621% | 220.96 | 475.56 | 51.11 |
| 0.21 Balanced | 2,949,580 | 24.907% | 219.22 | 457.36 | 51.52 |
| 0.20 Fast | 3,116,064 | 26.313% | 224.49 | 473.20 | 50.31 |
| 0.21 Fast | 3,116,064 | 26.313% | 225.00 | 476.80 | 50.19 |
| 0.20 Deep | 2,945,120 | 24.869% | 88.18 | 113.05 | 128.07 |
| 0.21 Deep | 2,773,646 | 23.421% | 149.69 | 233.95 | 75.45 |
| 0.21 Balanced + phrases | 2,837,410 | 23.960% | 182.48 | 323.31 | 61.89 |
| TAR + Zstd 6 | 3,648,759 | 30.811% | 108.09 | 695.71 | 104.48 |
| TAR + Zstd 22 | 3,175,048 | 26.811% | 114.23 | 709.08 | 98.87 |
| TAR + XZ 9e | 3,114,308 | 26.298% | 66.45 | 124.29 | 169.96 |

| Comparison | Size | File rate | Memory rate | Faster file rounds |
| --- | ---: | ---: | ---: | ---: |
| 0.21 Balanced / 0.20 Balanced | -2.79% | -0.79% | -3.83% | 3/9 |
| 0.21 Fast / 0.20 Fast | +0.00% | +0.23% | +0.76% | 6/9 |
| 0.21 Deep / 0.20 Deep | -5.82% | +69.75% | +106.93% | 9/9 |
| 0.21 Balanced + phrases / 0.21 Balanced | -3.80% | -16.76% | -29.31% | 0/9 |
| 0.21 Deep / TAR + XZ 9e | -10.94% | +125.27% | +88.22% | 9/9 |
| 0.21 Fast / TAR + Zstd 22 | -1.86% | +96.97% | -32.76% | 9/9 |

0.21 Deep was smaller than XZ 9e on 9 of 9 inputs. Against 0.20 Deep it was smaller on 9, with 0 ties. Relative to XZ 9e its file rate changed by +125.27% and its memory rate by +88.22%.

| Case | Input B | 0.20 Deep B | 0.21 Deep B | XZ 9e B | Size vs XZ | Deep MiB/s | XZ MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean GSD | 496,817 | 174,795 | 159,221 | 174,776 | -8.90% | 95.60 | 33.94 |
| Japanese GSD | 809,626 | 271,535 | 245,068 | 271,624 | -9.78% | 128.75 | 47.21 |
| Chinese GSD | 446,122 | 190,416 | 176,159 | 190,412 | -7.49% | 114.53 | 29.02 |
| Russian GSD | 813,539 | 194,707 | 180,292 | 194,736 | -7.42% | 139.59 | 52.96 |
| English EWT | 1,008,492 | 304,258 | 293,030 | 326,460 | -10.24% | 114.77 | 52.42 |
| German GSD | 1,614,383 | 536,116 | 507,038 | 545,304 | -7.02% | 120.11 | 64.92 |
| Vietnamese VTB | 132,648 | 40,268 | 38,989 | 40,196 | -3.00% | 39.06 | 12.30 |
| bible.txt | 4,047,392 | 787,637 | 741,579 | 885,756 | -16.28% | 218.68 | 113.81 |
| world192.txt | 2,473,400 | 445,388 | 432,270 | 485,044 | -10.88% | 179.58 | 97.98 |

| Case | Balanced B | Fast B | Zstd 22 B | Fast vs Zstd size | Balanced MiB/s | Fast MiB/s | Zstd MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean GSD | 159,851 | 179,754 | 179,680 | +0.04% | 127.42 | 138.00 | 47.74 |
| Japanese GSD | 247,929 | 276,707 | 276,638 | +0.02% | 176.27 | 196.31 | 74.77 |
| Chinese GSD | 176,159 | 194,715 | 194,629 | +0.04% | 117.00 | 123.45 | 43.47 |
| Russian GSD | 185,335 | 200,899 | 201,006 | -0.05% | 177.17 | 201.28 | 74.93 |
| English EWT | 315,372 | 314,700 | 332,061 | -5.23% | 154.76 | 154.77 | 90.37 |
| German GSD | 554,177 | 553,167 | 553,900 | -0.13% | 289.71 | 202.13 | 127.64 |
| Vietnamese VTB | 38,989 | 40,749 | 40,702 | +0.12% | 41.01 | 46.76 | 14.11 |
| bible.txt | 808,793 | 892,398 | 892,055 | +0.04% | 370.33 | 440.39 | 268.09 |
| world192.txt | 462,975 | 462,975 | 504,377 | -8.21% | 227.50 | 230.68 | 190.08 |

## Korean Kaist development sample

This text informed the transform and is excluded from the nine-text aggregate.

| Method | Stored B | Of input | Files MiB/s | Memory MiB/s | File time ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.20 Balanced | 719,241 | 26.649% | 363.28 | 683.74 | 7.09 |
| 0.21 Balanced | 649,995 | 24.083% | 313.95 | 538.30 | 8.20 |
| 0.20 Fast | 719,241 | 26.649% | 359.19 | 692.92 | 7.17 |
| 0.21 Fast | 719,241 | 26.649% | 363.52 | 675.91 | 7.08 |
| 0.20 Deep | 710,792 | 26.336% | 108.18 | 127.66 | 23.79 |
| 0.21 Deep | 617,161 | 22.867% | 179.17 | 230.14 | 14.37 |
| 0.21 Balanced + phrases | 649,995 | 24.083% | 314.10 | 525.88 | 8.19 |
| TAR + Zstd 6 | 840,220 | 31.131% | 182.87 | 657.22 | 14.08 |
| TAR + Zstd 22 | 719,023 | 26.641% | 193.57 | 658.93 | 13.30 |
| TAR + XZ 9e | 710,972 | 26.343% | 90.37 | 128.17 | 28.48 |

## Five prior public corpora

These are the same inputs as in 0.14. They comprise enwik9, Silesia, two SQLite files, CPython source and CLDR number data. They were used in previous development. Their results remain separate from the new texts.

**0.21 Deep** had the smallest total at 241,998,207 bytes. **0.21 Fast** led file extraction at 801.72 MiB/s. **TAR + Zstd 6** led memory decoding at 706.40 MiB/s.

| Method | Stored B | Of input | Files MiB/s | Memory MiB/s | File time ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.20 Balanced | 256,733,658 | 19.790% | 747.01 | 381.94 | 1,656.16 |
| 0.21 Balanced | 256,733,658 | 19.790% | 734.10 | 387.52 | 1,685.29 |
| 0.20 Fast | 259,496,514 | 20.003% | 774.84 | 443.66 | 1,596.67 |
| 0.21 Fast | 259,496,514 | 20.003% | 801.72 | 443.99 | 1,543.14 |
| 0.20 Deep | 250,802,312 | 19.333% | 363.55 | 143.58 | 3,403.04 |
| 0.21 Deep | 241,998,207 | 18.655% | 474.67 | 209.03 | 2,606.38 |
| 0.21 Balanced + phrases | 246,631,371 | 19.012% | 578.96 | 273.36 | 2,136.89 |
| TAR + Zstd 6 | 362,035,305 | 27.908% | 454.44 | 706.40 | 2,722.39 |
| TAR + Zstd 22 | 278,156,751 | 21.442% | 434.40 | 644.41 | 2,848.01 |
| TAR + XZ 9e | 269,910,144 | 20.806% | 129.84 | 144.79 | 9,528.25 |

| Comparison | Size | File rate | Memory rate | Faster file rounds |
| --- | ---: | ---: | ---: | ---: |
| 0.21 Balanced / 0.20 Balanced | +0.00% | -1.73% | +1.46% | 2/5 |
| 0.21 Fast / 0.20 Fast | +0.00% | +3.47% | +0.08% | 4/5 |
| 0.21 Deep / 0.20 Deep | -3.51% | +30.57% | +45.58% | 5/5 |
| 0.21 Balanced + phrases / 0.21 Balanced | -3.93% | -21.13% | -29.46% | 0/5 |
| 0.21 Deep / TAR + XZ 9e | -10.34% | +265.57% | +44.37% | 5/5 |
| 0.21 Fast / TAR + Zstd 22 | -6.71% | +84.56% | -31.10% | 5/5 |

0.21 Deep was smaller than XZ 9e on 5 of 5 inputs. Against 0.20 Deep it was smaller on 3, with 2 ties. Relative to XZ 9e its file rate changed by +265.57% and its memory rate by +44.37%.

| Case | Input B | 0.20 Deep B | 0.21 Deep B | XZ 9e B | Size vs XZ | Deep MiB/s | XZ MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 198,294,813 | 190,350,590 | 211,773,576 | -10.12% | 598.84 | 148.32 |
| Silesia | 211,938,580 | 47,021,023 | 46,206,487 | 48,408,536 | -4.55% | 406.72 | 125.61 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 533.36 | 100.58 |
| CPython | 26,921,242 | 3,133,130 | 3,087,784 | 3,429,892 | -9.97% | 163.27 | 56.35 |
| CLDR | 32,692,659 | 392,469 | 392,469 | 539,856 | -27.30% | 99.40 | 39.47 |

| Case | Balanced B | Fast B | Zstd 22 B | Fast vs Zstd size | Balanced MiB/s | Fast MiB/s | Zstd MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 203,170,817 | 204,410,037 | 213,674,948 | -4.34% | 966.05 | 1,062.19 | 715.91 |
| Silesia | 47,893,283 | 49,393,540 | 52,283,216 | -5.53% | 911.81 | 1,205.98 | 744.21 |
| SQLite | 2,028,269 | 2,028,269 | 8,068,196 | -74.86% | 913.78 | 1,030.04 | 431.90 |
| CPython | 3,248,820 | 3,248,820 | 3,557,316 | -8.67% | 187.85 | 183.51 | 71.17 |
| CLDR | 392,469 | 415,848 | 573,075 | -27.44% | 99.63 | 99.29 | 37.71 |

## Four prior cases excluding enwik9

The single enwik9 file accounts for about 77% of the input bytes. The following table isolates the remaining cases.

| Method | Stored B | Of input | Files MiB/s | Memory MiB/s | File time ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.20 Balanced | 53,562,841 | 18.019% | 400.70 | 312.74 | 707.50 |
| 0.21 Balanced | 53,562,841 | 18.019% | 406.09 | 314.03 | 698.11 |
| 0.20 Fast | 55,086,477 | 18.531% | 437.56 | 581.60 | 647.90 |
| 0.21 Fast | 55,086,477 | 18.531% | 439.31 | 581.94 | 645.31 |
| 0.20 Deep | 52,507,499 | 17.664% | 270.38 | 168.86 | 1,048.50 |
| 0.21 Deep | 51,647,617 | 17.374% | 279.62 | 162.22 | 1,013.85 |
| 0.21 Balanced + phrases | 52,805,634 | 17.764% | 393.06 | 287.77 | 721.24 |
| TAR + Zstd 6 | 76,229,728 | 25.644% | 196.70 | 754.58 | 1,441.23 |
| TAR + Zstd 22 | 64,481,803 | 21.692% | 187.01 | 709.83 | 1,515.91 |
| TAR + XZ 9e | 58,136,568 | 19.557% | 91.49 | 138.44 | 3,098.51 |

## Selected transforms and costs

| Set | Method | UTF-8 + Zstd | UTF-8 + ANS | Phrases + ANS | Total groups |
| --- | --- | ---: | ---: | ---: | ---: |
| Held out | 0.21 Balanced | 5 | 0 | 0 | 9 |
| Held out | 0.21 Fast | 0 | 0 | 0 | 9 |
| Held out | 0.21 Deep | 2 | 3 | 4 | 9 |
| Held out | 0.21 Balanced + phrases | 5 | 0 | 3 | 9 |
| Development | 0.21 Balanced | 1 | 0 | 0 | 1 |
| Development | 0.21 Fast | 0 | 0 | 0 | 1 |
| Development | 0.21 Deep | 0 | 1 | 0 | 1 |
| Development | 0.21 Balanced + phrases | 1 | 0 | 0 | 1 |
| Prior | 0.21 Balanced | 0 | 0 | 0 | 30 |
| Prior | 0.21 Fast | 0 | 0 | 0 | 23 |
| Prior | 0.21 Deep | 0 | 0 | 14 | 30 |
| Prior | 0.21 Balanced + phrases | 0 | 0 | 14 | 30 |

All ten enwik9 groups used phrases for both 0.21 Deep and Balanced + phrases. The latter produced 193,825,737 bytes, +1.83% relative to Deep. Encoding took 680.53 s for Balanced + phrases and 2,627.59 s for Deep.

On SQLite, Balanced + phrases used 6,945 more bytes than 0.21 Balanced. No SQLite group used phrase coding. A timing-dependent decision switched one of four groups from integer columns to index projection. Choices based on local timing can vary between runs.

## Measurements and checks

Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. All observations come from one machine.

**File extraction** includes ACA verification and publication of the staged result, or creation of the output directory and the TAR process. ACA used four group workers and a 512 MiB scheduling target. Process memory can be higher. Startup and file creation strongly affect the small texts.

**Memory decoding** runs on one thread with preloaded independent groups or a complete TAR. The timer includes SHA-256 per ACA group or over the entire TAR, including headers and padding. Throughput always uses original file bytes. XZ has a 256 MiB decoder limit. A separate benchmark-only build of Zstd reads each large TAR as one frame. The normal ACA installer excludes that helper.

**Aggregation** uses nine rotated rounds for the texts and five for the prior corpora. Divide the original MiB by the sum of the per-case median seconds. Stored bytes sum the independent archives with metadata. Faster file rounds count comparisons of complete elapsed totals in the same round. One MiB equals 1,048,576 bytes. The operating system cache remained enabled.

**Verification** covered 150 fresh archives. SHA-256 identities were checked before and after timing. The 15 external archives for the five prior cases match 0.14 byte for byte. All 1,150 file and 1,150 memory trials include independent file size and SHA-256 checks outside timing. The 105 additional controls read 45 version 0.20 archives with the new reader and 60 version 0.21 archives without the ACA native extension.

## Compression time in seconds

Single elapsed times for creating each archive. ACA used four workers. Planning, canonical TAR preparation and final verification are excluded. Other work ran concurrently during encoding. Treat this table as a rough cost estimate. Independent restoration trials ran after compression finished.

| Method | Nine held out | One dev | Five prior | enwik9 |
| --- | ---: | ---: | ---: | ---: |
| 0.20 Balanced | 5.04 | 1.77 | 396.36 | 179.47 |
| 0.21 Balanced | 5.34 | 1.70 | 376.86 | 168.91 |
| 0.20 Fast | 5.42 | 1.61 | 573.30 | 172.02 |
| 0.21 Fast | 5.40 | 1.80 | 542.86 | 166.00 |
| 0.20 Deep | 8.00 | 1.72 | 1,461.57 | 1,232.42 |
| 0.21 Deep | 12.63 | 2.81 | 2,875.44 | 2,627.59 |
| 0.21 Balanced + phrases | 7.40 | 1.65 | 908.58 | 680.53 |
| TAR + Zstd 6 | 0.19 | 0.04 | 16.02 | 13.04 |
| TAR + Zstd 22 | 3.12 | 0.71 | 894.77 | 745.66 |
| TAR + XZ 9e | 3.09 | 0.80 | 661.54 | 551.64 |

## Sources and attribution

The eight Universal Dependencies r2.15 treebanks below are each available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The table credits the contributors listed by each project. From every line starting with `# text =`, strip that prefix and at most one following space. Append LF to every retained sentence in original order. Keep all other whitespace, punctuation and Unicode spelling. The upstream filenames include `train`. Only Korean Kaist was used during ACA development.

| Treebank | Pinned input | Contributors | Sentences |
| --- | --- | --- | ---: |
| [Korean-Kaist](https://universaldependencies.org/treebanks/ko_kaist/index.html) | [ko_kaist-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-Kaist/r2.15/ko_kaist-ud-train.conllu) | Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun | 23,010 |
| [Korean-GSD](https://universaldependencies.org/treebanks/ko_gsd/index.html) | [ko_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-GSD/r2.15/ko_gsd-ud-train.conllu) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun | 4,400 |
| [Japanese-GSD](https://universaldependencies.org/treebanks/ja_gsd/index.html) | [ja_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Japanese-GSD/r2.15/ja_gsd-ud-train.conllu) | Mai Omura, Yusuke Miyao, Hiroshi Kanayama, Hiroshi Matsuda, Aya Wakasa, Kayo Yamashita, Masayuki Asahara, Takaaki Tanaka, Yugo Murawaki, Yuji Matsumoto, Shinsuke Mori, Sumire Uematsu, Ryan McDonald, Joakim Nivre, Daniel Zeman | 7,050 |
| [Chinese-GSD](https://universaldependencies.org/treebanks/zh_gsd/index.html) | [zh_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Chinese-GSD/r2.15/zh_gsd-ud-train.conllu) | Mo Shen, Ryan McDonald, Daniel Zeman, Peng Qi | 3,997 |
| [Russian-GSD](https://universaldependencies.org/treebanks/ru_gsd/index.html) | [ru_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Russian-GSD/r2.15/ru_gsd-ud-train.conllu) | Ryan McDonald, Vitaly Nikolaev, Olga Lyashevskaya | 3,850 |
| [English-EWT](https://universaldependencies.org/treebanks/en_ewt/index.html) | [en_ewt-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/r2.15/en_ewt-ud-train.conllu) | Natalia Silveira, Timothy Dozat, Christopher Manning, Sebastian Schuster, Ethan Chi, John Bauer, Miriam Connor, Marie-Catherine de Marneffe, Nathan Schneider, Sam Bowman, Hanzhi Zhu, Daniel Galbraith | 12,544 |
| [German-GSD](https://universaldependencies.org/treebanks/de_gsd/index.html) | [de_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_German-GSD/r2.15/de_gsd-ud-train.conllu) | Slav Petrov, Wolfgang Seeker, Ryan McDonald, Joakim Nivre, Daniel Zeman, Adriane Boyd, Verena Blaschke | 13,814 |
| [Vietnamese-VTB](https://universaldependencies.org/treebanks/vi_vtb/index.html) | [vi_vtb-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Vietnamese-VTB/r2.15/vi_vtb-ud-train.conllu) | Lương Nguyễn Thị, Linh Hà Mỹ, Phương Lê Hồng, Huyền Nguyễn Thị Minh | 1,400 |

The two unmodified Canterbury Large files `bible.txt` and `world192.txt` came from [large.zip](https://isy.gitlab-pages.liu.se/icg/courses/TSBK08/large.zip) on the [Linköping course page](https://isy.gitlab-pages.liu.se/icg/courses/TSBK08/lab.html). The ZIP matched the SHA-256 of the [Data Compression mirror](https://www.data-compression.info/files/corpora/largecanterburycorpus.zip). The source distribution excludes the datasets and compressed samples. Each original source retains its own terms.

These six downloads feed the five prior cases. For changing upstream URLs, use a copy matching the SHA-256 recorded in the JSON.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use the 0.21.0 source root with CPython 3.14+ and its extended native build. Point `--reference` at a trusted directory containing the 0.20.0 package and its own extended native module. The comparison imports code from both installations. Supply a TAR reader with Zstd and XZ support via `--tar` if needed.

The online preparation command fetches the nine pinned downloads and checks both the source and the extracted hashes. It keeps only 14,541,373 bytes of texts in a new `texts` directory. To use local downloads, replace the first command with `python -m examples.text_inputs downloads texts`.

```powershell
python -m examples.fetch_texts texts
python -m examples.compare_phrases --inputs texts --reference ../ACA-0.20-install --portable --memory-test > texts.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca21-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_phrases --corpora --inputs downloads --reference ../ACA-0.20-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `texts` and output logs stay in place.

Run `python -m unittest tests.test_results21` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
