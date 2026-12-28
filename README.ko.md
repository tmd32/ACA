# ACA · AI Compression Agent

**에이전트가 표본에서 무손실 압축 규칙을 찾고, 복원은 아카이브만으로 오프라인에서 실행합니다.**

[English](README.md) · [공개 비교](docs/PUBLIC-0.33.ko.md) · [대화형 결과표](docs/PUBLIC-0.33.html) · [MCP와 스킬](docs/MCP.md) · [형식](docs/FORMAT.md) · [MIT](LICENSE)

ACA는 비슷한 프로젝트 사본, 버전별 분석 자료, 데이터베이스, 텍스트와 숫자 배열을 함께 보관하는 실험용 로컬 압축기입니다. 명령줄에서 자동 선택을 실행할 수 있고, MCP 클라이언트의 에이전트가 표본 통계를 읽고 새 예측 규칙을 제안할 수도 있습니다. 두 경우 모두 복원할 때는 호환되는 ACA 판독기만 있으면 됩니다.

## 1. 합성 자료로 먼저 실행하기

`compression.zstd`가 있는 Python 3.14 이상에서 저장소 최상위 폴더를 엽니다.

```powershell
python -m aca demo
```

데모는 임시 폴더에서 압축, 검증, 복원, 원본 대조를 실행합니다. `verified`와 `original_bytes_equal`이 모두 `true`인지 확인하세요.

로컬 설치는 `python -m pip install .`로 합니다. C 컴파일러가 있으면 `python -m pip install ./native`로 기본 가속 모듈을 더할 수 있습니다. 벤치마크의 전체 프레임 가속은 [확장 빌드](CONTRIBUTING.md#extended-decoder-build)에서 지원합니다. 일반 Windows x64용 CPython 3.14 또는 3.15에서는 아래 두 파일을 받은 폴더에서 함께 설치할 수 있습니다.

```powershell
python -m pip install ./aca_compression_agent-0.33.0-py3-none-any.whl ./aca_kernels-0.33.0-cp314-abi3-win_amd64.whl
```

기본 Python 판독기도 같은 형식을 읽습니다. C 모듈이 없으면 문자, 숫자, 예측 규칙을 해석하는 데 시간이 더 걸릴 수 있습니다.

## 2. 변경되지 않는 사본으로 비교하기

작게 복사한 입력을 `copies`에 두고 계획 파일, 아카이브, 복원 폴더에는 입력 바깥의 새 이름을 쓰세요. 사용 중인 SQLite 데이터베이스는 일관된 시점의 사본을 준비하세요. 계획 이후 원본이 변경되면 새로 계획합니다.

```powershell
python -m aca plan copies --optimize --by-extension --sample-mib 3 --save plan33.json
python -m aca pack project.aca copies --plan plan33.json -j 4 --pack-memory-mib 2048
python -m aca verify project.aca
python -m aca restore project.aca recovered --memory-mib 512 --group-workers 4
```

`--sample-mib`는 계획에서 읽을 파일 내용의 예산입니다. 메타데이터는 대상 전체를 순회하고 `pack`은 입력 전체를 읽습니다. 메모리 옵션은 동시에 처리할 그룹을 정할 때 쓰는 추정치입니다. 원본을 별도로 유지하고 복원된 파일도 대조하세요.

| 원하는 결과 | 계획 명령에 더할 옵션 |
| --- | --- |
| 크기와 복원 속도를 함께 고려 | 위 명령 그대로 |
| 복원 속도 우선 | `--goal fast` |
| 압축 시간을 더 들여 크기 우선 | `--goal smallest --deep` |

0.33은 같은 아카이브에서 일부 파일을 반복해서 꺼낼 때 [검증값을 재사용](docs/RECEIPTS.md)할 수 있습니다. 첫 `verify`가 돌려준 `member_receipt`를 따로 보관하고 `restore --member`에 `--receipt`로 전달하세요. 이때는 선택한 데이터만 검증합니다. 전체 손상 여부는 `verify`로 확인하세요. 기본 복원은 계속 전체를 검사합니다. [텍스트 병렬 복원](docs/PIPELINES.md)과 [구조별 최적화](docs/OPTIMIZE.md)도 지원합니다.

## 3. 공개 자료에서의 성능

공개 자료 8종에서 파일과 폴더 39개를 골라 0.31 Fast 및 Deep 아카이브로 1,862회 측정했습니다. 78개 조합 중 그룹을 건너뛴 46개의 기본 복원 시간 ÷ 부분 복원 시간은 중앙값 **1.97×**였고, 모든 그룹이 필요한 32개는 **0.99×**였습니다. 첫 전체 검증 비용을 더해 같은 대상을 5회 복원한다고 계산하면 78개 중 37개에서 이득입니다. 아카이브 크기와 전체 복원 속도는 [동일 파일 비교](docs/PUBLIC-0.32.ko.md)에서 확인할 수 있습니다.

[한국어 보고서](docs/PUBLIC-0.33.ko.md) · [오프라인 결과표](docs/PUBLIC-0.33.html) · [CSV](docs/results/public-0.33.csv) · [회차별 JSON](docs/results/public-0.33.json) · [이전 공개 시험](docs/BENCHMARKS.md)

## 4. 에이전트와 함께 쓰기

```powershell
python -m pip install ".[mcp]"
python examples/mcp_roundtrip.py
mkdir input
mkdir output
python -m aca connect --input-root input --output-root output --client codex
```

예제는 임시 파일로 실제 stdio MCP 연결을 확인합니다. 마지막 명령은 지정한 두 경로를 쓰는 읽기 전용 서버 설정을 출력합니다. 입력과 출력 경로는 겹치지 않게 지정하세요. 클라이언트에 서버를 등록하고 [SKILL.md](.agents/skills/aca/SKILL.md)를 연결합니다. 다른 프로젝트에서는 그 프로젝트의 최상위 폴더에서 `aca skill .agents/skills/aca`를 실행해 새 경로에 복사할 수 있습니다.

> $aca로 두 버전의 사본에서 최대 4 MiB를 분석해 레코드 폭과 반복 필드를 찾아 줘. 제안한 규칙은 추가 표본 12 MiB 이내에서 기본 방식과 비교하고 압축 크기와 복원 속도를 보여 줘. 계획까지만 진행해 줘.

서버에서 압축과 복원까지 실행하려면 등록 명령에 `--allow-write`를 추가합니다. [MCP 도구와 권한](docs/MCP.md), [규칙 작성법](.agents/skills/aca/references/rules.md), [예제 프로그램](examples/fields.json)을 참고하세요.

## 구현과 한계

- [SQLite 레코드와 인덱스](docs/INDEXES.md), [정수 열](docs/INTEGERS.md), [JSON 스키마와 값](docs/VALUES.md), [표와 숫자](docs/TABLES.md), [반복 행](docs/GRIDS.md), [다국어 텍스트](docs/PHRASES.md), [파일 간 예측](docs/STRUCTURAL.md)을 지원합니다.
- 0.33.0은 ACA1부터 ACA9, AC10부터 AC26까지 읽습니다. 파일 바이트, 상대 경로와 빈 폴더를 보존합니다. ACL, 타임스탬프, 대체 스트림, 희소 파일 배치, 링크 관계는 보존 대상에서 제외됩니다.
- 아카이브는 암호화되지 않습니다. 신뢰할 수 있는 로컬 입력과 별도 백업을 사용하세요. 개인 자료, 계획 파일과 생성한 클라이언트 설정은 공개하지 마세요.

[이전 버전의 상세 명령](docs/WORKFLOWS-0.21.ko.md) · [보안과 한계](SECURITY.md) · [기여와 테스트](CONTRIBUTING.md)
