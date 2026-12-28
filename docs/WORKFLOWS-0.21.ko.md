# ACA 0.21과 이전 버전 사용 예시

이 문서는 0.21 기준의 예시와 이전 버전의 명령을 보존합니다. 안내에 나오는 명령은 저장소 최상위 폴더에서 실행하세요. 현재 버전은 [한국어 시작 안내](../README.ko.md)와 [호환성 표](TABLES.md#try-a-stable-snapshot)를 참고하세요.

**에이전트가 압축 규칙을 직접 작성하고, 복원은 AI 없이 실행합니다.**

[English](WORKFLOWS-0.21.md) · [MCP 연결](MCP.md) · [압축 형식](FORMAT.md) · [0.21 비교 보고서](PUBLIC-0.21.ko.md) · [대화형 결과](PUBLIC-0.21.html) · [이전 측정](BENCHMARKS.md) · [MIT](../LICENSE)

ACA는 여러 시점의 분석 자료, DB 사본, 숫자 배열 등을 함께 보관하는 실험용 무손실 압축기입니다. 0.2.0부터 MCP에 연결된 에이전트가 표본 통계에서 반복 간격을 찾고, 예측식과 데이터 재배열 순서를 작성할 수 있습니다. ACA가 내장 방식 7개와 비교해 이득이 있는 규칙을 고릅니다. 복원에는 아카이브와 호환되는 판독기만 필요합니다.

## 1. 바로 실행하기

표준 모듈 `compression.zstd`가 있는 Python 3.14 이상을 사용하세요. 소스 폴더에서 아래 한 줄을 실행하면 임시 공간에 합성 데이터만 만들고 압축, 검증, 복원, 원본 비교를 수행합니다.

```powershell
python -m aca demo
```

`verified`와 `original_bytes_equal`이 모두 `true`인지 확인하세요.

**빠른 예측 복원을 위해 C 가속 모듈을 권장합니다.** 컴파일러가 있으면 소스 폴더에서 `python -m pip install ./native`를 실행하세요. 일반 Windows x64용 CPython 3.14 또는 3.15의 경우 두 배포 파일을 같은 폴더에 놓고 아래처럼 설치해도 됩니다.

```powershell
python -m pip install ./aca_compression_agent-0.21.0-py3-none-any.whl ./aca_kernels-0.21.0-cp314-abi3-win_amd64.whl
python -m aca demo
```

가속 모듈 없이도 같은 파일을 읽을 수 있습니다. 바이트마다 예측식을 계산하는 데이터는 순수 Python에서 크게 느려집니다. 32MiB를 넘는 개별 파일의 독립 블록은 최대 4개 스레드가 병렬로 복원합니다.

### 0.21.0 최적화 모드

[공개 자료 비교](PUBLIC-0.21.ko.md)에서 0.21 Deep은 처음 본 텍스트 9종을 **2,773,646바이트**로 줄여 TAR + XZ 9e보다 10.94% 작았습니다. 별도로 측정한 기존 자료 5종은 241,998,207바이트로 XZ 9e보다 10.34% 작았습니다. 이 5종의 파일 복원은 Deep 474.67, Fast 801.72, XZ 9e 129.84 MiB/s였습니다. 파일 시험에서 ACA는 그룹 작업자 4개를 썼습니다. 단일 작업자로 [메모리에서 복원](PUBLIC-0.21.html)할 때는 Zstd 22 644.41, Deep 209.03, XZ 9e 144.79 MiB/s였습니다.

**한국어와 다국어 문서**에는 `--optimize`로 자주 나오는 문자를 짧은 코드로 바꾸는 방법을 비교합니다. 압축 시간을 더 써도 된다면 계획 명령에 `--goal smallest --deep`을 붙이세요. 0.21 C 확장이 있으면 앞에서 등장한 바이트열을 다시 가리키는 방법도 시험합니다. 계산한 확률표를 압축 파일 안에 넣으므로 복원할 때 AI나 학습 자료가 필요 없습니다. 사용된 방식은 `solid_methods`에서 `utf8_zstd`, `utf8_ans`, `phrases_ans`로 확인합니다. [선택 기준과 한계](PHRASES.md)

양쪽에서 ACA 0.21 이상을 쓸 때 `--optimize`를 권장합니다. UTF-8 경로가 있거나 구문 압축 경로와 해당 C 인코더가 함께 있으면 AC18을 씁니다. 구버전으로 복원할 파일은 [호환 기능 목록](TABLES.md#try-a-stable-snapshot)을 지정하세요. AC18 경로가 없고 [반복 행 참조와 소수 자릿수 공유](GRIDS.md)를 시도하는 경로가 있으면 AC17을 사용합니다. 그 외에는 [정밀 소수 예측](DECIMALS.md)을 시도하는 경로가 있으면 AC16을 사용합니다. 그 외에는 [JSON 값 사전](VALUES.md)을 시도하는 경로가 있으면 AC15를 사용합니다. 이 경로가 없으면 [SQLite 정수 열](INTEGERS.md)을 시도할 수 있는 경로는 AC14, 정수 열 없이 인덱스를 쓰는 경로는 AC13으로 저장합니다. 그 외에는 표 경로가 있으면 AC12, 나머지는 AC11을 사용합니다. 아래 명령은 변경되지 않는 `copies` 폴더를 대상으로 합니다. 사용 중인 DB는 같은 시점의 일관된 사본을 준비하세요. 계획 파일, 압축 파일, 복원 경로는 입력 폴더 바깥의 새 이름이어야 합니다.

```powershell
python -m aca plan copies --optimize --by-extension --sample-mib 3 --save plan21.json
python -m aca pack project.aca copies --plan plan21.json -j 4 --pack-memory-mib 2048
python -m aca verify project.aca
python -m aca restore project.aca recovered --memory-mib 512 --group-workers 4
```

- 원본 레코드와 SQLite 인덱스에서 같은 값이 나오는 열을 찾습니다. 인덱스와 본문의 열 순서가 달라도 일치하는 바이트만 재사용합니다. 작은 정수 키로 다음 값을 예측하고 여러 묶음의 복원 시간을 함께 비교합니다. [SQLite 압축 원리와 판독기 호환성](INDEXES.md)
- `--structure-feature grids`는 같은 묶음에 있는 파일에서 완전히 같은 행을 찾아 저장합니다. 예를 들어 두 지역에 걸친 경계선을 거꾸로 기록해도 각 좌표를 재사용할 수 있습니다. 숫자 열은 자릿수와 간격을 공유해 압축하며 끝에 붙인 0과 음수 부호까지 복원합니다. `solid_methods`의 `grids_zstd`, `grids_lzma2`를 확인하세요. 0.19 판독기를 쓴다면 [호환 옵션](TABLES.md)에서 0.19 행을 사용하세요.
- 좌표나 측정값이 많다면 `--structure-feature decimals`로 소수 예측을 켤 수 있습니다. 부호, 소수 끝의 0, 따옴표와 지수 표기도 보존합니다. 압축 결과의 `solid_methods`에서 `decimals_zstd` 또는 `decimals_lzma2`를 확인하세요.
- 0.18 호환 파일은 `--optimize`에 `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values`를 붙이세요.
- JSON 값이 반복된다면 `--structure-feature values`로 값 사전과 스키마 최적화를 함께 켤 수 있습니다. 키 순서가 다른 객체의 반복 필드와 짧은 숫자 배열도 검사합니다. 이스케이프, 공백, 숫자 표기를 원본 그대로 복원합니다.
- 0.17 호환 파일은 `--optimize`에 `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers`를 붙이세요.
- 0.16 호환 파일은 `--optimize`에 `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes`를 붙이세요. 0.17에서 SQLite 전용 기능만 사용하려면 `--structure-feature indexes --structure-feature integers`를 지정하세요.
- 0.15 호환 파일을 만들려면 `--optimize` 뒤에 `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables`를 추가하세요. SQLite만 구조 분석 대상으로 삼으려면 `--structure-feature indexes`를 사용하세요.
- 기본 `balanced`는 자료별로 용량과 복원 비용을 함께 봅니다. 복원을 우선하면 계획에 `--goal fast`를 추가하세요. 용량을 우선하면 `--goal smallest --deep`을 추가하세요.
- CSV, TSV, 반복되는 JSON 객체에서 열을 분리하고, 숫자의 공통 배수와 열 사이의 관계를 찾습니다. 장치나 관측소처럼 반복되는 키가 있으면 키별 이전 값도 시험합니다. 소수점, 앞자리 0, 따옴표, 공백과 줄바꿈을 원래 바이트대로 복원합니다.
- 0.14 호환 파일이 필요하면 `--optimize` 뒤에 `--structure-feature records --structure-feature schema --structure-feature predict`를 추가하세요. 표 기능만 시험하려면 `--structure-feature tables`를 사용하세요. [열 압축과 호환성](TABLES.md)에 선택 조건과 제한이 있습니다.
- SQLite의 테이블과 인덱스가 공유하는 필드, 비슷한 JSON 키, 다국어 문자열, 숫자와 들여쓰기, 바이너리 배열의 행 간격을 시험합니다. 다른 파일에서 일부가 삽입되거나 삭제된 경우도 비교합니다.
- `--sample-mib`는 계획의 표본 크기입니다. `pack`은 입력 전체를 읽습니다. 두 메모리 값은 동시 작업량을 조절하는 목표이며 실제 메모리 사용량은 더 클 수 있습니다.
- 복원에는 AI와 외부 사전이 필요 없습니다. 공개 실험과 같은 속도를 내려면 확장 C 모듈이 필요합니다. `aca_status`의 `native_indexes`, `native_tables`, `native_frame_decode`, `native_notation`과 `native_signal`을 확인하세요.

0.15에서는 [공개 표·JSON 4종](PUBLIC-0.15.ko.md) 189.31MB를 기본 균형 모드로 **6.95MB**까지 줄였고 **714.9MiB/s**로 복원했습니다. TAR + XZ 9e는 15.49MB, 171.1MiB/s였습니다. 개발에 쓰지 않은 두 자료에서는 0.14보다 12.5% 더 작았지만 복원은 2.9% 느렸습니다. 자료 4종 전체를 메모리에서 단일 스레드로 풀었을 때는 0.15가 412.2MiB/s, Zstd 6이 564.0MiB/s였습니다. 보고서에는 기존 공개 벤치마크 5종을 다시 측정한 결과와 압축에 걸린 시간도 포함했습니다.

0.14 실험에서는 공개 자료 5종 1,297.26 MB를 균형 모드로 압축해 **257.90 MB**로 줄였고 **493.3 MiB/s**로 복원했습니다. TAR + XZ 9e는 269.91 MB, 88.7 MiB/s였습니다. ACA는 그룹 작업자 4개를 썼고 TAR는 Windows 시스템 복원기를 사용했습니다. 원본의 대부분인 enwik9를 빼면 균형 모드는 257.7 MiB/s로, 0.13의 287.1 MiB/s와 0.14 Fast의 294.8 MiB/s보다 느렸습니다. 비슷한 자료의 표본으로 먼저 비교해 보세요.

[공개 실험과 기본값 비교](PUBLIC-0.14.ko.md) · [선택 기준과 제한](OPTIMIZE.md) · [MCP 옵션](MCP.md#optimized-archives)

### 0.13.0 구조별 압축

사용 중인 데이터베이스는 일관된 사본을 준비하세요. 새 옵션 `--structural`을 사용하면 세 기능을 모두 시험합니다. 새 형식 AC10은 0.13 이상에서 복원합니다. 구버전과 공유하려면 아래의 `--compact`만 사용하세요.

```powershell
python -m aca plan copies --structural --by-extension --sample-mib 3 --save structural.json
python -m aca pack structured.aca copies --plan structural.json
python -m aca verify structured.aca
python -m aca restore structured.aca recovered
```

- `records`는 SQLite 테이블과 인덱스의 리프 페이지에 온전히 들어 있는 레코드를 분해합니다. 원래의 필드와 물리적 위치를 복구하고, 페이지에 다 들어가지 않는 레코드와 빈 공간은 그대로 보존합니다.
- `schema`는 여러 JSON 객체에서 반복되는 키와 공백을 한 벌만 기록하고 값은 열별로 모읍니다. 키 순서, 중복 키, 숫자 표기와 이스케이프도 보존합니다.
- `predict`는 이미 닫힌 묶음에 속한 다른 파일의 블록을 기준으로 차이를 저장합니다. 같은 유형과 길이를 가진 독립 블록만 기준으로 쓸 수 있습니다. 복원에 필요한 기준 데이터는 압축본에 들어 있습니다.

한 기능만 쓰려면 `--structural` 대신 `--structure-feature schema`처럼 지정합니다. 옵션을 여러 번 주면 조합할 수 있습니다. `template_trials`와 `predictions`로 실제 적용 여부를 확인하세요. 레코드가 많은 자료의 빠른 복원에는 C 가속 모듈을 권장합니다. 기존 계획과 아카이브도 계속 읽습니다.

[공개 자료 비교와 기능별 검사](PUBLIC-0.13.ko.md) · [동작 원리와 한계](STRUCTURAL.md)

### 0.12.0에서 한 번에 압축하기

용량 상한이 정해져 있지 않으면 일반 모드부터 사용하세요. 아래 명령은 한 번만 압축합니다. 원본이 고정된 사본을 입력하고 새 출력 경로를 지정하세요.

```powershell
python -m aca plan copies --compact --by-extension --evolve 3 --sample-mib 3 --save compact.json
python -m aca pack chosen.aca copies --plan compact.json
python -m aca verify chosen.aca
python -m aca restore chosen.aca recovered
```

0.12 일반 모드는 파일 유형별로 압축 크기와 복원 비용을 추정하고, 전체 묶음을 압축할 때 유력한 후보의 복원 시간을 다시 잽니다. SQLite는 마지막 작업이 너무 작으면 네 작업에 분량을 고르게 나눕니다. 폴더가 많은 자료는 복원할 폴더를 준비하는 동안 압축도 풉니다. 파일 형식은 ACA9입니다. 새 계획은 0.12에서 만들고 실행하세요.

계획의 `groups`에서 유형별 `route_trial`을 보면 표본의 압축 크기와 시간을 확인할 수 있습니다. `estimated_ns`는 코덱 처리와 소형 파일 열기 비용을 추정한 값입니다. 실제 복원 시간은 저장 장치, 중복 제거와 병렬 실행에 따라 달라집니다. 압축 결과의 `cost_trials`는 전체 묶음에서 시간을 비교한 횟수를, 복원 결과의 `parallel_setup`은 폴더 준비와 디코딩을 동시에 실행하도록 예약했는지를 보여 줍니다.

[0.11과 같은 공개 자료로 비교한 결과](PUBLIC-0.12.ko.md) · [이전 측정](PUBLIC-0.11.ko.md) · [알고리즘과 한계](COMPACT.md)

### 용량 상한이 있을 때 두 가지 압축 결과 조합하기

`--compact`는 구조별 자동 선택을 켜고 반복 단어가 많은 텍스트에 단어 사전을 시험합니다. 사전과 복원 규칙을 파일에 기록하므로 복원할 때 별도 사전이나 AI가 필요 없습니다. ACA9 형식이므로 0.10 이상에서 복원하세요. 0.9 호환 파일이 필요하면 아래의 `--auto` 설정을 사용하세요.

```powershell
python -m aca plan copies --compact --by-extension --evolve 3 --sample-mib 3 --save normal.json
python -m aca pack normal.aca copies --plan normal.json
python -m aca plan copies --compact --by-extension --evolve 3 --sample-mib 3 --deep --goal smallest --save deep.json
python -m aca pack deep.aca copies --plan deep.json
python -m aca fit --pair normal.aca deep.aca selected.aca --max-bytes 300000000 --group-workers 4 --memory-mib 512
python -m aca verify selected.aca
python -m aca restore selected.aca recovered
```

위 예시는 같은 원본을 일반과 Deep으로 한 번씩 압축하고, 합계 300 MB 이내에서 복원 비용이 낮은 조합을 찾습니다. 0.14부터 `fit`에 `--group-workers 4`를 주면 네 작업이 같은 메모리 목표에서 끝나는 시간을 추정해 순차 선택과 비교합니다. 기본값은 1입니다. 실제 파일 쓰기와 CPU 경합은 따로 측정해야 합니다. 용량 상한이 필요 없으면 원하는 모드 하나만 압축하고 그 파일을 검증·복원하세요. `fit`은 묶음 경계와 원본 내용이 같고 공통 사전 레코드가 없는 두 파일을 요구합니다. 결과물은 단독으로 복원됩니다. 두 입력과 결과물을 위한 임시 저장 공간과 추가 탐색 시간이 필요합니다. 조건이 맞지 않거나 상한을 지킬 수 없으면 중단합니다.

대형 압축 파일을 여러 코어에서 빠르게 풀려면 `python -m aca restore selected.aca recovered8 --group-workers 8 --memory-mib 1280`을 사용할 수 있습니다. 복원과 검증은 기본 4개, 최대 8개 묶음을 동시에 처리합니다. 메모리 여유와 독립 묶음 수에 따라 실제 동시 처리 수가 줄어듭니다. 1,280 MiB는 작업 메모리 목표이며 프로세스 전체 사용량은 더 클 수 있습니다.

[공개 벤치마크 결과](PUBLIC-0.10.ko.md) · [복원과 조합 방식](COMPACT.md)

### 0.9.0에서 자료 구조에 맞춰 자동 선택하기

```powershell
python -m aca plan copies --auto --by-extension --evolve 3 --goal balanced --sample-mib 3 --save adaptive09.json
python -m aca pack adaptive09.aca copies --plan adaptive09.json
python -m aca verify adaptive09.aca --decoder auto
python -m aca restore adaptive09.aca recovered09 --decoder auto --memory-mib 512
```

`--auto`는 자료 종류별 표본에서 압축 크기와 실제 복원 시간을 측정합니다. `balanced`는 두 지표를 함께 보고, `fast`는 용량 차이가 작은 후보 중에서 복원 속도에 무게를 둡니다. `smallest`는 LZMA2까지 시험해 최소 크기를 우선합니다. `--group-mib`로 그룹 최대 크기를 직접 정할 수 있습니다. 표본 예측만 필요하면 `plan`에서 멈추세요. `pack`은 입력 전체를 읽습니다.

공개 실험의 Deep 설정을 쓰려면 첫 줄의 `--goal balanced`를 `--deep --goal smallest`로 바꾸세요. 여러 코덱으로 전체 그룹을 압축하기 때문에 압축 시간과 작업 메모리가 늘어날 수 있습니다. 복원에는 같은 명령을 씁니다.

배포용 Windows 가속 모듈에는 Zstd와 LZMA2 프레임을 직접 복원하는 코드가 들어 있습니다. 소스에서 같은 모듈을 빌드하려면 [확장 빌드 방법](AUTO.md)을 따르세요. 일반 `pip install ./native`는 바이트 배열 및 구조 복원만 가속합니다.

복원할 때 `--decoder auto`는 압축 파일에 담긴 형식과 메모리 목표를 보고 방식을 고릅니다. `stream`은 스트리밍 복원을 지정하고, `native`는 압축된 그룹을 확장 C 모듈로 직접 풀 수 없으면 중단합니다. 실제 결과는 계획의 `routes`, 압축 결과의 `chosen_codecs`, 복원 결과의 `decoder_counts`에서 확인할 수 있습니다. ACA8 형식을 유지하므로 0.8에서도 읽을 수 있습니다.

[0.9 공개 벤치마크 결과](PUBLIC-0.9.ko.md)

### 0.8.0에서 규칙을 탐색하고 사전을 공유하기

```powershell
python -m aca plan copies --by-extension --evolve 3 --shared-dict --goal smallest --sample-mib 3 --save adaptive.json
python -m aca pack adaptive.aca copies --plan adaptive.json
python -m aca verify adaptive.aca --memory-mib 512
python -m aca restore adaptive.aca recovered --memory-mib 512
```

표본만 보려면 첫 명령에서 멈추세요. `pack`은 입력 전체를 읽습니다.

- `--evolve 3`은 자료 종류마다 최대 세 번에 걸쳐 한 번에 새 규칙을 여덟 개까지 비교합니다. 탐색과 검증에 서로 다른 데이터를 씁니다. 실제 압축 단계에서도 변환을 생략한 후보와 경쟁합니다. [MCP 피드백](MCP.md#measured-feedback)을 선택하면 클라이언트 모델이 각 회차의 결과를 보고 다음 규칙을 제안할 수 있습니다.
- `--shared-dict`는 여러 파일에서 공통 사전을 만들어 사전 저장 비용까지 회수했을 때만 포함합니다. 이 옵션은 ACA8 형식과 64MiB 묶음을 기본으로 사용합니다. `--group-mib`로 8, 16, 32, 64, 96, 128 중 하나를 정할 수 있습니다. 파일 경계에서 그룹을 닫는 `--file-frames`는 묶음 압축보다 커질 수 있습니다. 이때도 중복 참조는 유지됩니다.
- `--memory-mib`는 동시에 복원하는 그룹들의 예상 작업 메모리를 조절합니다. 기본값은 512MiB이며 0이면 메모리 목표를 해제하고 동시 처리 수만 제한합니다. 한 그룹만으로도 목표를 초과할 수 있고 인덱스 등은 별도 메모리를 사용합니다.

[다섯 가지 공개 자료의 실측 결과](PUBLIC-0.8.ko.md)에서 전체 압축 파일 크기와 파일 복원 속도를 확인할 수 있습니다.

### 0.7.0에서 비슷한 파일을 묶어 압축하기

자료가 여러 폴더에 흩어져 있으면 `--long-range`를 시험하세요. 같은 파일 유형 안에서 반복되는 키와 바이트 패턴을 비교해 비슷한 파일을 가까이 배치하고, 최대 128 MiB 묶음 안에서 공통 구조를 재사용합니다. `--by-extension`은 알려진 확장자별로 파일을 나눕니다. `--infer-structures`는 묶음 안에서 JSON 열 분리, SQLite 페이지 재배열 같은 변환을 추가로 시험합니다. 복원에는 AI나 외부 사전이 필요 없습니다.

`--solid`는 비슷한 파일을 최대 8 MiB씩 묶고, 중복된 바이트 구간은 위치만 저장합니다. 같은 이름의 파일이나 완전히 일치하는 블록이 없어도 사용할 수 있습니다. 각 묶음에서 원래 순서와 구조별 재배열을 비교합니다. 복원할 때는 최대 4개 묶음을 병렬로 풀며 원래 파일의 순서와 경계를 되살립니다.

```powershell
python -m aca plan copies --by-extension --infer-structures --long-range --goal smallest --sample-mib 16 --save grouped.json
python -m aca pack grouped.aca copies --plan grouped.json
python -m aca verify grouped.aca
python -m aca restore grouped.aca recovered
```

표본 분석은 첫 명령에서 끝납니다. `pack`은 지정된 폴더 전체를 읽습니다.

| 설정 | 동작 |
|---|---|
| `--long-range` | ACA7로 저장합니다. 파일 순서를 바꾸고 Zstd 19의 장거리 일치 탐색을 사용합니다. |
| `--long-range --deep` | 최대 64 MiB 사전을 쓰는 LZMA2도 비교합니다. |
| `--solid` | 원문 저장과 Zstd 19를 비교합니다. 구조 규칙을 추가하면 변환한 묶음도 비교합니다. |
| `--solid --deep` | LZMA2까지 시험합니다. 용량을 우선할 때 적합합니다. |
| `--solid --no-cdc` | 크기가 바뀌는 구간의 중복 제거를 끕니다. 전체 블록 중복 제거는 유지합니다. |

`--solid`를 켜면 이전 `--cross-file`의 단일 기준 파일 대신 묶음 방식을 사용합니다. 계획의 규칙명은 구조 변환 후보를 나타냅니다. 실제로 선택한 저장 방식은 압축 결과의 `solid_methods`로 확인할 수 있습니다. `chunk_shared_bytes`는 저장을 생략한 압축 전 바이트 수입니다. 파일 크기의 차이는 실제 아카이브끼리 비교하세요.

0.7.0은 ACA6와 ACA7을 복원할 때 각 묶음을 한 번만 풉니다. 먼저 파일 이름, 크기와 조각 위치를 검사합니다. 검증한 데이터는 임시 폴더의 파일에 기록하고 전체 체크섬을 확인한 후 결과 폴더를 공개합니다. `decoded_groups`와 `solid_groups`가 같은지 확인할 수 있습니다. 선택 복원도 모든 묶음을 검증합니다. 별도로 `verify`를 실행하면 한 번 더 전체 검사를 합니다.

장거리 모드는 코덱과 묶음 버퍼에 수 GiB의 메모리를 쓸 수 있습니다. 파일 및 조각 수에 따라 인덱스도 커집니다. 압축 메모리를 줄이려면 `pack -j 1`을 사용하거나 8 MiB 묶음인 `--solid`를 선택하세요. 복원 경로의 상위 폴더에 검증 중인 파일이 들어갈 공간이 필요합니다.

기존 방식과 함께 비교하려면 패키지 설치 후 `python examples/compare_reuse.py evaluation --design design --solid --deep`을 실행하세요. [비교 도구](../examples/compare_reuse.py)는 평가 폴더 전체를 읽고 TAR를 메모리에 보관하므로 작은 사본만 지정하세요.

### 0.5.0에서 파일 간 중복 줄이기

같은 작업을 여러 번 실행해 비슷한 파일이 쌓였을 때 `--cross-file`을 켭니다. 이 옵션은 이전 파일에서 비슷한 블록을 찾아 공유합니다. 파일 내 위치나 길이가 달라도 후보가 됩니다. 열 순서가 바뀐 JSON이나 SQLite의 속성값 목록도 바이트가 일치하면 한 번만 저장할 수 있습니다.

```powershell
python -m aca plan copies --by-extension --infer-structures --cross-file --goal smallest --sample-mib 16 --save reuse.json
python -m aca pack reuse.aca copies --plan reuse.json
python -m aca verify reuse.aca
python -m aca restore reuse.aca restored
```

표본 분석만 원한다면 첫 명령에서 끝내세요. `pack`은 `copies` 전체를 읽습니다. 시간이 충분하면 계획 단계에 `--deep`을 추가할 수 있습니다. 계획기는 기본 규칙을 고른 뒤 같은 표본으로 파일 간 공유를 추가 시험합니다. 파일 순서와 표본에 따라 실제 결과가 달라집니다.

- `cross_blocks`는 중복 블록 전체를 복사하는 방식 외에 이전 파일을 활용한 블록 수입니다. `cross_structures`는 그중 변환된 구조를 공유한 수입니다.
- `cross_saved_bytes`는 같은 블록을 기존 방식으로 저장할 때보다 줄어든 압축 데이터의 바이트 수입니다. 최종 파일 크기는 두 아카이브를 만들어 비교하세요.
- `exact_shared_bytes`는 기존 방식으로 공유한 동일 블록의 원본 크기이고 `cross_stream_bytes`는 생략한 구조 데이터의 압축 전 크기입니다. 세 수치는 합산하지 않습니다.
- 기준 블록이 다른 기준 블록에 다시 의존하지 않습니다. 복원에는 ACA5 판독기와 해당 아카이브가 필요합니다.

작은 표본 두 폴더를 따로 준비한 경우, 패키지 설치 후 `python examples/compare_reuse.py evaluation --design design --deep`으로 [비교 도구](../examples/compare_reuse.py)를 실행할 수 있습니다. `design`에서 고른 규칙을 고정해 파일 간 공유 전후와 ZIP, TAR Zstd, TAR XZ를 각각 3회 비교하고 복원 경로와 SHA-256을 검사합니다. `evaluation` 폴더 전체를 읽고 TAR를 메모리에 올리므로 작은 사본에만 사용하세요. 두 폴더의 파일 종류가 같아야 합니다.

### 0.4.0에서 구조별 압축하기

`copies`에 사용 중이지 않은 사본을 준비합니다. 표본 분석만 원하면 첫 명령에서 끝내세요. `pack`은 지정된 입력 폴더 전체를 읽습니다.

```powershell
python -m aca plan copies --by-extension --infer-structures --deep --goal smallest --sample-mib 16 --save plan.json
python -m aca pack copies.aca copies --plan plan.json
python -m aca restore copies.aca recovered
```

- `--infer-structures`는 JSON의 반복 속성값, SQLite 페이지, 혼합 바이너리 구간에 맞는 규칙을 제안하고 내장 방식과 비교합니다. `--infer-fields`도 함께 쓸 수 있습니다.
- `--deep`은 일반 Zstd 19를 비교에 추가하고 구조별 자동 후보에 레벨 19를 사용합니다. 기본은 12입니다. 직접 작성한 규칙의 레벨은 유지됩니다.
- JSON은 원래 숫자 표기, 공백 및 중복 키를 보존합니다. SQLite는 페이지와 데이터 영역을 분리하고 필요하면 그 안의 JSON을 다시 분리합니다. 조각에서 추론한 페이지 종류는 틀릴 수 있으므로 구조가 맞는지와 관계없이 원문을 복원하도록 설계했습니다.
- 바이너리는 16~256KiB 구간별로 원문, 재배열, 차분을 비교합니다. 같은 방식이 계속 선택되면 짧은 기존 규칙으로 기록할 수 있습니다. `structure_blocks`와 `program_blocks`로 실제 적용량을 확인하세요.
- [규칙 예제](../examples/structures.json)를 `--rules`로 지정할 경우 실제로 존재하는 확장자만 남겨야 합니다. MCP에서 `native_columns`가 참이면 C 모듈로 JSON 속성을 복원합니다. 복원은 인터넷, AI, MCP, 규칙 JSON 없이 실행됩니다.

### 고정 길이 필드별 압축하기

여러 종류가 섞인 사본을 `samples` 폴더에 놓고 실행합니다. 계획만 필요할 때는 첫 명령에서 멈추세요. `pack`은 지정한 폴더 전체를 읽습니다.

```powershell
python -m aca plan samples --by-extension --infer-fields --sample-mib 16 --goal smallest --save layout.json
python -m aca pack samples.aca samples --plan layout.json
python -m aca restore samples.aca recovered
```

- `--by-extension`은 자료를 `ext.bgra8`, `ext.f64` 등 알려진 확장자별로 분리합니다. 미등록 확장자는 `binary`로 묶습니다.
- `--infer-fields`는 표본에서 1~128바이트 간격의 반복을 찾고, 열마다 다른 변환을 시험합니다. 열은 최대 16개이고 각 열의 폭은 1~8바이트입니다. 긴 반복 간격도 후보에 넣습니다.
- `groups`의 `layout`에 근거와 후보가 나오며, `programs`에는 선택된 규칙이 들어갑니다. 고정 길이 자료에 맞는 기능입니다. 데이터의 실제 의미나 형식을 확정하지 않습니다. 가변 길이 문서와 반복이 약한 자료는 기존 압축이 선택될 수 있습니다.
- 규칙을 따로 작성하려면 `--rules examples/fields.json`을 추가합니다. 이 [예시](../examples/fields.json)는 `.bgra8` 자료의 4개 채널을 다르게 처리합니다. `.bgra8` 파일과 `--by-extension` 옵션이 필요합니다. 자동 규칙과 함께 비교할 수 있습니다.
- 빠른 복원은 0.21.0 가속 모듈을 사용합니다. MCP의 `aca_status`에서 `native_phrase_encoder`는 구문 압축, `native_phrases`와 `native_utf8`은 새 형식의 직접 복원, `native_grids`는 반복 행과 공통 자릿수, `native_decimals`는 소수 예측 복원 지원 여부입니다. `native_frame_decode`가 `true`이면 Zstd와 LZMA2 직접 복원을 사용할 수 있습니다. `native_fields`는 필드 변환 가속을 표시합니다.

## 2. Windows에서 MCP와 스킬 연결하기

아래 예제는 저장소 루트에서 실행합니다. 가상 환경을 활성화하지 않고 그 안의 Python을 직접 호출합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[mcp]"
.\.venv\Scripts\python.exe examples\mcp_roundtrip.py
```

마지막 명령은 실제 MCP 클라이언트로 서버를 시작해 도구·스킬 조회, 계획, 압축, 검증, 선택 복원을 시험합니다. 임시 폴더에서만 동작합니다.

### Codex에서 쓰기

```powershell
New-Item -ItemType Directory -Path input,output
.\.venv\Scripts\aca.exe connect --client codex --input-root input --output-root output
```

1. 위 명령이 출력한 `[mcp_servers.aca]` 설정을 자신의 Codex 설정에 추가하세요. 출력에 개인 경로가 포함되므로 공개 저장소에는 넣지 마세요. 다른 클라이언트에서는 `--client json`을 사용할 수 있습니다.
2. 이 저장소에서 작업할 때는 [`.agents/skills/aca/SKILL.md`](../.agents/skills/aca/SKILL.md)가 포함돼 있습니다. 다른 프로젝트에는 `aca skill 경로/.agents/skills/aca`로 새 폴더에 내보낼 수 있습니다. 스킬 파일만 복사해도 MCP가 자동 등록되지는 않습니다.
3. 연결 설정을 다시 불러온 뒤 도구 목록에서 `aca_status`가 보이는지 확인하세요. `input` 아래에 시험용 사본만 두고 먼저 읽기 전용으로 시작하세요.

> $aca로 v1과 v2에서 합쳐 4MiB까지 확장자별 필드 구조를 추론해. 열마다 예측 방식과 참조할 행을 정하고 규칙을 작성해. 추가 12MiB까지 자동 후보 및 내장 방식과 비교해 줘. 크기와 복원 속도를 같이 보고 계획까지만 보여 줘.

이 예시의 MCP 입력은 `["v1", "v2"]`입니다. 쓰기가 필요하면 `connect`에 `--allow-write`를 추가해 **새로 출력한 설정으로 교체**하세요. 아카이브와 복원 폴더는 output 바로 아래에만 만들 수 있습니다. 복원 한도는 기본 8GiB이며 `--max-restore-mib`로 지정합니다. 클라이언트 설정은 ACA가 직접 수정하지 않습니다.

## 3. AI 없이 실행하기

규칙을 새로 작성하는 역할은 MCP 클라이언트의 AI가 맡습니다. CLI에서는 저장된 규칙을 그대로 재사용할 수 있습니다. [예시](../examples/predictor.json)는 12바이트 간격의 이전 값 두 개로 현재 바이트를 예측하고 오차만 저장합니다. 아래 명령은 각각 합성 시계열 실험과 `.bin` 파일이 들어 있는 사본의 계획을 실행합니다.

```powershell
python -m examples.rulebench --cases motion --repeats 1
python -m aca plan input/v1 --rules examples/predictor.json --goal smallest --save custom.json
```

위 실험은 저장소 루트에서 실행합니다. `--rules`를 빼면 내장 방식만 비교합니다. 선택된 규칙의 역변환 정보가 아카이브에 들어가므로 복원할 때 JSON이나 원래의 압축 계획이 필요 없습니다.

아래 경로는 예시입니다. 입력 폴더는 서로 겹치지 않고 이름이 달라야 합니다. 출력 파일은 입력 폴더 밖에 두세요.

```powershell
python -m aca plan input/v1 input/v2 --sample-mib 16 --goal smallest --save plan.json
python -m aca pack output/history.aca input/v1 input/v2 --plan plan.json -j 4
python -m aca verify output/history.aca
python -m aca list output/history.aca
python -m aca restore output/history.aca output/recovered
```

`restore`에 `--member v2/data.bin`을 붙이면 해당 파일 또는 폴더만 원래 상대 경로로 꺼냅니다. 검증 단계에서는 전체 아카이브를 읽습니다. 기존 파일이나 복원 폴더를 덮어쓰지 않습니다.

## 4. 결과 해석하기

[0.20 압축기를 고정한 뒤 받은 공개 JSON 7종](PUBLIC-0.20.ko.md)에서 기본 설정의 합계는 **873,257바이트, 파일 복원 217.82 MiB/s**였습니다. 크기는 0.19 기본(220.28 MiB/s)보다 20.95%, TAR + XZ 9e(81.47 MiB/s)보다 29.71% 줄었습니다. 6종이 줄고 예산 자료는 같았습니다. 절감량의 76.1%는 미국 카운티 경계에서 나왔고, 이 자료를 빼도 9.82% 줄었습니다. [비교 화면](PUBLIC-0.20.html)에서 같은 압축본을 두 복원기로 푼 결과와 자료별 행 참조·숫자 열 사용량을 확인할 수 있습니다.

[0.19 압축기를 고정한 뒤 받은 공개 자료 5종](PUBLIC-0.19.ko.md)에서 기본 설정은 **792,573바이트, 파일 복원 190.68 MiB/s**였습니다. 0.18은 913,019바이트와 202.10 MiB/s, TAR + XZ 9e는 984,564바이트와 77.07 MiB/s였습니다. 줄어든 120,446바이트 중 82.7%가 국경 좌표에서 나왔습니다. 주가와 바람 자료도 줄었고 지진과 축구는 용량이 같았습니다. 개발 자료를 더한 9종의 합은 2,206,406바이트와 361.17 MiB/s였습니다. [비교 화면](PUBLIC-0.19.html)에서 원하는 복원 속도를 충족하는 압축 방식을 찾을 수 있습니다.

[0.18 구현을 고정한 뒤 받은 JSON 4종](PUBLIC-0.18.ko.md)에서 기본 설정은 **1,172,429바이트, 파일 복원 232.09 MiB/s**였습니다. 0.17은 1,187,655바이트와 239.97 MiB/s, TAR + XZ 9e는 1,358,764바이트와 155.00 MiB/s였습니다. 버전 간 절감량 15,226바이트는 전부 영화 데이터에서 나왔습니다. 같은 0.18에서 값 사전만 끄면 7,134바이트가 늘었습니다. 개발 자료 2종을 포함한 6종 합계는 1,978,271바이트와 146.23 MiB/s였습니다. [비교 화면](PUBLIC-0.18.html)에서 개별 자료와 메모리 복원 속도를 확인할 수 있습니다.

[공개 SQLite 파일 7개](PUBLIC-0.17.ko.md)의 원본 합계는 181,481,472바이트입니다. ACA 0.17 기본 모드는 **17,078,075바이트, 파일 복원 702.48 MiB/s**를 기록했습니다. 같은 실험의 0.16 기본 모드보다 11.04% 작고 11.94% 빨랐습니다. Fast는 18,314,397바이트와 1,093.92 MiB/s, TAR + XZ 9e는 28,275,880바이트와 139.60 MiB/s였습니다. 새 파일 3개에서 줄어든 용량의 99% 이상이 F1DB에서 나왔고 나머지 두 파일에서는 XZ 9e가 기본 모드보다 작았습니다. 파일 복원은 쓰기를 포함하고 ACA 작업자를 최대 4개 사용했습니다. [비교 화면](PUBLIC-0.17.html)에서 파일별 수치와 단일 스레드 메모리 복원을 확인할 수 있습니다.

0.16에서는 [공개 SQLite 파일 네 개](PUBLIC-0.16.ko.md)의 원본 100,802,560바이트를 기본 설정으로 11,162,170바이트까지 줄였고 파일 복원 속도는 547.17 MiB/s였습니다. Fast는 12,422,916바이트와 841.49 MiB/s, TAR + XZ 9e는 19,556,424바이트와 115.31 MiB/s였습니다. 0.15 대비 개선은 대부분 개발에 쓴 두 파일에서 나왔습니다. 새 두 입력에서는 기본 설정이 0.05% 작고 파일 복원은 2.71% 느렸습니다. 단일 스레드 메모리 복원에서는 Zstd 6이 가장 빨랐습니다. [비교 화면](PUBLIC-0.16.html)을 내려받아 용량 한도를 조정할 수 있습니다.

| 필드 | 의미 |
|---|---|
| `sample_bytes` | 실제로 읽은 표본 바이트 수입니다. 파일 목록과 메타데이터는 선택한 범위 전체를 순회합니다. |
| `ratio` | 원본 중 압축 후 남은 비율입니다. 0.2라면 80% 감소입니다. |
| `recipes` | 파일 유형별로 선택한 변환과 압축 방식입니다. |
| `payload_bytes_before_exact_dedup` | 완전 일치 블록의 공유 효과와 경로·헤더 비용을 제외한 추정치입니다. |
| `serial_codec_seconds` | 표본을 기반으로 추정한 직렬 압축 연산 시간입니다. 디스크 입출력 등은 빠져 있습니다. |
| `targets_met` | 표본 속도 조건을 충족했는지를 표시합니다. 실패한 계획은 압축에 사용할 수 없습니다. |
| `exact_shared_bytes` | 앞선 블록을 재사용한 원본 바이트 합계입니다. 실제 디스크 절약량과 다를 수 있습니다. |

6MiB 합성 시계열은 내장 방식으로 3.682MiB, 예측 규칙을 적용하면 1.169MiB였습니다. 독립 난수에서는 아카이브가 원본보다 조금 커졌습니다. [실측 표](RESULTS.ko.md)에는 압축과 복원에 걸린 시간도 있습니다.

## 사용 범위

0.21.0은 ACA1부터 ACA9, AC10부터 AC18까지 읽습니다. ACA9 파일은 0.10.0 이상의 호환 판독기가 필요합니다. ACA8 파일은 0.8.0 이상의 호환 판독기가 필요합니다. ACA7 파일은 0.7.0 이상의 호환 판독기가 필요합니다. 실험판이므로 원본을 별도로 보관하세요. 파일 바이트, 상대 경로와 빈 폴더를 보존합니다. 정션·심볼릭 링크를 만나면 기본적으로 중단합니다. `--skip-links`로 제외한 링크와 대상 관계는 재생성되지 않습니다. 권한, 시간, 하드 링크 관계, 대체 데이터 스트림은 보존하지 않습니다. 사용 중인 DB를 한 시점으로 고정하는 기능도 없습니다.

아카이브는 암호화되지 않습니다. 검증은 손상 여부를 검사합니다. 신뢰하는 로컬 사본에서만 사용하고 원본 삭제 전에 반드시 별도 복원 및 파일 대조를 수행하세요. 자세한 범위는 [SECURITY.md](../SECURITY.md)를 확인하세요.
