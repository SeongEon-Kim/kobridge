# KoBridge — 한국어를 영어 명세로 바꾸면 Claude가 더 잘 작동할까?

가설: 한국어는 영어 중심 토크나이저에서 2~5배 비싸고, 자연어 한국어 요청은 agent가
실행하기에 명세가 부족하다. 그렇다면 한국어 → Agent-ready 영어 명세로 변환하면
토큰은 줄고 출력 품질은 올라가지 않을까.

결론: 안 됐다. 처음 직관은 "같은 작업이라도 한국어보다 영어로 시키면 Claude가
토큰을 덜 쓸 것" 이었지만, 실제로는 영어 입력에 Claude가 더 길고 자세히 답해
토큰을 오히려 더 쓰는 경우와 덜 쓰는 경우가 task마다 갈렸다. 단순 토큰량으로는
우열을 가릴 수 없고, 성능 비교는 어려웠다.

이 repo는 가설에서 나온 실패 원인 분석과 초기 아이디어를 구현한 양방향 번역 wrapper다.

## 1. 실험 설계

같은 한국어 입력을 두 가지로 보낸다.

A안 — baseline:

```
KO 입력 → Claude (Sonnet 4.6) → KO 응답
```

B안 — KoBridge 풀 파이프라인:

```
KO 입력
  → Solar Pro2 (KO → EN, 7섹션 markdown 명세)
  → Claude (Sonnet 4.6)
  → Solar Pro2 (EN → KO, 5필드 요약)
KO 응답
```

- B의 7섹션: Task Goal / Requirements / Constraints / Implementation Steps /
  Acceptance Criteria / Output Format / Retry-Failure Handling
- B의 5필드 요약: 수행 요약 / 변경 / 남은 이슈 / 사용자 확인 / 다음 액션

벤치마크 task 3개 (`idea.md` 4.7~4.10):

| ID                       | 성격            | 입력 (요약)                                            |
| ------------------------ | --------------- | ------------------------------------------------------ |
| `pdf_analysis_mvp`       | 개발 (복합)     | PDF 업로드 → 요약 / 일정·제출물 추출 / Q&A             |
| `login_feature`          | 개발 (단순)     | 로그인 + 회원가입 + 에러 메시지                        |
| `kobridge_self_describe` | 설명·메타       | KoBridge 동작 자체를 설명                              |

각 task를 A·B 양쪽으로 돌리고 토큰·비용·시간·길이를 비교.

## 2. 결과

Anthropic API 모드 (`max_tokens=16384`):

| Task        | A 토큰 | B 토큰 | B / A |
| ----------- | -----: | -----: | ----: |
| PDF 분석    |  4,725 | 33,255 |  7.0x |
| 로그인      | 14,678 | 21,537 |  1.5x |
| 자기설명    |  6,541 | 25,735 |  4.0x |

Claude Code 모드 (구독):

| Task        | A 비용 | B 비용 |  B / A |
| ----------- | -----: | -----: | -----: |
| PDF 분석    |  $0.08 |  $1.12 |    14x |
| 로그인      |  $0.55 |  $0.45 |  0.82x |
| 자기설명    |  $0.04 |  $0.03 |   0.7x |

방향이 일관되지 않다 — API 모드에서는 모든 task에서 B가 비쌌지만, Claude Code
모드에서는 PDF task만 14배 비싸고 로그인·자기설명에서는 거꾸로 B가 더 쌌다.
같은 영어 입력에 Claude가 어떤 task에선 더 길게, 어떤 task에선 더 짧게 답하는
탓 — 토큰 길이로는 우열을 가릴 수 없다.

## 3. 왜 안 됐는가

### 3.1 영어가 토큰화 효율은 좋지만, 응답 길이가 일관되지 않다

같은 요청에 대해 한국어보다 영어가 토큰화 효율이 좋은 건 사실이다. 그러나
같은 작업이라도 영어 입력에 Claude가 더 많은 토큰을 뱉는 경우가 있어, 입력
토큰만 줄여도 전체 토큰량 비교는 어렵다.

### 3.2 Claude Code는 토큰을 깨끗하게 수집하기 어렵다

Claude Code는 병렬 실행, 사용자가 중간에 답변하는 multi-turn, 백그라운드 세션
등 다양한 흐름이 섞여 있다. "이 요청에 토큰이 얼마나 들었나"를 단발 API
호출처럼 분리해서 측정하기 어렵다.

### 3.3 토큰량만으로는 agent 성능을 비교할 수 없다

토큰을 적게 쓰는 게 곧 더 좋은 답을 한다는 뜻은 아니다. 짧아서 적을 수도,
부실해서 적을 수도 있다. agent의 우열은 토큰 외의 품질 지표로 따져야 한다.

## 4. Residual MVP — literal 번역 wrapper

위 분석 끝에 B에서 명세 생성과 5필드 요약을 다 빼고 양방향 literal 번역만 남김:

```
KO 입력
  → Solar (KO → EN, 구조 변형 없음)
  → Claude Code
  → Solar (EN → KO, 마크다운·코드 보존)
KO 출력
```

- Solar 비용 ~$0.001 / 호출 (무시 가능)
- 코드 블록·식별자·HTTP 에러 문자열을 그대로 옮김
- 5필드 강제 재구성 없이 Claude 응답 구조 보존
- 산출물 예시: [`results/demo_login_ko.md`](results/demo_login_ko.md)

## 5. Quickstart

```bash
pip install -e .
echo "UPSTAGE_API_KEY=up_..." > .env   # console.upstage.ai에서 발급
```

`ANTHROPIC_API_KEY`는 필요 없음 — Claude Code는 사용자의 claude.ai 구독으로 동작.

```bash
kobridge pipeline "PDF 업로드해서 요약하는 기능 만들어줘"   # section 4 풀 사이클
kobridge compile  "로그인 기능 만들어줘"                    # KO → EN literal
kobridge summarize --file claude_output.txt                 # EN → KO literal
kobridge bench --viz                                        # A/B 벤치마크 + 차트
```

```python
from kobridge import run_kobridge_b
r = run_kobridge_b("PDF 업로드해서 요약하는 기능 만들어줘")
print(r.final_output)
```

## 6. 디렉토리

```
kobridge/
├── solar_client.py
├── claude_code_client.py
├── prompts.py
├── compiler.py        KO → EN
├── summarizer.py      EN → KO
├── pipeline.py        run_baseline_a / run_kobridge_b
├── benchmark.py       A/B 러너
├── viz.py
└── cli.py

results/demo_login_ko.md   section 4 풀 사이클 산출물
idea.md                    원래 비전 (실험 출발점)
PROCESS.md                 시행착오 일지 (raw numbers)
```
