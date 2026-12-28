# ACA 0.20 · 뒤집힌 경계선과 소수 자릿수를 재사용하는 방법

[English](PUBLIC-0.20.md) · [HTML](PUBLIC-0.20.html) · [CSV](results/public-0.20.csv) · [JSON](results/public-0.20.json) · [AC17](GRIDS.md)

**처음 본 공개 자료 7종에서 기본 설정으로 1,104,644바이트를 873,257바이트로 줄였습니다.** 0.19와 비교해 20.95%, TAR + XZ 9e보다 29.71% 작습니다. 파일 복원 속도는 0.19의 220.28에서 217.82 MiB/s로 바뀌었습니다(-1.12%). 같은 회차의 시간 합계로 비교하면 9회 중 3회 빨랐습니다.

## 신규 공개 자료 7종 · 10,178,083바이트

개발에 쓴 자료는 제외했습니다. 파일 이름과 버전, 압축 관련 코드와 C 모듈의 해시를 고정한 후에 자료를 받았습니다. 각 압축 크기는 서로 독립적인 7개 압축 파일의 합입니다.

가장 작은 합계는 0.20 Deep의 846,727바이트입니다. 파일 복원은 0.19 Fast가 245.46 MiB/s, 메모리 복원은 TAR + Zstd 22가 805.22 MiB/s로 가장 빨랐습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.19 | 1,104,644 | 10.853% | 220.28 | 423.03 | 44.06 |
| ACA 0.20 | 873,257 | 8.580% | 217.82 | 424.60 | 44.56 |
| 0.19 Fast | 1,128,049 | 11.083% | 245.46 | 529.31 | 39.54 |
| 0.20 Fast | 897,566 | 8.819% | 239.35 | 497.73 | 40.55 |
| 0.19 Deep | 1,034,134 | 10.160% | 128.41 | 179.81 | 75.59 |
| 0.20 Deep | 846,727 | 8.319% | 144.72 | 211.61 | 67.07 |
| 0.20 (–grids) | 1,104,644 | 10.853% | 227.90 | 447.56 | 42.59 |
| TAR + Zstd 6 | 1,932,150 | 18.983% | 119.38 | 789.79 | 81.31 |
| TAR + Zstd 22 | 1,330,451 | 13.072% | 131.72 | 805.22 | 73.69 |
| TAR + XZ 9e | 1,242,332 | 12.206% | 81.47 | 164.94 | 119.14 |

같은 설정으로 두 버전을 비교했습니다. 크기는 음수, 속도는 양수면 개선입니다.

| 0.20 설정 | 크기 변화 | 파일 속도 변화 | 메모리 속도 변화 | 더 빠른 파일 복원 |
|---|---:|---:|---:|---:|
| ACA 0.20 | -20.95% | -1.12% | +0.37% | 3/9 |
| 0.20 Fast | -20.43% | -2.49% | -5.97% | 2/9 |
| 0.20 Deep | -18.12% | +12.70% | +17.68% | 9/9 |

- 자료 6종이 줄었고 예산 기록의 크기는 같았습니다. 0.20에서 행 참조와 새 숫자 예측만 끄면 7종 모두 0.19 기본 설정과 크기가 같습니다.
- 줄어든 231,387바이트의 76.1%가 미국 카운티 경계 한 건에서 나왔습니다. 이를 제외한 6종도 563,902에서 508,515바이트로 9.82% 줄었습니다. 6종의 파일 복원은 184.29에서 189.54 MiB/s로 바뀌었습니다.
- 미국 카운티 경계에는 좌표쌍처럼 완전히 일치하는 행이 많습니다. 35,069개를 앞에서 복원한 원본 행으로 참조했습니다. 방향을 거꾸로 기록한 경계도 일치하는 행마다 재사용할 수 있습니다. 두 버전의 압축 크기는 540,742바이트와 364,742바이트입니다.
- 투르 드 프랑스에서는 행 참조 없이 숫자 열 2개의 자릿수를 공유해 156,130에서 137,842바이트로 줄었습니다. 3D 타일 정보의 숫자 열 7개 가운데 4개는 자릿수를 공유했고 4개는 간격을 2의 거듭제곱으로 나눠 예측했습니다. 그중 한 열은 두 방법을 함께 썼습니다. 각 값의 차이와 표기 정보를 보존하므로 복원할 때 반올림으로 원본 자릿수가 사라지지 않습니다.
- Deep은 0.19 Deep보다 크기가 -18.12%, 파일 처리량이 +12.70% 변했습니다. 원본을 메모리로 푸는 속도는 TAR + Zstd 22가 805.22 MiB/s로 가장 높았습니다. 파일 복원에는 외부 TAR 프로그램을 시작하고 파일을 쓰는 시간도 듭니다. 입력이 작을수록 이 비용의 비중이 커질 수 있습니다.
- TAR + XZ 9e와 비교한 0.20 기본 설정의 파일 속도 변화는 +167.35%, 메모리 속도 변화는 +157.42%입니다.

## 복원기만 바꾸면 어떻게 달라지나

위 표는 각 버전으로 새로 압축한 결과입니다. 이번에는 0.19 기본 설정의 압축본 16개를 그대로 두고 두 복원기로 각각 파일·메모리 9회씩 총 576회 풀었습니다. 각 압축본의 SHA-256을 전후로 확인하고 복원한 모든 내용을 대조했습니다. 새 형식의 기여를 제외한 복원기 차이를 봅니다. 표의 속도 단위는 MiB/s입니다.

AC16 소수 행에는 0.19가 소수 예측을 실제 사용한 Canada, Airports, Countries, Winds, DJI, Tour de France, 3D tiles, Ribbon, Meteorites 자료가 포함됩니다. 앞의 세 행과 일부 겹치며 따로 합산하지 않습니다.

| 입력 | 0.19 파일 | 0.20 파일 | 속도 변화 | 더 빠른 회차 | 0.19 메모리 | 0.20 메모리 | 속도 변화 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 신규 7종 | 222.40 | 228.01 | +2.52% | 8/9 | 420.27 | 437.82 | +4.17% |
| 개발 9종 | 368.87 | 372.93 | +1.10% | 8/9 | 615.46 | 638.05 | +3.67% |
| 전체 16종 | 314.91 | 320.02 | +1.62% | 8/9 | 549.12 | 570.21 | +3.84% |
| AC16 소수 9종 | 265.48 | 274.59 | +3.43% | 8/9 | 425.53 | 449.76 | +5.70% |

동일한 0.19 압축 파일로 비교하면 신규 자료 7종의 파일 복원 속도는 222.40에서 228.01 MiB/s로 올랐습니다. 0.20 형식으로 다시 압축한 실험에서는 카운티 경계의 파일 복원 중앙값이 8.04에서 9.54ms로 늘었고, 투르 드 프랑스는 9.40에서 8.86ms로 줄었습니다. 신규 자료 합산 파일 복원 시간은 회차에 따라 우열이 바뀌었습니다. 작은 차이는 다른 환경에서도 재현되는지 확인해야 합니다.

## 개발 자료 9종을 포함한 전체 16종 · 39,123,541바이트

가장 작은 합계는 0.20 Deep의 2,717,377바이트입니다. 파일 복원은 0.20 Fast가 330.63 MiB/s, 메모리 복원은 TAR + Zstd 22가 840.18 MiB/s로 가장 빨랐습니다.

| 방식 | 압축 바이트 | 원본 대비 | 파일 MiB/s | 메모리 MiB/s | 파일 ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.19 | 3,311,050 | 8.463% | 311.69 | 552.79 | 119.71 |
| ACA 0.20 | 2,858,833 | 7.307% | 315.81 | 574.42 | 118.14 |
| 0.19 Fast | 3,334,455 | 8.523% | 325.32 | 597.82 | 114.69 |
| 0.20 Fast | 2,900,169 | 7.413% | 330.63 | 606.37 | 112.85 |
| 0.19 Deep | 3,121,408 | 7.978% | 171.65 | 227.06 | 217.37 |
| 0.20 Deep | 2,717,377 | 6.946% | 183.01 | 247.16 | 203.87 |
| 0.20 (–grids) | 3,311,050 | 8.463% | 320.21 | 576.64 | 116.52 |
| TAR + Zstd 6 | 6,050,230 | 15.464% | 190.25 | 824.83 | 196.12 |
| TAR + Zstd 22 | 4,650,860 | 11.888% | 202.85 | 840.18 | 183.94 |
| TAR + XZ 9e | 4,281,788 | 10.944% | 118.43 | 206.03 | 315.05 |

| 0.20 설정 | 크기 변화 | 파일 속도 변화 | 메모리 속도 변화 | 더 빠른 파일 복원 |
|---|---:|---:|---:|---:|
| ACA 0.20 | -13.66% | +1.32% | +3.91% | 9/9 |
| 0.20 Fast | -13.02% | +1.63% | +1.43% | 4/9 |
| 0.20 Deep | -12.94% | +6.62% | +8.85% | 9/9 |

기본 설정에서 16종 중 10종이 줄었고 6종이 같았습니다. 크기가 늘어난 자료는 없었습니다. 크기는 0.19보다 -13.66%, TAR + XZ 9e보다 -33.23% 변했습니다. 기본 설정은 비슷한 크기의 후보가 있으면 실제 복원 시간도 고려합니다. 같은 입력을 다시 압축해도 선택이 달라질 수 있습니다.

## 0.20 기본 설정에서 쓴 기능

복사한 원본 바이트는 참조가 재현하는 범위입니다. 실제로 절약한 크기는 두 번째 열에서 확인하세요. 한 숫자 열이 자릿수 공유와 이진 간격을 함께 쓸 수 있습니다.

| 자료 | 0.19 대비 바이트 | 행 참조 | 복사한 원본 바이트 | 새 숫자 열 | 자릿수 공유 | 이진 간격 |
|---|---:|---:|---:|---:|---:|---:|
| Counties | -176,000 | 35,069 | 877,558 | 5 | 5 | 0 |
| Amsterdam | -22,173 | 1,364 | 71,991 | 4 | 4 | 0 |
| Tour de France | -18,288 | 0 | 0 | 2 | 2 | 0 |
| 3D tiles | -10,850 | 0 | 0 | 7 | 4 | 4 |
| Ribbon | -349 | 5,598 | 495,708 | 2 | 2 | 0 |
| Meteorites | -3,727 | 13,937 | 124,542 | 3 | 3 | 0 |
| Budget | +0 | 0 | 0 | 0 | 0 | 0 |
| Canada | -5,220 | 0 | 0 | 3 | 3 | 0 |
| Airports | +0 | 0 | 0 | 0 | 0 | 0 |
| Flights 200k | +0 | 0 | 0 | 0 | 0 | 0 |
| Movies | +0 | 0 | 0 | 0 | 0 | 0 |
| Countries | -203,803 | 19,471 | 428,386 | 4 | 4 | 4 |
| Earthquakes | +0 | 0 | 0 | 0 | 0 | 0 |
| Winds | -10,379 | 0 | 0 | 2 | 2 | 0 |
| DJI | -1,428 | 0 | 0 | 4 | 4 | 0 |
| Football | +0 | 0 | 0 | 0 | 0 | 0 |

## 자료별 설정

AC17 그룹은 새 방식을 실제 사용한 그룹 수와 전체 그룹 수를 함께 표시합니다. 계획에서 후보로 채택해도 실제로는 다른 방식이 이길 수 있습니다.

| 데이터 | 설정 | 0.19 바이트 | 0.20 바이트 | 크기 변화 | 0.19 MiB/s | 0.20 MiB/s | AC17 그룹 |
|---|---|---:|---:|---:|---:|---:|---:|
| Canada | 기본 | 261,973 | 256,753 | -1.99% | 245.01 | 247.04 | 1/1 |
| Canada | Fast | 261,973 | 261,973 | 0.00% | 242.14 | 247.16 | 0/1 |
| Canada | Deep | 248,599 | 243,946 | -1.87% | 126.12 | 128.07 | 1/1 |
| Airports | 기본 | 642,845 | 642,845 | 0.00% | 526.13 | 506.93 | 0/1 |
| Airports | Fast | 642,845 | 642,845 | 0.00% | 527.26 | 518.97 | 0/1 |
| Airports | Deep | 587,145 | 587,145 | 0.00% | 250.03 | 248.41 | 0/1 |
| Flights 200k | 기본 | 413,373 | 413,373 | 0.00% | 679.89 | 675.01 | 0/1 |
| Flights 200k | Fast | 413,373 | 413,373 | 0.00% | 703.75 | 690.07 | 0/1 |
| Flights 200k | Deep | 407,120 | 405,976 | -0.28% | 318.14 | 302.73 | 1/1 |
| Movies | 기본 | 95,642 | 95,642 | 0.00% | 273.09 | 276.46 | 0/1 |
| Movies | Fast | 95,642 | 95,642 | 0.00% | 277.97 | 286.43 | 0/1 |
| Movies | Deep | 88,056 | 88,056 | 0.00% | 179.35 | 177.80 | 0/1 |
| Countries | 기본 | 547,576 | 343,773 | -37.22% | 235.79 | 259.99 | 1/1 |
| Countries | Fast | 547,576 | 343,773 | -37.22% | 230.18 | 272.26 | 1/1 |
| Countries | Deep | 528,270 | 328,103 | -37.89% | 109.81 | 137.59 | 1/1 |
| Earthquakes | 기본 | 92,752 | 92,752 | 0.00% | 215.79 | 222.91 | 0/1 |
| Earthquakes | Fast | 92,752 | 92,752 | 0.00% | 223.85 | 219.35 | 0/1 |
| Earthquakes | Deep | 85,799 | 85,799 | 0.00% | 145.31 | 141.79 | 0/1 |
| Winds | 기본 | 97,080 | 86,701 | -10.69% | 102.80 | 122.52 | 1/1 |
| Winds | Fast | 97,080 | 97,080 | 0.00% | 101.77 | 122.48 | 0/1 |
| Winds | Deep | 91,813 | 82,333 | -10.33% | 69.49 | 81.09 | 1/1 |
| DJI | 기본 | 38,011 | 36,583 | -3.76% | 54.29 | 57.09 | 1/1 |
| DJI | Fast | 38,011 | 38,011 | 0.00% | 55.59 | 57.68 | 0/1 |
| DJI | Deep | 35,540 | 34,360 | -3.32% | 41.16 | 40.60 | 1/1 |
| Football | 기본 | 17,154 | 17,154 | 0.00% | 279.33 | 286.79 | 0/1 |
| Football | Fast | 17,154 | 17,154 | 0.00% | 286.77 | 284.00 | 0/1 |
| Football | Deep | 14,932 | 14,932 | 0.00% | 253.63 | 252.96 | 0/1 |
| Counties | 기본 | 540,742 | 364,742 | -32.55% | 381.55 | 321.70 | 1/1 |
| Counties | Fast | 540,742 | 364,742 | -32.55% | 384.18 | 318.58 | 1/1 |
| Counties | Deep | 488,082 | 350,682 | -28.15% | 114.92 | 148.77 | 1/1 |
| Amsterdam | 기본 | 143,783 | 121,610 | -15.42% | 190.11 | 179.53 | 1/1 |
| Amsterdam | Fast | 143,783 | 121,610 | -15.42% | 200.29 | 176.42 | 1/1 |
| Amsterdam | Deep | 135,441 | 118,687 | -12.37% | 86.91 | 89.16 | 1/1 |
| Tour de France | 기본 | 156,130 | 137,842 | -11.71% | 205.59 | 217.97 | 1/1 |
| Tour de France | Fast | 156,130 | 137,842 | -11.71% | 202.25 | 227.39 | 1/1 |
| Tour de France | Deep | 151,648 | 134,129 | -11.55% | 140.03 | 155.96 | 1/1 |
| 3D tiles | 기본 | 140,705 | 129,855 | -7.71% | 199.37 | 199.26 | 1/1 |
| 3D tiles | Fast | 140,705 | 140,705 | 0.00% | 201.28 | 199.36 | 0/1 |
| 3D tiles | Deep | 135,767 | 125,281 | -7.72% | 113.21 | 110.76 | 1/1 |
| Ribbon | 기본 | 9,338 | 8,989 | -3.74% | 208.76 | 228.49 | 1/1 |
| Ribbon | Fast | 9,338 | 8,989 | -3.74% | 213.44 | 228.09 | 1/1 |
| Ribbon | Deep | 9,250 | 8,831 | -4.53% | 195.89 | 211.62 | 1/1 |
| Meteorites | 기본 | 95,031 | 91,304 | -3.92% | 180.06 | 186.74 | 1/1 |
| Meteorites | Fast | 116,585 | 102,912 | -11.73% | 279.39 | 273.49 | 1/1 |
| Meteorites | Deep | 95,031 | 90,202 | -5.08% | 177.95 | 189.82 | 1/1 |
| Budget | 기본 | 18,915 | 18,915 | 0.00% | 95.94 | 95.63 | 0/1 |
| Budget | Fast | 20,766 | 20,766 | 0.00% | 113.76 | 113.95 | 0/1 |
| Budget | Deep | 18,915 | 18,915 | 0.00% | 95.92 | 97.57 | 0/1 |

## 압축 시간

16종의 계획 수립 시간과 압축 시간을 각각 합했습니다. 다른 작업과 겹친 단일 관측입니다. 압축 속도 순위로 해석하기 어렵습니다. TAR를 조립하는 시간은 제외했습니다.

| 방식 | 계획 시간 (초) | 압축 시간 (초) |
|---|---:|---:|
| ACA 0.19 | 63.42 | 51.76 |
| ACA 0.20 | 85.79 | 65.00 |
| 0.19 Fast | 48.04 | 41.17 |
| 0.20 Fast | 70.54 | 55.57 |
| 0.19 Deep | 119.83 | 143.72 |
| 0.20 Deep | 162.76 | 181.21 |
| 0.20 (–grids) | 63.49 | 51.02 |
| TAR + Zstd 6 | — | 0.29 |
| TAR + Zstd 22 | — | 12.77 |
| TAR + XZ 9e | — | 11.26 |

## 측정 조건

- Windows 11, Ryzen 7 7800X3D, RAM 64 GiB, Python 3.15.0, Zstd 1.5.7, bsdtar 3.8.9를 사용했습니다. 1 MiB는 1,048,576바이트입니다.
- 외부 AI 없이 확장자별 계획, 3 MiB 표본 한도, `--optimize`, 압축 작업자 최대 4개를 사용했습니다. Fast는 `--goal fast`, Deep은 `--goal smallest --deep`입니다. `–grids` 대조군에서는 0.20 기본 설정에서 행 참조와 새 격자 예측만 껐습니다. 160개 아카이브를 모두 새로 만들었습니다.
- OS 캐시가 따뜻한 상태에서 9회씩 순서를 바꿨습니다. 처리량은 전체 원본 MiB를 각 자료의 복원 시간 중앙값 합으로 나눈 값입니다. 승수는 회차별 파일 복원 시간 합계가 0.19의 대응 설정보다 짧았던 횟수입니다. 작은 차이에는 측정 오차가 섞입니다.
- 파일 복원 1,440회는 ACA의 무결성 검사와 완성 파일 배치까지, 외부 도구는 TAR 명령 실행 전체를 쟀습니다. ACA의 복원 작업자는 최대 4개에 메모리 목표 512 MiB였고, 각 입력은 한 그룹이었습니다. 외부 명령은 기본 병렬 설정을 썼습니다. 매번 계측 직후 이름·크기·SHA-256을 검증했습니다.
- 메모리 복원 1,440회는 미리 읽은 압축 본문을 순차적으로 풀면서 SHA-256까지 쟀습니다. TAR는 헤더와 패딩도 풀었습니다. 처리량 기준은 논리 원본이며 실제 풀린 크기는 각 기록의 `decoded_bytes`에 있습니다. 매번 파일 내용도 다시 검증했습니다. 두 복원 실험은 작업 범위가 다릅니다.
- 0.20으로 이전 버전 기본 압축본 16개를 읽고, 순수 Python으로 새 기본 압축본 16개를 풀었습니다. 전부 원본과 일치했습니다. 단일 JSON 파일의 결과만으로 대규모 혼합 프로젝트의 용량이나 처음 읽는 디스크에서의 속도를 예측할 수 없습니다.

## 재현 방법

아래 16개 파일을 표기된 원래 이름으로 빈 `inputs` 폴더에 넣고 SHA-256을 확인하세요. 각 입력에 파일이 하나씩 있습니다.

0.20.0 소스와 확장 커널, XZ와 Zstd를 지원하는 bsdtar가 필요합니다. 별도 `installed-019` 폴더에 신뢰하는 0.19.0과 해당 확장 커널을 설치합니다. 첫 명령은 모두 새로 압축하므로 비용 측정 결과에 따라 코덱과 크기가 달라질 수 있습니다. 두 번째 명령은 각 입력을 0.19 기본 설정으로 한 번 압축하고 두 복원기로 비교합니다. 공개된 측정에서는 첫 실험에서 만든 0.19 압축본을 그대로 사용했습니다. 세 번째 명령은 이 배포본에 포함된 기록으로 그래프를 다시 만듭니다.

```sh
python -m examples.compare_grids --inputs inputs --reference installed-019 --rounds 9 --portable --memory-test > trials.jsonl
python -m examples.same_archive --inputs inputs --reference installed-019 --rounds 9 > readers.jsonl
python -m examples.grid_dashboard rebuilt.html
python -m unittest tests.test_grids tests.test_compare_grids tests.test_results20
```

- [canada.json](https://raw.githubusercontent.com/miloyip/nativejson-benchmark/478d5727c2a4048e835a29c65adecc7d795360d5/data/canada.json) · 2,251,051 B · `f83b3b354030d5dd58740c68ac4fecef64cb730a0d12a90362a7f23077f50d78`
- [airports.json](https://raw.githubusercontent.com/mwgg/Airports/a89e4e0dda9d9878337e2da190ebe1ef1d6af705/airports.json) · 9,032,143 B · `a7754cbe722ea21f0f9ab1ef07f4f07ee1e85b9cc99191ebde0b49fabb3c149a`
- [flights-200k.json](https://cdn.jsdelivr.net/npm/vega-datasets@3/data/flights-200k.json) · 9,863,892 B · `82c60682ccdec1a9cf1102b2a011bef789243053f1ac01a531580c72be3d8bc0`
- [movies.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/movies.json) · 1,399,981 B · `e63c499759e3b07b49563e036f55290f87feb56def8703ec049ca305ab1523d3`
- [ne_50m_admin_0_countries.geojson](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/ca96624a56bd078437bca8184e78163e5039ad19/geojson/ne_50m_admin_0_countries.geojson) · 3,083,490 B · `3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb`
- [earthquakes.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/earthquakes.json) · 1,219,853 B · `a42702a83ffbae679f95d1fa53e2cae0bae13b21e599a68cdd50a44fc52129f7`
- [winds.json](https://raw.githubusercontent.com/apache/echarts-examples/d28faadbb524af6bc9c267f1ef34479e35fd273f/public/data-gl/asset/data/winds.json) · 699,510 B · `4698360142cde148ecb14f4a4aacfc6f355301d49568c23824d551ee1567182c`
- [stock-DJI.json](https://raw.githubusercontent.com/apache/echarts-examples/d28faadbb524af6bc9c267f1ef34479e35fd273f/public/data/asset/data/stock-DJI.json) · 188,358 B · `04b669ab66e218641963078db8c70fc7496dddfff1dd2f7fbdd64fd1939c5f51`
- [football.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/football.json) · 1,207,180 B · `89db986ec1fe0c2ef88cc56f6c7bfb22a4928735c4d6fc0055fc2745af316f3a`
- [geojson-counties-fips.json](https://raw.githubusercontent.com/plotly/datasets/0c447c47b757ad74edecab31f0d72f849d2e67c2/geojson-counties-fips.json) · 3,216,816 B · `e540149b7525e71ee6b6cab6dea2a95205f11e0c3e7374d27a7c9c47ea96e8c0`
- [amsterdam.geojson](https://raw.githubusercontent.com/codeforgermany/click_that_hood/48ba05ad4c6969e3b3c25735492169227ae411f1/public/data/amsterdam.geojson) · 733,575 B · `1a46521edb8c624661daf7b616cc6e992c63476c8394effa1424186105eeeb9f`
- [tour_de_france_2023_mountain_stages.json](https://raw.githubusercontent.com/visgl/deck.gl-data/ab67a55191af06cd65a9880930109d1a31d4ba4f/examples/terrain/tour_de_france_2023_mountain_stages.json) · 2,026,160 B · `b9290d14b4f83ee199e1c4371fe6e098846ee0e3fb8f0d65b181b773ad150be8`
- [tileset.json](https://raw.githubusercontent.com/visgl/deck.gl-data/ab67a55191af06cd65a9880930109d1a31d4ba4f/3d-tiles/555Market/tileset.json) · 1,024,599 B · `f8aa32d3181ea26d388805464fff05331071c42a14b5c039c0bfa47e5a4fea75`
- [3d-ribbon.json](https://raw.githubusercontent.com/plotly/datasets/0c447c47b757ad74edecab31f0d72f849d2e67c2/3d-ribbon.json) · 823,218 B · `fd0aeda5c6c567d3149cf4e6fa1ea71a2cf10c884f55df45a1c269f00eb88cdd`
- [meteorites.json](https://raw.githubusercontent.com/visgl/deck.gl-data/ab67a55191af06cd65a9880930109d1a31d4ba4f/examples/icon/meteorites.json) · 1,962,362 B · `ed83647c889ff9b985ab1dab806f6fd58cd41211ee6868574f095d1f686fb282`
- [budget.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/budget.json) · 391,353 B · `13eeecc0993fc767df37eac8e151522a5bdaee78adcd3e7e37fe10c9ca71ea96`

[Plotly](https://github.com/plotly/datasets)의 [미국 카운티 경계](https://plotly.com/python/choropleth-maps/)와 3D 리본, [Click That ’Hood](https://github.com/codeforgermany/click_that_hood)의 암스테르담, [deck.gl 예제 자료](https://github.com/visgl/deck.gl-data)의 투르 드 프랑스·3D 타일·운석, [Vega의 예산 자료](https://vega.github.io/vega-datasets/datasets/budget/)가 이번 신규 자료입니다. 개발 자료는 [Natural Earth](https://github.com/nvkelso/natural-earth-vector)의 국경, [Apache ECharts 예제](https://github.com/apache/echarts-examples)의 바람과 주가, Vega Datasets의 [지진](https://vega.github.io/vega-datasets/datasets/earthquakes/)·[축구](https://vega.github.io/vega-datasets/datasets/football/)·[항공편](https://vega.github.io/vega-datasets/datasets/flights_200k/)·[영화](https://vega.github.io/vega-datasets/datasets/movies/), [mwgg/Airports](https://github.com/mwgg/Airports)의 공항과 [nativejson-benchmark](https://github.com/miloyip/nativejson-benchmark)의 캐나다 좌표를 사용했습니다. 원본의 이용 조건은 각 배포처를 확인하세요. 이 프로젝트에는 측정 기록만 포함합니다.
