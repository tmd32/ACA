# ACA 0.21 · 다국어 텍스트와 대형 공개 자료에서의 압축과 복원

[English](PUBLIC-0.21.md) · [HTML](PUBLIC-0.21.html) · [CSV](results/public-0.21.csv) · [JSON](results/public-0.21.json) · [AC18](PHRASES.md)

**신규 텍스트 9종에서 0.21 Deep은 11,842,419바이트를 2,773,646바이트로 줄였습니다.** 0.20 Deep보다 5.82%, TAR + XZ 9e보다 10.94% 작습니다. 파일 복원은 각각 0.21 Deep 149.69, 0.20 Deep 88.18, XZ 9e 66.45 MiB/s였습니다.

**기존 대형 자료 5종은 별도로 측정했습니다.** 0.21 Deep이 1,297,263,073바이트를 241,998,207바이트로 줄여 0.20 Deep보다 3.51%, XZ 9e보다 10.34% 작았습니다. 파일 복원은 474.67 MiB/s였습니다. 같은 자료의 0.21 Fast는 801.72 MiB/s였습니다.

**복원 속도를 볼 때** 파일 시험에서 ACA는 최대 4개 그룹을 병렬로 풀고 외부 도구는 TAR 명령을 실행합니다. 데이터를 미리 올리고 작업자 하나로 푼 대형 5종에서는 Zstd 22가 644.41, 0.21 Deep이 209.03, XZ 9e가 144.79 MiB/s였습니다. 사용하는 파일 구성과 복원 방식에 맞는 표를 확인하세요.

## 설정과 표 읽기

모든 ACA 설정에 `--optimize`를 켰습니다. Balanced는 기본 목표, Fast는 `--goal fast`, Deep은 `--goal smallest --deep`입니다. Balanced + phrases는 0.21의 전체 기능 목록에 구문 검색을 포함합니다. 크기는 줄어도 복원이 느릴 수 있습니다. 전용 0.21 리더와 순수 Python 경로 모두 AI 모델이나 학습 표본 없이 복원합니다.

각 사례의 외부 압축기는 동일한 TAR에 적용했습니다. 크기는 바이트(B) 단위이며 작을수록 좋습니다. 속도는 원문 MiB/s로 높을수록 좋습니다. 변화율은 첫 설정을 두 번째 설정과 비교합니다. HTML에서 개별 자료와 회차별 결과를 볼 수 있습니다.

## 신규 텍스트 9종

자료 이름, 0.21 압축기와 리더 코드, 네이티브 모듈, 비교할 설정과 회차를 고정한 뒤 원문을 받았습니다. 한국어 Kaist는 개발용으로 따로 표시합니다.

총 크기는 **0.21 Deep**가 2,773,646바이트로 가장 작았습니다. 파일 복원은 **0.21 Fast**가 225.00 MiB/s, 메모리 복원은 **TAR + Zstd 22**가 709.08 MiB/s로 가장 빨랐습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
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

| 비교 | 크기 | 파일 속도 | 메모리 속도 | 파일 시간 단축 회차 |
| --- | ---: | ---: | ---: | ---: |
| 0.21 Balanced / 0.20 Balanced | -2.79% | -0.79% | -3.83% | 3/9 |
| 0.21 Fast / 0.20 Fast | +0.00% | +0.23% | +0.76% | 6/9 |
| 0.21 Deep / 0.20 Deep | -5.82% | +69.75% | +106.93% | 9/9 |
| 0.21 Balanced + phrases / 0.21 Balanced | -3.80% | -16.76% | -29.31% | 0/9 |
| 0.21 Deep / TAR + XZ 9e | -10.94% | +125.27% | +88.22% | 9/9 |
| 0.21 Fast / TAR + Zstd 22 | -1.86% | +96.97% | -32.76% | 9/9 |

0.21 Deep이 XZ 9e보다 작은 자료는 9종 중 9종입니다. 0.20 Deep과 비교하면 9종에서 작아졌고 0종은 크기가 같습니다. XZ 9e 대비 0.21 Deep의 파일 속도 변화는 +125.27%, 메모리 속도 변화는 +88.22%입니다.

| 자료 | 원문 B | 0.20 Deep B | 0.21 Deep B | XZ 9e B | 크기 차이 | Deep MiB/s | XZ MiB/s |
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

| 자료 | Balanced B | Fast B | Zstd 22 B | Fast 크기 차이 | Balanced MiB/s | Fast MiB/s | Zstd MiB/s |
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

## 개발용 한국어 Kaist

변환 설계에 사용한 자료입니다. 신규 9종의 집계에서 제외했습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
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

## 이전에 사용한 공개 자료 5종

0.14와 동일한 입력입니다. 공개 원본에서 구축한 enwik9, Silesia, SQLite 데이터베이스 두 개, CPython 소스, CLDR 숫자 자료를 사용했습니다. 인코더 개발에도 사용했던 자료입니다. 신규 텍스트와 합치지 않았습니다.

총 크기는 **0.21 Deep**가 241,998,207바이트로 가장 작았습니다. 파일 복원은 **0.21 Fast**가 801.72 MiB/s, 메모리 복원은 **TAR + Zstd 6**가 706.40 MiB/s로 가장 빨랐습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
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

| 비교 | 크기 | 파일 속도 | 메모리 속도 | 파일 시간 단축 회차 |
| --- | ---: | ---: | ---: | ---: |
| 0.21 Balanced / 0.20 Balanced | +0.00% | -1.73% | +1.46% | 2/5 |
| 0.21 Fast / 0.20 Fast | +0.00% | +3.47% | +0.08% | 4/5 |
| 0.21 Deep / 0.20 Deep | -3.51% | +30.57% | +45.58% | 5/5 |
| 0.21 Balanced + phrases / 0.21 Balanced | -3.93% | -21.13% | -29.46% | 0/5 |
| 0.21 Deep / TAR + XZ 9e | -10.34% | +265.57% | +44.37% | 5/5 |
| 0.21 Fast / TAR + Zstd 22 | -6.71% | +84.56% | -31.10% | 5/5 |

0.21 Deep이 XZ 9e보다 작은 자료는 5종 중 5종입니다. 0.20 Deep과 비교하면 3종에서 작아졌고 2종은 크기가 같습니다. XZ 9e 대비 0.21 Deep의 파일 속도 변화는 +265.57%, 메모리 속도 변화는 +44.37%입니다.

| 자료 | 원문 B | 0.20 Deep B | 0.21 Deep B | XZ 9e B | 크기 차이 | Deep MiB/s | XZ MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 198,294,813 | 190,350,590 | 211,773,576 | -10.12% | 598.84 | 148.32 |
| Silesia | 211,938,580 | 47,021,023 | 46,206,487 | 48,408,536 | -4.55% | 406.72 | 125.61 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 533.36 | 100.58 |
| CPython | 26,921,242 | 3,133,130 | 3,087,784 | 3,429,892 | -9.97% | 163.27 | 56.35 |
| CLDR | 32,692,659 | 392,469 | 392,469 | 539,856 | -27.30% | 99.40 | 39.47 |

| 자료 | Balanced B | Fast B | Zstd 22 B | Fast 크기 차이 | Balanced MiB/s | Fast MiB/s | Zstd MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 203,170,817 | 204,410,037 | 213,674,948 | -4.34% | 966.05 | 1,062.19 | 715.91 |
| Silesia | 47,893,283 | 49,393,540 | 52,283,216 | -5.53% | 911.81 | 1,205.98 | 744.21 |
| SQLite | 2,028,269 | 2,028,269 | 8,068,196 | -74.86% | 913.78 | 1,030.04 | 431.90 |
| CPython | 3,248,820 | 3,248,820 | 3,557,316 | -8.67% | 187.85 | 183.51 | 71.17 |
| CLDR | 392,469 | 415,848 | 573,075 | -27.44% | 99.63 | 99.29 | 37.71 |

## enwik9를 제외한 4종

enwik9 한 파일이 입력 바이트의 약 77%를 차지합니다. 이 표로 나머지 자료에 대한 결과를 따로 볼 수 있습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 시간 ms |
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

## 선택한 변환과 비용

| 자료 | 방식 | UTF-8 + Zstd | UTF-8 + ANS | Phrases + ANS | 전체 그룹 |
| --- | --- | ---: | ---: | ---: | ---: |
| 신규 | 0.21 Balanced | 5 | 0 | 0 | 9 |
| 신규 | 0.21 Fast | 0 | 0 | 0 | 9 |
| 신규 | 0.21 Deep | 2 | 3 | 4 | 9 |
| 신규 | 0.21 Balanced + phrases | 5 | 0 | 3 | 9 |
| 개발 | 0.21 Balanced | 1 | 0 | 0 | 1 |
| 개발 | 0.21 Fast | 0 | 0 | 0 | 1 |
| 개발 | 0.21 Deep | 0 | 1 | 0 | 1 |
| 개발 | 0.21 Balanced + phrases | 1 | 0 | 0 | 1 |
| 기존 | 0.21 Balanced | 0 | 0 | 0 | 30 |
| 기존 | 0.21 Fast | 0 | 0 | 0 | 23 |
| 기존 | 0.21 Deep | 0 | 0 | 14 | 30 |
| 기존 | 0.21 Balanced + phrases | 0 | 0 | 14 | 30 |

enwik9 10개 그룹은 0.21 Deep과 Balanced + phrases에서 모두 구문 압축을 사용했습니다. Balanced + phrases는 193,825,737바이트로 Deep보다 +1.83% 컸습니다. 두 설정의 압축 시간은 680.53초와 2,627.59초였습니다.

SQLite에서 Balanced + phrases가 0.21 Balanced보다 6,945바이트 커졌습니다. SQLite 그룹은 구문 압축을 쓰지 않았습니다. 시간 측정에 따라 4개 그룹 중 하나가 정수 열 처리 대신 인덱스 처리를 선택했습니다. 시간에 의존하는 선택은 재실행 때 달라질 수 있습니다.

## 계산과 검증

Windows 11, AMD Ryzen 7 7800X3D, 메모리 64 GiB, CPython 3.15.0, Zstd 1.5.7, bsdtar 3.8.9에서 측정했습니다. 한 컴퓨터에서 반복한 측정입니다.

**파일 복원**은 ACA의 검증과 최종 경로 게시, 또는 출력 디렉터리 생성과 TAR 프로세스 호출을 포함합니다. ACA는 그룹 복원 작업자 4개와 512 MiB 목표치를 사용합니다. 이 값은 프로세스 전체의 메모리 상한을 뜻하지 않습니다. 작은 문서는 프로세스 시작 시간과 파일 생성 비용이 결과에 큰 영향을 줍니다.

**메모리 복원**은 미리 읽은 독립 그룹 또는 전체 TAR를 한 스레드로 풀고 SHA-256을 확인합니다. ACA는 그룹별로, 외부 압축기는 TAR 전체를 해시합니다. TAR 헤더와 패딩도 복원하며 처리량의 분자는 항상 원문 바이트입니다. XZ는 256 MiB 제한으로 풉니다. 대형 TAR의 Zstd는 전체 프레임을 한 번에 받도록 별도로 빌드한 벤치마크 전용 모듈을 사용합니다. 이 모듈은 일반 ACA 설치에 들어가지 않습니다.

**계산**은 텍스트 9회, 기존 자료 5회씩 순서를 바꿔 측정했습니다. 자료별 시간 중앙값을 합친 뒤 원문 MiB 합계를 그 시간으로 나눕니다. 압축 크기는 메타데이터를 포함한 독립 아카이브의 합입니다. 파일 시간 단축 회차는 같은 회차의 시간 합계를 비교합니다. 1 MiB는 1,048,576바이트입니다. 운영체제 캐시는 비우지 않았습니다.

**검증**은 아카이브 150개를 새로 만든 뒤 측정 전후의 SHA-256을 대조했습니다. 기존 5종의 외부 아카이브 15개는 0.14와 바이트가 같습니다. 파일과 메모리 각 1,150건은 매번 측정 밖에서 원문 파일별 길이와 SHA-256을 다시 확인했습니다. 별도 105건은 0.20 아카이브 45개를 새 리더로, 0.21 아카이브 60개를 ACA 네이티브 모듈 없이 검증했습니다.

## 압축 소요 시간 · 초

각 아카이브를 한 번 만든 경과 시간입니다. ACA는 작업자 4개를 사용했고 설정 탐색, 기준 TAR 준비, 최종 복원 검증은 제외했습니다. 압축 시 다른 작업이 동시에 실행되었으므로 이 표는 소요 시간의 규모를 파악할 때만 사용하세요. 독립 복원 측정은 압축 작업을 마친 뒤 진행했습니다.

| 방식 | 신규 9종 | 개발 1종 | 기존 5종 | enwik9 |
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

## 공개 원본과 기여자

Universal Dependencies r2.15의 아래 8개 트리뱅크는 각각 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)입니다. 해당 프로젝트가 공개한 기여자를 표에 적었습니다. `# text =`로 시작하는 행에서 접두어와 바로 뒤의 공백 한 개까지 제거하고, 원문 순서로 LF를 붙였습니다. 나머지 공백, 문장부호, 유니코드 표현을 바꾸지 않았습니다. `train`은 원본 파일명에 들어 있습니다. ACA 개발에 사용한 자료는 이 중 Korean Kaist 하나입니다.

| 자료 | 고정한 원본 | 기여자 | 문장 수 |
| --- | --- | --- | ---: |
| [Korean-Kaist](https://universaldependencies.org/treebanks/ko_kaist/index.html) | [ko_kaist-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-Kaist/r2.15/ko_kaist-ud-train.conllu) | Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun | 23,010 |
| [Korean-GSD](https://universaldependencies.org/treebanks/ko_gsd/index.html) | [ko_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-GSD/r2.15/ko_gsd-ud-train.conllu) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun | 4,400 |
| [Japanese-GSD](https://universaldependencies.org/treebanks/ja_gsd/index.html) | [ja_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Japanese-GSD/r2.15/ja_gsd-ud-train.conllu) | Mai Omura, Yusuke Miyao, Hiroshi Kanayama, Hiroshi Matsuda, Aya Wakasa, Kayo Yamashita, Masayuki Asahara, Takaaki Tanaka, Yugo Murawaki, Yuji Matsumoto, Shinsuke Mori, Sumire Uematsu, Ryan McDonald, Joakim Nivre, Daniel Zeman | 7,050 |
| [Chinese-GSD](https://universaldependencies.org/treebanks/zh_gsd/index.html) | [zh_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Chinese-GSD/r2.15/zh_gsd-ud-train.conllu) | Mo Shen, Ryan McDonald, Daniel Zeman, Peng Qi | 3,997 |
| [Russian-GSD](https://universaldependencies.org/treebanks/ru_gsd/index.html) | [ru_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Russian-GSD/r2.15/ru_gsd-ud-train.conllu) | Ryan McDonald, Vitaly Nikolaev, Olga Lyashevskaya | 3,850 |
| [English-EWT](https://universaldependencies.org/treebanks/en_ewt/index.html) | [en_ewt-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/r2.15/en_ewt-ud-train.conllu) | Natalia Silveira, Timothy Dozat, Christopher Manning, Sebastian Schuster, Ethan Chi, John Bauer, Miriam Connor, Marie-Catherine de Marneffe, Nathan Schneider, Sam Bowman, Hanzhi Zhu, Daniel Galbraith | 12,544 |
| [German-GSD](https://universaldependencies.org/treebanks/de_gsd/index.html) | [de_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_German-GSD/r2.15/de_gsd-ud-train.conllu) | Slav Petrov, Wolfgang Seeker, Ryan McDonald, Joakim Nivre, Daniel Zeman, Adriane Boyd, Verena Blaschke | 13,814 |
| [Vietnamese-VTB](https://universaldependencies.org/treebanks/vi_vtb/index.html) | [vi_vtb-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Vietnamese-VTB/r2.15/vi_vtb-ud-train.conllu) | Lương Nguyễn Thị, Linh Hà Mỹ, Phương Lê Hồng, Huyền Nguyễn Thị Minh | 1,400 |

Canterbury Large의 `bible.txt`와 `world192.txt`는 [Linköping 대학 실습 자료](https://isy.gitlab-pages.liu.se/icg/courses/TSBK08/lab.html)의 [large.zip](https://isy.gitlab-pages.liu.se/icg/courses/TSBK08/large.zip)에서 그대로 꺼냈습니다. [Data Compression의 사본](https://www.data-compression.info/files/corpora/largecanterburycorpus.zip)과 ZIP의 SHA-256도 일치했습니다. 소스 배포본은 원문과 압축 표본을 제외합니다. 원문에는 각 출처의 조건이 적용됩니다.

기존 5종은 아래 여섯 파일을 사용했습니다. 링크의 내용이 바뀌면 JSON에 고정한 SHA-256과 일치하는 사본이 필요합니다.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## 재현 방법

0.21.0 소스 루트에서 CPython 3.14 이상과 확장형 네이티브 모듈을 사용하세요. `--reference`는 별도 디렉터리에 설치한 신뢰할 수 있는 0.20.0 패키지와 해당 네이티브 모듈의 상위 경로입니다. 비교기는 두 설치에서 코드를 불러옵니다. TAR 리더는 Zstd와 XZ를 지원해야 합니다. `--tar`로 경로를 지정할 수 있습니다.

온라인 준비 명령은 위의 원본 9개를 내려받아 원본과 결과의 SHA-256을 모두 확인합니다. 새 `texts` 디렉터리에는 14,541,373바이트의 텍스트만 남습니다. 원본을 이미 받았다면 첫 명령을 `python -m examples.text_inputs downloads texts`로 바꾸세요.

```powershell
python -m examples.fetch_texts texts
python -m examples.compare_phrases --inputs texts --reference ../ACA-0.20-install --portable --memory-test > texts.jsonl
```

대형 자료는 위의 파일명으로 `downloads`에 저장하세요. 전체 TAR를 메모리에서 풀려면 별도 빌드 디렉터리와 C 컴파일러, setuptools가 필요합니다. 아래 명령은 확인된 라이브러리 소스를 받고 전용 리더를 컴파일합니다. 메모리 수치를 생략하려면 마지막 비교 명령에서 `--memory-test`를 빼고 이 빌드 단계도 생략하세요.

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

비교기가 임시 디렉터리에 원문과 TAR, 모든 압축본, 복원 디렉터리를 만듭니다. `--scratch`로 여유 공간이 있는 위치를 지정하세요. 비교가 끝나면 이 임시 디렉터리를 자동으로 정리합니다. 사용자가 준비한 `downloads`, `texts`, 결과 로그는 그대로 유지합니다.

동봉된 JSON의 수치와 HTML을 다시 확인할 때는 `python -m unittest tests.test_results21`을 실행합니다. JSON에는 아카이브별 크기·해시, 시간 원자료, 변환 선택 횟수, 본 측정 전 고정한 자료 목록과 코드 해시가 있습니다.
