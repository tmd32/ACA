# ACA 0.22 · 16비트 사전으로 얼마나 줄었나

[English](PUBLIC-0.22.md) · [HTML](PUBLIC-0.22.html) · [CSV](results/public-0.22.csv) · [JSON](results/public-0.22.json) · [AC19](UNITS.md)

**UTF-16 문서 10종에서 0.22 Deep은 0.21 Deep보다 2.52%, XZ 9e보다 2.75% 작았습니다.** 같은 문장을 UTF-8로 바꾸면 이전 Deep과의 차이는 283바이트로 줄었습니다. 합성 배열에서 줄어든 222,487바이트 중 222,164바이트는 한 가지 ID 배열에서 나왔습니다.

아래 표에서 Deep은 0.22입니다. 단일 파일 4개 모음은 파일 자체를 XZ 9e로 압축했고 대형·혼합 자료는 TAR + XZ 9e와 비교했습니다. 크기 차이가 음수면 ACA 쪽이 더 작습니다. 복원 속도 단위는 MiB/s입니다.

| 자료 | 원본 B | Deep B | 크기 vs 0.21 | 크기 vs XZ | Deep 파일 | XZ 파일 | Deep 메모리 | XZ 메모리 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| UTF-16 문서 10종 | 14,569,956 | 2,363,080 | -2.52% | -2.75% | 211.56 | 161.45 | 383.47 | 188.65 |
| UTF-8 문서 10종 | 8,275,523 | 2,307,694 | -0.01% | -5.35% | 112.13 | 98.36 | 189.87 | 114.38 |
| 합성 배열 5종 | 10,485,761 | 5,670,163 | -3.78% | -7.56% | 167.75 | 66.61 | 231.54 | 71.08 |
| 기존 문서 10종 | 14,541,373 | 3,388,457 | -0.07% | -11.39% | 158.58 | 113.39 | 246.57 | 127.49 |
| 대형·혼합 자료 5종 | 1,297,263,073 | 241,762,094 | -0.10% | -10.43% | 485.75 | 130.61 | 200.00 | 142.68 |

**범위**는 구현을 고정한 뒤 확보한 공개 문서 10종, 별도 생성한 합성 배열, 이전에 쓴 텍스트와 대형 자료입니다. UTF-16과 UTF-8은 같은 문장의 두 표현입니다. 다섯 모음을 따로 집계했습니다. 이 수치는 개별 프로젝트의 압축률을 예측하지 않습니다.

**설정**은 공통으로 확장 빌드와 구조별 자동 선택을 사용합니다. Balanced는 크기와 복원 속도를 함께 고려합니다. Fast는 복원 속도를 우선하고 Deep은 `--goal smallest --deep`을 씁니다. Balanced + phrases는 구문 모델까지 허용합니다. 시간에 따른 선택은 재실행 때 달라질 수 있습니다. 외부 AI를 사용하지 않았습니다.

## 같은 압축본에서 판독기만 바꾸면

자료별로 0.21 Balanced 파일 한 개를 두 확장 판독기로 각각 9번씩 복원했습니다. 이 표의 증감률은 0.21 판독기 대비 0.22의 속도 차이입니다. 새 AC19 데이터는 포함하지 않습니다.

| 자료 | 동일 압축본 B | 0.21 파일 | 0.22 파일 | Δ | 0.21 메모리 | 0.22 메모리 | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| UTF-16 문서 10종 | 2,495,955 | 223.94 | 224.47 | +0.24% | 418.86 | 421.05 | +0.52% |
| UTF-8 문서 10종 | 2,440,100 | 192.92 | 197.19 | +2.21% | 579.82 | 601.71 | +3.78% |
| 합성 배열 5종 | 5,975,632 | 181.64 | 181.49 | -0.08% | 249.48 | 248.76 | -0.29% |
| 기존 문서 10종 | 3,599,575 | 232.08 | 239.21 | +3.07% | 463.58 | 494.74 | +6.72% |

## UTF-16 문서 10종

**0.22 Deep**의 크기는 2,363,080바이트로 0.21 Deep 대비 -2.52%, XZ 9e 대비 -2.75%입니다. 개별 크기는 10종 중 8종에서 XZ 9e보다 작았습니다. 파일 복원 속도는 각각 Deep 211.56, XZ 9e 161.45 MiB/s입니다.

Deep은 10개 중 8개에 16비트 사전을 기록했습니다. 64 KiB 미만인 일본어와 중국어에는 이 경로를 시도하지 않아 0.21과 크기가 같았습니다. 두 입력에서 XZ 9e가 각각 89바이트와 87바이트 작았습니다. LE와 BE를 다섯 개씩 썼지만 언어가 달라 바이트 순서의 효과만 분리하기는 어렵습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 2,495,955 | 17.13% | 221.23 | 411.70 | 62.81 |
| 0.22 Balanced | 2,422,744 | 16.63% | 291.99 | 765.00 | 47.59 |
| 0.21 Fast | 2,575,770 | 17.68% | 301.27 | 815.39 | 46.12 |
| 0.22 Fast | 2,437,124 | 16.73% | 302.33 | 809.71 | 45.96 |
| 0.21 Deep | 2,424,123 | 16.64% | 121.15 | 165.38 | 114.69 |
| 0.22 Deep | 2,363,080 | 16.22% | 211.56 | 383.47 | 65.68 |
| 0.21 Balanced + phrases | 2,495,955 | 17.13% | 219.79 | 415.85 | 63.22 |
| 0.22 Balanced + phrases | 2,422,744 | 16.63% | 294.89 | 770.11 | 47.12 |
| TAR + Zstd 6 | 3,402,750 | 23.35% | 119.44 | 723.28 | 116.33 |
| TAR + Zstd 22 | 2,576,036 | 17.68% | 127.65 | 786.49 | 108.85 |
| TAR + XZ 9e | 2,430,636 | 16.68% | 85.65 | 189.42 | 162.23 |
| Zstd 6 | 3,401,856 | 23.35% | 461.96 | 721.12 | 30.08 |
| Zstd 22 | 2,574,255 | 17.67% | 500.75 | 788.05 | 27.75 |
| XZ 9e | 2,429,980 | 16.68% | 161.45 | 188.65 | 86.06 |

### 개별 자료 · 속도 단위 MiB/s

| 자료 | 원본 B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | 대비 크기 | Deep 파일 | XZ 파일 | Deep 메모리 | XZ 메모리 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 한국어 KAIST LE | 216,200 | 70,830 | 69,403 | 70,740 | -1.89% | 69.78 | 67.86 | 550.56 | 96.19 |
| 한국어 GSD BE | 85,302 | 36,643 | 35,632 | 36,552 | -2.52% | 30.53 | 40.37 | 485.96 | 69.69 |
| 일본어 GSD LE | 43,744 | 23,561 | 23,561 | 23,472 | +0.38% | 12.34 | 26.11 | 55.43 | 52.51 |
| 중국어 GSD BE | 39,472 | 24,999 | 24,999 | 24,912 | +0.35% | 11.20 | 22.76 | 47.05 | 43.80 |
| 한국어 PUD LE | 110,220 | 44,051 | 42,746 | 43,960 | -2.76% | 38.15 | 46.77 | 518.83 | 77.49 |
| 태국어 PUD BE | 198,636 | 45,442 | 45,108 | 45,352 | -0.54% | 67.73 | 81.11 | 723.31 | 130.96 |
| 핀란드어 LE | 2,390,624 | 391,678 | 386,384 | 393,020 | -1.69% | 249.81 | 164.71 | 385.31 | 187.95 |
| 스페인어 BE | 4,706,112 | 692,346 | 674,895 | 694,868 | -2.87% | 298.51 | 195.40 | 396.61 | 213.38 |
| 체코어 LE | 5,607,320 | 894,916 | 862,763 | 894,812 | -3.58% | 301.22 | 185.51 | 387.91 | 202.26 |
| 인도네시아어 BE | 1,172,326 | 199,657 | 197,589 | 202,292 | -2.32% | 191.03 | 148.33 | 420.73 | 177.91 |

## UTF-8 문서 10종

**0.22 Deep**의 크기는 2,307,694바이트로 0.21 Deep 대비 -0.01%, XZ 9e 대비 -5.35%입니다. 개별 크기는 10종 중 8종에서 XZ 9e보다 작았습니다. 파일 복원 속도는 각각 Deep 112.13, XZ 9e 98.36 MiB/s입니다.

Balanced는 0.21과 크기가 같았습니다. 16비트 사전은 선택되지 않았습니다. 이 모음은 UTF-16과 문장 수, 순서, 문장부호가 같고 인코딩만 다릅니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 2,440,100 | 29.49% | 187.71 | 572.30 | 42.04 |
| 0.22 Balanced | 2,440,100 | 29.49% | 191.67 | 615.32 | 41.17 |
| 0.21 Fast | 2,463,828 | 29.77% | 193.03 | 621.65 | 40.89 |
| 0.22 Fast | 2,459,217 | 29.72% | 193.32 | 631.49 | 40.82 |
| 0.21 Deep | 2,307,977 | 27.89% | 107.14 | 177.45 | 73.66 |
| 0.22 Deep | 2,307,694 | 27.89% | 112.13 | 189.87 | 70.39 |
| 0.21 Balanced + phrases | 2,424,123 | 29.29% | 184.00 | 532.93 | 42.89 |
| 0.22 Balanced + phrases | 2,424,317 | 29.30% | 187.90 | 562.86 | 42.00 |
| TAR + Zstd 6 | 2,789,922 | 33.71% | 72.06 | 644.26 | 109.53 |
| TAR + Zstd 22 | 2,472,617 | 29.88% | 77.64 | 656.06 | 101.65 |
| TAR + XZ 9e | 2,438,952 | 29.47% | 49.61 | 112.23 | 159.09 |
| Zstd 6 | 2,788,855 | 33.70% | 356.93 | 639.98 | 22.11 |
| Zstd 22 | 2,471,989 | 29.87% | 369.40 | 652.36 | 21.36 |
| XZ 9e | 2,438,116 | 29.46% | 98.36 | 114.38 | 80.24 |

### 개별 자료 · 속도 단위 MiB/s

| 자료 | 원본 B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | 대비 크기 | Deep 파일 | XZ 파일 | Deep 메모리 | XZ 메모리 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 한국어 KAIST | 261,271 | 70,303 | 70,303 | 77,328 | -9.08% | 76.35 | 77.20 | 468.01 | 107.97 |
| 한국어 GSD | 102,429 | 36,923 | 36,923 | 39,652 | -6.88% | 35.80 | 47.41 | 428.63 | 79.66 |
| 일본어 GSD | 62,803 | 25,882 | 25,882 | 25,796 | +0.33% | 17.75 | 35.92 | 72.82 | 70.05 |
| 중국어 GSD | 54,783 | 27,211 | 27,211 | 27,124 | +0.32% | 15.59 | 30.05 | 59.07 | 56.63 |
| 한국어 PUD | 132,619 | 43,384 | 43,384 | 47,460 | -8.59% | 42.52 | 55.08 | 424.13 | 88.43 |
| 태국어 PUD | 288,628 | 45,225 | 45,225 | 50,744 | -10.88% | 92.53 | 112.54 | 805.79 | 179.33 |
| 핀란드어 | 1,247,692 | 389,623 | 389,623 | 390,144 | -0.13% | 82.04 | 97.22 | 107.89 | 107.43 |
| 스페인어 | 2,399,644 | 630,752 | 628,932 | 687,988 | -8.58% | 157.75 | 109.35 | 200.51 | 122.41 |
| 체코어 | 3,138,759 | 860,848 | 862,191 | 893,292 | -3.48% | 180.18 | 112.69 | 228.38 | 119.02 |
| 인도네시아어 | 586,895 | 177,826 | 178,020 | 198,588 | -10.36% | 91.81 | 79.14 | 192.35 | 96.45 |

## 합성 배열 5종

**0.22 Deep**의 크기는 5,670,163바이트로 0.21 Deep 대비 -3.78%, XZ 9e 대비 -7.56%입니다. 개별 크기는 5종 중 4종에서 XZ 9e보다 작았습니다. 파일 복원 속도는 각각 Deep 167.75, XZ 9e 66.61 MiB/s입니다.

ID 팔레트는 비연속 값 2,048개를 서로 다른 빈도로 반복합니다. 나머지는 작은 값 117개, 작은 폭으로 변하는 누적 값, 균등 난수, 1바이트가 남는 혼합 배열입니다. Deep의 절감은 팔레트와 좁은 값 범위에 집중됐습니다. 균등 난수는 모든 ACA 설정에서 원본보다 154바이트 커졌습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 5,975,632 | 56.99% | 178.36 | 253.56 | 56.07 |
| 0.22 Balanced | 5,684,862 | 54.22% | 187.69 | 276.31 | 53.28 |
| 0.21 Fast | 6,067,828 | 57.87% | 301.71 | 602.21 | 33.14 |
| 0.22 Fast | 5,690,365 | 54.27% | 355.17 | 874.84 | 28.16 |
| 0.21 Deep | 5,892,650 | 56.20% | 111.34 | 138.70 | 89.82 |
| 0.22 Deep | 5,670,163 | 54.07% | 167.75 | 231.54 | 59.61 |
| 0.21 Balanced + phrases | 5,975,632 | 56.99% | 177.95 | 251.67 | 56.19 |
| 0.22 Balanced + phrases | 5,684,862 | 54.22% | 189.19 | 278.23 | 52.86 |
| TAR + Zstd 6 | 7,508,020 | 71.60% | 154.24 | 645.74 | 64.83 |
| TAR + Zstd 22 | 6,685,552 | 63.76% | 152.96 | 574.35 | 65.38 |
| TAR + XZ 9e | 6,135,848 | 58.52% | 52.39 | 70.71 | 190.89 |
| Zstd 6 | 7,507,191 | 71.59% | 447.05 | 649.92 | 22.37 |
| Zstd 22 | 6,684,462 | 63.75% | 421.41 | 575.28 | 23.73 |
| XZ 9e | 6,133,844 | 58.50% | 66.61 | 71.08 | 150.13 |

### 개별 자료 · 속도 단위 MiB/s

| 자료 | 원본 B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | 대비 크기 | Deep 파일 | XZ 파일 | Deep 메모리 | XZ 메모리 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ID 팔레트 | 2,097,152 | 1,348,617 | 1,126,453 | 1,348,524 | -16.47% | 155.45 | 52.70 | 205.48 | 55.48 |
| 좁은 값 범위 | 2,097,152 | 905,594 | 905,271 | 936,248 | -3.31% | 350.99 | 43.86 | 845.56 | 45.49 |
| 누적 변동 | 2,097,152 | 470,236 | 470,236 | 680,948 | -30.94% | 337.33 | 60.32 | 729.13 | 63.92 |
| 균등 난수 | 2,097,152 | 2,097,306 | 2,097,306 | 2,097,320 | -0.00% | 463.67 | 648.09 | 2,299.91 | 1,320.48 |
| 홀수 바이트 | 2,097,153 | 1,070,897 | 1,070,897 | 1,070,804 | +0.01% | 64.92 | 65.94 | 72.78 | 71.77 |

## 기존 문서 10종

**0.22 Deep**의 크기는 3,388,457바이트로 0.21 Deep 대비 -0.07%, XZ 9e 대비 -11.39%입니다. 개별 크기는 10종 중 10종에서 XZ 9e보다 작았습니다. 파일 복원 속도는 각각 Deep 158.58, XZ 9e 113.39 MiB/s입니다.

0.21과 같은 파일을 사용했습니다. Deep이 10개 중 5개에서 작아지고 2개에서 같았습니다. 한국어 GSD, 일본어 GSD, 러시아어 GSD는 각각 426, 1,620, 813바이트 커졌습니다. 세 경우 모두 두 버전에서 UTF-8과 64개 문맥의 구문 부호화를 사용했습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 3,599,575 | 24.75% | 232.39 | 470.10 | 59.67 |
| 0.22 Balanced | 3,599,575 | 24.75% | 238.52 | 498.66 | 58.14 |
| 0.21 Fast | 3,835,305 | 26.38% | 243.39 | 507.78 | 56.98 |
| 0.22 Fast | 3,792,865 | 26.08% | 243.70 | 509.46 | 56.91 |
| 0.21 Deep | 3,390,807 | 23.32% | 155.94 | 234.41 | 88.93 |
| 0.22 Deep | 3,388,457 | 23.30% | 158.58 | 246.57 | 87.45 |
| 0.21 Balanced + phrases | 3,487,405 | 23.98% | 197.49 | 346.92 | 70.22 |
| 0.22 Balanced + phrases | 3,486,210 | 23.97% | 203.22 | 373.83 | 68.24 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 117.34 | 685.04 | 118.19 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 124.79 | 692.44 | 111.13 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 69.55 | 126.24 | 199.40 |
| Zstd 6 | 4,487,753 | 30.86% | 443.78 | 692.45 | 31.25 |
| Zstd 22 | 3,893,571 | 26.78% | 454.53 | 690.06 | 30.51 |
| XZ 9e | 3,824,020 | 26.30% | 113.39 | 127.49 | 122.30 |

### 개별 자료 · 속도 단위 MiB/s

| 자료 | 원본 B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | 대비 크기 | Deep 파일 | XZ 파일 | Deep 메모리 | XZ 메모리 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist | 2,698,954 | 617,161 | 616,168 | 710,696 | -13.30% | 187.48 | 119.03 | 246.76 | 132.62 |
| Korean GSD | 496,817 | 159,221 | 159,647 | 174,704 | -8.62% | 99.61 | 80.49 | 272.90 | 99.09 |
| Japanese GSD | 809,626 | 245,068 | 246,688 | 271,444 | -9.12% | 133.22 | 88.06 | 294.88 | 104.48 |
| Chinese GSD | 446,122 | 176,159 | 176,159 | 190,324 | -7.44% | 120.91 | 65.05 | 525.12 | 76.88 |
| Russian GSD | 813,539 | 180,292 | 181,105 | 194,616 | -6.94% | 157.20 | 117.55 | 367.95 | 140.70 |
| English EWT | 1,008,492 | 293,030 | 292,693 | 326,360 | -10.32% | 115.62 | 92.42 | 186.74 | 103.97 |
| German GSD | 1,614,383 | 507,038 | 505,802 | 545,164 | -7.22% | 118.87 | 94.72 | 159.73 | 104.31 |
| Vietnamese VTB | 132,648 | 38,989 | 38,989 | 40,180 | -2.96% | 42.55 | 61.52 | 400.33 | 105.09 |
| bible.txt | 4,047,392 | 741,579 | 739,578 | 885,680 | -16.50% | 219.74 | 143.52 | 277.75 | 152.72 |
| world192.txt | 2,473,400 | 432,270 | 431,628 | 484,852 | -10.98% | 182.78 | 136.57 | 247.39 | 150.68 |

## 대형·혼합 자료 5종

**0.22 Deep**의 크기는 241,762,094바이트로 0.21 Deep 대비 -0.10%, TAR + XZ 9e 대비 -10.43%입니다. 개별 크기는 5종 중 5종에서 TAR + XZ 9e보다 작았습니다. 파일 복원 속도는 각각 Deep 485.75, TAR + XZ 9e 130.61 MiB/s입니다.

enwik9 한 개가 원본 바이트의 약 77%를 차지합니다. 나머지 네 자료의 Deep 합계는 0.21 대비 20,917바이트 줄었습니다. Silesia에서 16,691바이트, CPython에서 4,226바이트 줄었고 SQLite와 CLDR은 변함없었습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 256,733,658 | 19.79% | 737.39 | 381.60 | 1,677.76 |
| 0.22 Balanced | 256,733,658 | 19.79% | 721.52 | 387.83 | 1,714.66 |
| 0.21 Fast | 259,496,514 | 20.00% | 785.01 | 439.34 | 1,575.99 |
| 0.22 Fast | 259,496,514 | 20.00% | 778.23 | 438.83 | 1,589.73 |
| 0.21 Deep | 241,998,207 | 18.65% | 480.79 | 198.74 | 2,573.20 |
| 0.22 Deep | 241,762,094 | 18.64% | 485.75 | 200.00 | 2,546.92 |
| 0.21 Balanced + phrases | 246,631,371 | 19.01% | 580.87 | 257.41 | 2,129.85 |
| 0.22 Balanced + phrases | 246,725,457 | 19.02% | 590.35 | 275.02 | 2,095.66 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 454.31 | 695.59 | 2,723.15 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 437.99 | 633.00 | 2,824.65 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 130.61 | 142.68 | 9,471.88 |

### 개별 자료 · 속도 단위 MiB/s

| 자료 | 원본 B | 0.21 Deep B | 0.22 Deep B | TAR + XZ 9e B | 대비 크기 | Deep 파일 | XZ 파일 | Deep 메모리 | XZ 메모리 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 190,350,590 | 190,135,394 | 211,773,576 | -10.22% | 623.01 | 150.05 | 216.26 | 144.42 |
| Silesia | 211,938,580 | 46,206,487 | 46,189,796 | 48,408,536 | -4.58% | 404.83 | 125.33 | 134.64 | 121.85 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 532.80 | 101.08 | 214.52 | 101.23 |
| CPython | 26,921,242 | 3,087,784 | 3,083,558 | 3,429,892 | -10.10% | 162.43 | 56.58 | 238.65 | 210.10 |
| CLDR | 32,692,659 | 392,469 | 392,469 | 539,856 | -27.30% | 99.67 | 38.63 | 588.82 | 702.14 |

### enwik9를 제외한 4종

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 53,562,841 | 18.02% | 402.24 | 311.90 | 704.79 |
| 0.22 Balanced | 53,562,841 | 18.02% | 409.46 | 312.44 | 692.36 |
| 0.21 Fast | 55,086,477 | 18.53% | 436.11 | 579.53 | 650.04 |
| 0.22 Fast | 55,086,477 | 18.53% | 444.52 | 580.72 | 637.75 |
| 0.21 Deep | 51,647,617 | 17.37% | 280.17 | 156.46 | 1,011.86 |
| 0.22 Deep | 51,626,700 | 17.37% | 278.98 | 159.62 | 1,016.17 |
| 0.21 Balanced + phrases | 52,805,634 | 17.76% | 391.34 | 278.53 | 724.41 |
| 0.22 Balanced + phrases | 52,800,742 | 17.76% | 392.90 | 285.83 | 721.55 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 195.95 | 744.01 | 1,446.77 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 194.05 | 699.12 | 1,460.92 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 90.98 | 137.11 | 3,116.15 |

## 복원 속도를 읽는 법

**파일**에는 압축본 읽기와 복원, 출력 생성, 각 방식의 자체 검사가 들어갑니다. ACA는 그룹 작업자 최대 4개와 메모리 목표 512 MiB를 사용합니다. TAR 비교에는 bsdtar 프로세스 시작 비용도 들어갑니다. 단일 스트림은 현재 프로세스에서 파일 읽기부터 복원·SHA-256·디렉터리 생성·쓰기까지 측정합니다. 단일 스트림은 이름과 검증용 해시를 외부에서 제공받습니다.

**메모리**는 미리 읽은 입력에서 작업자 한 개로 그룹이나 스트림을 풀고 SHA-256을 확인합니다. 파일 쓰기는 제외합니다. TAR는 헤더와 패딩까지 전부 풀고, ACA 중복 제거 영역은 고유한 그룹 바이트를 풉니다. 원본 파일 합계를 속도 분자로 통일하고 실제 디코딩한 길이도 JSON에 기록했습니다. Zstd는 네이티브로 연속된 스트림 한 개를 풉니다. 대형 TAR 전용 리더는 1,000,007,680바이트로 제한합니다. XZ는 Python LZMADecompressor에서 256 MiB 제한으로 풉니다.

**집계**는 자료별 복원 시간의 중앙값을 합산한 뒤 원본 MiB를 그 시간으로 나눴습니다. 자료별 비교 순서를 바꾸며 단일 파일은 9회, 대형·혼합은 5회 측정했습니다. 한 행의 크기와 속도는 같은 압축본에서 가져옵니다. 크기 차이에는 비교 대상의 압축 크기를 분모로 사용합니다. 작은 속도 차이는 시스템 부하와 캐시 상태에 따라 달라질 수 있습니다.

**검증**은 파일과 메모리 각각 4,685건, 동일 압축본 판독기 비교 각각 630건입니다. 매번 시간 측정 밖에서 파일별 길이와 SHA-256을 확인했습니다. 별도 호환성 검증 320건 중 160건은 0.21 압축본을 0.22 확장 모듈로, 나머지는 0.22 압축본을 ACA 전용 C 모듈 없이 읽었습니다.

**환경**은 Windows 11, AMD Ryzen 7 7800X3D, RAM 64 GiB, CPython 3.15.0, Zstd 1.5.7, bsdtar 3.8.9입니다. 실제 프로젝트 용량과 복원 시간을 추정할 때는 자료 구성, 저장장치와 동시 작업을 고려해야 합니다.

압축기와 비교 코드, 단일 파일 원본 목록 및 측정 설계의 사전 기록 SHA-256 `3b76ef77380e7fc9fd47ea6ab02329fc4b5cfcc47ccfdbcde1c53df3890c480d`

## 압축에 걸린 시간 · 초

방식별 단일 실행 시간의 합계입니다. ACA는 작업자 4개를 사용했습니다. 계획 수립과 기준 TAR 준비, 최종 대조는 제외했습니다. 545개 중 440개를 새로 만들고 기존 자료의 0.21과 TAR 압축본 105개는 이전 시험의 파일과 압축 시간을 사용했습니다. 복원은 전부 이번에 측정했습니다.

KAIST 기존 문서의 0.22 Balanced와 enwik9·Silesia의 0.22 Deep은 시간 로그 저장 오류로 다시 압축한 시간을 썼습니다. 세 경우 모두 최초 압축본과 길이·SHA-256이 같음을 확인했습니다. 다른 작업과 동시에 압축했으므로 이 표는 비용 규모를 파악하는 용도입니다. 압축 작업을 끝낸 뒤 복원 시험을 따로 진행했습니다.

| 방식 | UTF-16 | UTF-8 | 배열 | 기존 문서 | 대형·혼합 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 14.99 | 4.25 | 4.69 | 7.04 | 376.86 |
| 0.22 Balanced | 18.90 | 5.20 | 5.54 | 7.28 | 355.29 |
| 0.21 Fast | 14.80 | 4.27 | 4.14 | 7.20 | 542.86 |
| 0.22 Fast | 18.14 | 5.62 | 4.90 | 7.58 | 618.66 |
| 0.21 Deep | 15.60 | 7.54 | 4.93 | 15.44 | 2,875.44 |
| 0.22 Deep | 23.77 | 8.35 | 7.66 | 13.74 | 2,693.41 |
| 0.21 Balanced + phrases | 16.28 | 4.38 | 4.55 | 9.05 | 908.58 |
| 0.22 Balanced + phrases | 19.85 | 5.35 | 5.15 | 7.90 | 776.14 |
| TAR + Zstd 6 | 0.15 | 0.11 | 0.12 | 0.23 | 16.02 |
| TAR + Zstd 22 | 4.61 | 1.85 | 1.53 | 3.83 | 894.77 |
| TAR + XZ 9e | 4.43 | 2.04 | 1.94 | 3.89 | 661.54 |
| Zstd 6 | 0.14 | 0.10 | 0.11 | 0.16 | — |
| Zstd 22 | 4.68 | 1.79 | 1.50 | 3.27 | — |
| XZ 9e | 4.47 | 2.07 | 1.96 | 3.50 | — |

## 공개 입력과 기여자

아래 Universal Dependencies r2.15 원문에서 `# text =`로 시작하는 행을 골라 접두어와 그 직후의 공백을 최대 한 개까지 제거했습니다. 남은 문장마다 LF를 붙이고 순서를 유지했습니다. 유니코드 정규화 없이 UTF-8과 BOM을 포함한 UTF-16 두 가지로 저장했습니다. 원문과 가공한 파일의 크기·SHA-256·문장 수는 [입력 목록](../examples/unit_digests.py)과 JSON에 있습니다.

| 트리뱅크 | 원본 | 이용 조건 | 기여자 | 문장 수 |
| --- | --- | --- | --- | ---: |
| [Korean-Kaist](https://universaldependencies.org/treebanks/ko_kaist/index.html) | [ko_kaist-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-Kaist/r2.15/ko_kaist-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun. | 2,287 |
| [Korean-GSD](https://universaldependencies.org/treebanks/ko_gsd/index.html) | [ko_gsd-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-GSD/r2.15/ko_gsd-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun. | 989 |
| [Japanese-GSD](https://universaldependencies.org/treebanks/ja_gsd/index.html) | [ja_gsd-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Japanese-GSD/r2.15/ja_gsd-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Mai Omura, Yusuke Miyao, Hiroshi Kanayama, Hiroshi Matsuda, Aya Wakasa, Kayo Yamashita, Masayuki Asahara, Takaaki Tanaka, Yugo Murawaki, Yuji Matsumoto, Shinsuke Mori, Sumire Uematsu, Ryan McDonald, Joakim Nivre, Daniel Zeman. | 543 |
| [Chinese-GSD](https://universaldependencies.org/treebanks/zh_gsd/index.html) | [zh_gsd-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Chinese-GSD/r2.15/zh_gsd-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Mo Shen, Ryan McDonald, Daniel Zeman, Peng Qi. | 500 |
| [Korean-PUD](https://universaldependencies.org/treebanks/ko_pud/index.html) | [ko_pud-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-PUD/r2.15/ko_pud-ud-test.conllu) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Hans Uszkoreit, Vivien Macketanz, Aljoscha Burchardt, Kim Harris, Katrin Marheinecke, Slav Petrov, Tolga Kayadelen, Mohammed Attia, Ali Elkahky, Zhuoran Yu, Emily Pitler, Saran Lertpradit, Sookyoung Kwak, Yongseok Cho, Martin Popel, Daniel Zeman. | 1,000 |
| [Thai-PUD](https://universaldependencies.org/treebanks/th_pud/index.html) | [th_pud-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Thai-PUD/r2.15/th_pud-ud-test.conllu) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Hans Uszkoreit, Vivien Macketanz, Aljoscha Burchardt, Kim Harris, Katrin Marheinecke, Slav Petrov, Tolga Kayadelen, Mohammed Attia, Ali Elkahky, Zhuoran Yu, Emily Pitler, Saran Lertpradit, Rattima Nitisaroj, Yanin Sawanakunanon, Martin Popel, Daniel Zeman. | 1,000 |
| [Finnish-TDT](https://universaldependencies.org/treebanks/fi_tdt/index.html) | [fi_tdt-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Finnish-TDT/r2.15/fi_tdt-ud-train.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Filip Ginter, Jenna Kanerva, Veronika Laippala, Niko Miekka, Anna Missilä, Stina Ojala, Sampo Pyysalo. | 12,217 |
| [Spanish-AnCora](https://universaldependencies.org/treebanks/es_ancora/index.html) | [es_ancora-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Spanish-AnCora/r2.15/es_ancora-ud-train.conllu) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Héctor Martínez Alonso, Daniel Zeman. | 14,287 |
| [Czech-CAC](https://universaldependencies.org/treebanks/cs_cac/index.html) | [cs_cac-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Czech-CAC/r2.15/cs_cac-ud-train.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Barbora Hladká, Daniel Zeman. | 23,478 |
| [Indonesian-GSD](https://universaldependencies.org/treebanks/id_gsd/index.html) | [id_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Indonesian-GSD/r2.15/id_gsd-ud-train.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Septina Dian Larasati, Ika Alfina. | 4,482 |

일부 원본에는 비상업 조건이 있습니다. 프로젝트 코드의 MIT 라이선스는 입력 자료에 적용되지 않습니다. 원문이나 실험용 압축본을 소스 배포에 넣지 않았습니다. 기존 문서 10종의 기여자, 이용 조건, 추출 절차는 [0.21 비교](PUBLIC-0.21.ko.md)를 참고하세요.

대형·혼합 자료 5종의 원본 6개입니다. 다운로드 내용이 바뀌었다면 JSON에 고정한 SHA-256과 일치하는 사본을 사용하세요.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## 재현 방법

CPython 3.14 이상과 [확장 네이티브 빌드](../CONTRIBUTING.md#extended-decoder-build)를 사용합니다. 0.22.0 소스 루트에서 실행하고 `--reference`는 신뢰하는 0.21.0 패키지와 해당 확장 모듈을 함께 별도 설치한 폴더로 지정하세요. 두 설치의 코드를 모두 실행합니다. Zstd와 XZ를 지원하는 TAR 도구가 필요하며 `--tar`로 지정할 수 있습니다.

온라인 명령은 고정된 10개 원본을 내려받아 새 폴더 `units`에 문서 20개와 배열 5개를 만듭니다. 합계는 33,331,240바이트입니다. 이미 받은 원본은 `--fetch` 대신 `--downloads downloads`를 쓰세요. 합성 배열만 만들 때는 `--arrays-only`가 있습니다.

```powershell
python -m examples.unit_inputs units --fetch
python -m examples.compare_units utf16 --inputs units --reference ../ACA-0.21-install --portable --memory-test --same-archive > utf16.jsonl
python -m examples.compare_units utf8 --inputs units --reference ../ACA-0.21-install --portable --memory-test --same-archive > utf8.jsonl
python -m examples.compare_units arrays --inputs units --reference ../ACA-0.21-install --portable --memory-test --same-archive > arrays.jsonl
python -m examples.fetch_texts texts
python -m examples.compare_units prior --inputs texts --reference ../ACA-0.21-install --portable --memory-test --same-archive > prior.jsonl
```

대형 자료는 위의 파일명으로 `downloads`에 저장하세요. 전체 TAR를 메모리에서 풀려면 별도 빌드 디렉터리와 C 컴파일러, setuptools가 필요합니다. 아래 명령은 확인된 라이브러리 소스를 받고 전용 리더를 컴파일합니다. 메모리 수치를 생략하려면 마지막 비교 명령에서 `--memory-test`를 빼고 이 빌드 단계도 생략하세요.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca22-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_units macro --inputs downloads --reference ../ACA-0.21-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

비교기가 임시 디렉터리에 원문과 TAR, 모든 압축본, 복원 디렉터리를 만듭니다. `--scratch`로 여유 공간이 있는 위치를 지정하세요. 비교가 끝나면 이 임시 디렉터리를 자동으로 정리합니다. 사용자가 준비한 `downloads`, `units`, `texts`, 결과 로그는 그대로 유지합니다.

동봉된 JSON의 수치와 HTML을 다시 확인할 때는 `python -m unittest tests.test_results22`을 실행합니다. JSON에는 아카이브별 크기·해시, 시간 원자료, 변환 선택 횟수, 본 측정 전 고정한 자료 목록과 코드 해시가 있습니다.
