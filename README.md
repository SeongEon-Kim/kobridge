# KoBridge — "한국어를 영어 명세로 바꾸면 Claude가 더 잘 작동할까?" 실험 후기

> 처음엔 한국어 입력을 **구조화된 영어 Agent 명세**로 변환해서 Claude에 던지면 토큰도 줄고 출력 품질도 좋아질 거라 가정했다.
> 결론: **잘 안 됐다.** 가설은 거의 모든 차원에서 깨졌고, 측정 방법론도 세 번 정정해야 했다.
>
> 이 repo의 가장 큰 산출물은 **"왜 안 됐는가"에 대한 정리**다. 마지막에 남은 단순한 양방향 번역 wrapper는 그 분석의 부산물.

---

## 0. 연구 질문

`idea.md` 출발점:

> 한국어는 영어 중심 토크나이저에서 토큰 비용이 2~5배 비싸고 (Tokenization Disparities, 2025), 한국어 자연어 요청은 agent가 실행하기에 명세가 부족하다.
>
> **그렇다면 한국어 → Agent-ready 영어 명세로 변환하면 토큰을 줄이고 출력 품질을 높일 수 있지 않을까?**

본 프로젝트는 이 가설을 실험적으로 검증하려는 시도였다.

## 1. 실험 설계 — A안 vs B안

같은 한국어 입력을 두 가지 방식으로 Claude에 보내고 결과를 비교한다.

### A안 — baseline (한국어를 Claude에 그대로)

```text
사용자 한국어 입력
        ↓
Claude  (Sonnet 4.6, Anthropic API 또는 Claude Code 구독)
        ↓
한국어 응답
```

지금 한국어 사용자가 평범하게 Claude를 쓰는 방식. **별다른 가공 없이 한국어 그대로 던진다.**

### B안 — KoBridge 풀 파이프라인 (처음 설계한 구조)

```text
사용자 한국어 입력
        ↓  Solar Pro2 — Agent 모드 (7섹션 markdown 명세 생성)
영어 Agent-ready Prompt
  ## Task Goal / ## Requirements / ## Constraints /
  ## Implementation Steps / ## Acceptance Criteria /
  ## Output Format / ## Retry-Failure Handling
        ↓  Claude (Sonnet 4.6)
영어 응답
        ↓  Solar Pro2 — 한국어 요약 (5필드 구조화)
한국어 응답
  ## 수행한 작업 요약 / ## 변경된 내용 / ## 남은 이슈 /
  ## 사용자가 확인해야 할 부분 / ## 다음 액션
```

Solar Pro2가 양 끝에서 한국어 ↔ 영어를 변환하고, **가운데에서 Claude가 영어 명세를 받아 작업**한다.

### 검증할 가설 셋

B안이 A안보다 다음 세 가지에서 더 좋을 거라 기대했다:

1. **토큰 절감** — 한국어가 토큰 비효율이니 영어로 바꾸면 줄어들 것
2. **출력 품질 ↑** — 명확한 명세를 받으면 Claude가 더 정확히 작업할 것
3. **사용자 인지 부담 ↓** — 5필드 한국어 요약은 wall-of-text보다 스캔하기 쉬울 것

### 벤치마크 task 3개

`idea.md` 4.7~4.10의 예시를 그대로 활용:

| ID | task 성격 | 원본 한국어 입력 (요약) |
| --- | --- | --- |
| `pdf_analysis_mvp` | 개발 요청 (복합) | "사용자가 PDF를 올리면 내용을 읽고 요약, 일정·제출물 추출, 나중에 Q&A까지..." |
| `login_feature` | 개발 요청 (단순) | "로그인 기능 만들어줘. 회원가입도 되고 에러 메시지도 잘 나오게 해줘." |
| `kobridge_self_describe` | 설명·메타 | "한국어로 개발 요청을 하면 영어로 바꿔서 OpenCode에 넣고, 결과를 다시 한국어로..." |

각 task를 A안·B안 양쪽으로 실행하고 토큰·비용·시간·출력 길이를 비교했다.

## 2. 결과 — 가설이 깨진 양상

### 2.1 토큰 절감 가설은 거의 모든 셋업에서 기각 — 그러나 거의 tautology

먼저 raw 데이터를 보자. 단, **B안 Agent 모드는 한국어 한 줄을 7섹션 markdown spec으로 부풀리도록 *설계되어 있다*.** 즉 토큰이 늘어나게 만들어둔 시스템에서 토큰이 늘어난 것은 가설의 반증이 아니라 시스템의 자기-확인. 자세한 비판은 [section 3.1](#31-가설은-사실상-시험되지-않았다-tautology) 참고.

#### Anthropic API 모드 (max_tokens=16384)

| Task | A 총 토큰 | B 총 토큰 | B / A |
| --- | ---: | ---: | ---: |
| PDF 분석 | 4,725 | 33,255 | **7.0x** |
| 로그인 | 14,678 | 21,537 | 1.5x |
| KoBridge 자기설명 | 6,541 | 25,735 | 4.0x |

#### Claude Code 모드 (구독 사용)

| Task | A 비용 | B 비용 | B / A |
| --- | ---: | ---: | ---: |
| PDF 분석 | $0.08 | **$1.12** | **14x** |
| 로그인 | $0.55 | $0.45 | 0.82x |
| KoBridge 자기설명 | $0.04 | $0.03 | 0.7x |

task에 따라 1.5배~14배 더 비싸짐. 절감은 짧고 단순한 task에서만 부분적으로 나타남.

### 2.2 Agent 모드는 Claude의 emergent 행동을 유발

PDF 태스크 B 파이프라인에서:

- Claude의 영어 입력: 7섹션 markdown spec (`## Acceptance Criteria`, `## Implementation Steps` 등)
- Claude의 응답: **도구 사용이 막혀있는데도** "전체 백엔드 + 프론트엔드 구현"을 30,198자 텍스트로 토해냄
- 내부 multi-turn iteration 발생 → 1,143,993 토큰 / 11분 / $1.12

같은 한국어 입력이 A 파이프라인에선 55,166 토큰 / 45초 / $0.08로 끝났다.

**명세가 너무 구체적이면 Claude가 "이걸 다 해야 한다"고 해석함.** 토큰 비용 차원의 손실이지만, 출력의 실용성 측면에선 흥미로운 부작용이기도 함.

### 2.3 측정 방법론을 세 번 정정해야 했음

| 정정 시점 | 무엇을 정정했나 | 결론에 미친 영향 |
| --- | --- | --- |
| ① | `max_tokens=4096`으로 두면 A가 매번 cap에 박혀 비교 불공정. 16384로 풀어서 재실행 | A 토큰이 늘어나서 B/A 비율 완화 |
| ② | "Solar(Upstage)는 별도 API니까 분리해서 봐야 함." Solar 가격도 $4/$16에서 $0.30/$1.50로 보정 | Solar 비용은 전체의 1~3% 수준 (~$0.005). 비용 주범은 항상 Claude |
| ③ | "Anthropic API가 아니라 Claude Code를 써야 실제 사용자 경험" | Claude Code의 harness system prompt(7~12k 토큰)이 호출마다 부착. `--tools ""`로도 multi-turn 막지 못함 |

어느 방법론으로 보느냐에 따라 **결론이 정반대로 갈 수 있음**을 학습.

## 3. 왜 안 됐는가 — 4가지 근본 이유

### 3.1 가설은 사실상 시험되지 않았다 (tautology)

원래 가설은 단순했다:

> 한국어 raw 텍스트가 영어 raw 텍스트보다 토큰이 비싸므로, 번역하면 줄어들 것.

이를 공정하게 시험하려면 이런 비교가 필요했다:

- **A**  : 한국어 한 줄 → Claude
- **A'** : 같은 의미의 *literal 영어 한 줄* → Claude (이 비교군이 진짜 비교군)

그러나 우리가 만든 B안은 한국어 한 줄을 **7섹션 markdown spec으로 부풀리는** 시스템이었다. 즉:

```text
B안 =  literal 번역  +  Agent 구조화  +  한국어 요약
```

B안의 토큰이 늘었다고 해서 "한국어 → 영어 변환이 토큰을 줄이지 못한다"는 결론을 내릴 수 없다. **늘어난 원인은 구조화 단계이지 번역 단계가 아니기 때문.**

같은 한국어 입력 한 줄을 처리할 때 단계별 토큰 추이 (개략):

| 단계 | 출력 예시 | 토큰 |
| --- | --- | ---: |
| 한국어 원본 | "로그인 기능 만들어줘..." | ~50 |
| Solar literal 번역 | "Please build a login feature..." | ~20 |
| Solar Agent 명세 (B안 실제 출력) | "## Task Goal / ## Requirements / ..." | ~700 |

literal 번역만 보면 **오히려 절반 이하로 줄었다.** 가설은 부분적으로 맞을 가능성이 있었던 셈. 다만 B안은 그 위에 +700 토큰의 구조화를 얹어버렸고, 실제로 측정된 것은 "번역 + 구조화" 묶음의 효율이지 "번역만"의 효율이 아니다.

이 깨달음이 [section 4](#4-마지막에-남은-것--residual-mvp)의 residual MVP로 이어진다 — 구조화 단계를 떼어내고 literal 번역만 남기면 가설을 다시 시험할 수 있다. (본 프로젝트에선 시간 부족으로 그 재측정까진 못 했음.)

### 3.2 "Agent-ready 명세"는 Claude의 응답 분량을 늘리는 방향으로 작용

명세가 자세할수록 Claude가 "이걸 다 해야 한다"고 해석함. 특히:

- `## Implementation Steps` → 코드를 다 적기 시작
- `## Acceptance Criteria` → 각 조건을 명시적으로 검증하는 텍스트 추가
- `## Output Format` → JSON 스키마까지 채워서 응답

원래 한국어 한 줄 ("로그인 기능 만들어줘")에 비해 자명하게 더 많은 출력을 만들어냄. **"명세화는 품질을 높인다"는 직관이 "비용 효율"과 충돌**.

### 3.3 우리가 측정한 "비용"의 정의가 흔들리고 있었음

같은 데이터로 다음과 같이 view를 바꿀 수 있었다:

- 시스템 전체 토큰 합산 → B가 압도적으로 비쌈
- Claude(Anthropic)만 비용 분리 → task에 따라 갈림
- 사용자가 실제 결제할 액수 → Claude Code 구독 vs API 또 다름

"한국어 처리 비용을 줄인다"는 모호한 목표였고, 어떤 비용을 줄이는지 구체화되지 않은 상태로 측정을 시작했다.

### 3.4 사용자의 실제 use case와 만들고 있던 시스템이 어긋났음

작업 중반에 사용자가 짚어준 정정:

> "내가 원한 건 단순히 KO 입력 → 영어 번역해서 Claude Code에 그대로 넣음 → 영어 응답을 한국어로 번역해서 보여줌 이 로직인데 뭘 이것저것 많이 구현한 거야?"

`idea.md`에 5개 모드와 5필드 구조화 요약이 정의되어 있다고 해서, 그게 모두 한 product에 들어가야 하는 건 아니었다. **"한국어 사용자가 Claude를 자연스럽게 한국어로 쓰고 싶다"** 와 **"Agent 워크플로우용 명세 compiler"** 는 다른 제품인데, idea.md를 곧이곧대로 읽으면서 두 개를 섞어버림.

## 4. 마지막에 남은 것 — residual MVP

위 4가지 분석 끝에 B안에서 모든 "opinionated" 요소를 제거. 명세 생성과 5필드 요약을 빼고 **순수 양방향 번역**만 남긴 단순 구조:

```text
사용자 한국어 입력
        ↓  Solar Pro2 (KO → EN literal 번역, 구조 변형 없음)
영어 (질문은 질문으로, 요청은 요청으로)
        ↓  Claude Code (자체 실행)
영어 응답
        ↓  Solar Pro2 (EN → KO literal 번역, 마크다운·코드 보존)
사용자에게 한국어로 표시
```

Solar 두 호출은 **번역만** 한다. 명세 재구성, 5필드 구조화, 요약 모두 제거.

이 단순한 wrapper의 특성:

- Solar 비용 ~$0.001 / 호출 (무시 가능)
- 한국어 사용자가 영어 prompt engineering 없이 Claude를 활용
- 코드 블록·식별자·HTTP 에러 문자열까지 자연스럽게 한국어로 옮겨짐
- 5필드 강제 재구성 없이 Claude가 답한 그대로의 구조 보존

실제 산출물: [`results/demo_login_ko.md`](results/demo_login_ko.md)

## 5. 이 repo의 가치는 무엇인가

| 만약 ... | 가치 |
| --- | --- |
| 한국어 LLM harness를 진지하게 설계 중이라면 | **"안 되는 길을 미리 걸어봤다"는 정보** — 측정 방법론 함정 3가지 + 가설 검증 실패 패턴 |
| 한국어로 Claude Code를 자연스럽게 쓰고 싶다면 | section 4의 단순 wrapper 코드 (~12개 .py 파일) |
| 해커톤·발표·논문에서 negative result를 어떻게 정리하는지 궁금하다면 | `PROCESS.md`의 7단계 시행착오 기록 |

핵심 메시지:

> **단순 가설("한국어 → 영어 변환 → 효율 ↑")은 직관적으로 그럴듯하지만 실제로는 거의 모든 차원에서 깨졌다. 측정 방법론을 정직하게 정정하고 사용자 use case에 맞춰 구조를 단순화한 끝에, 결국 가장 단순한 양방향 번역 wrapper가 가장 유용함을 확인했다.**

## 6. 이 repo의 3개 문서 — 각자의 역할

| 문서 | 역할 |
| --- | --- |
| `README.md` (이 파일) | **실험 후기 + 왜 안 됐는지 정리.** repo의 본문. |
| `idea.md` | **원래의 야심찬 비전.** 토큰 절감 가설을 포함한 거대한 설계. 본 실험의 출발점. |
| `PROCESS.md` | **세부 시행착오 일지.** Phase 1~7의 의사결정, 정정 시점, 발견들. README 본문의 raw evidence. |

## 7. 그래도 돌려보고 싶다면 (Quickstart)

### 설치

```bash
cd /Users/gimseong-eon/Desktop/KoBridge
pip install -e .
```

### `.env` 파일

```text
UPSTAGE_API_KEY=up_...   # console.upstage.ai에서 발급
```

`ANTHROPIC_API_KEY`는 필요 없음 — Claude Code는 사용자의 claude.ai 구독으로 동작.

### CLI

```bash
# 단순 양방향 번역 풀 파이프라인 (section 4 구조)
kobridge pipeline "PDF 업로드해서 요약하는 기능 만들어줘"

# KO → EN literal 번역만
kobridge compile "로그인 기능 만들어줘"

# EN → KO literal 번역만
kobridge summarize --file claude_output.txt

# idea.md 예시 3개로 풀 벤치마크 (Claude Code 구독 사용)
kobridge bench --viz
```

### Library

```python
from kobridge import run_kobridge_b

r = run_kobridge_b("PDF 업로드해서 요약하는 기능 만들어줘")
print(r.final_output)
```

## 8. 디렉토리

```text
kobridge/                    section 4 단순 wrapper의 코드
├── solar_client.py
├── claude_code_client.py
├── prompts.py
├── compiler.py              KO → EN
├── summarizer.py            EN → KO (translate_to_ko가 메인, summarize_ko는 legacy)
├── pipeline.py              run_baseline_a / run_kobridge_b
├── benchmark.py             A/B 벤치마크 러너
├── viz.py                   matplotlib 차트 8종
└── cli.py

results/
└── demo_login_ko.md         section 4 구조의 풀 사이클 산출물

idea.md                      section 0의 원래 비전
PROCESS.md                   section 2 ~ 4의 시행착오 일지 (raw numbers 포함)
README.md                    이 파일 — 가설·실패·분석의 종합

# 로컬에만 보관 (gitignored — repo에는 미포함)
old/                         초기 구조로 만든 벤치 3세트, 차트 24장, legacy 코드.
                             README/PROCESS.md가 수치를 요약하므로 raw 파일은
                             저장소에 두지 않음.
cookbook/                    Upstage 공식 cookbook clone (외부 repo)
```

## 9. 후속 작업이 가능하다면

- [ ] section 3.1에서 본 프로젝트가 못 한 진짜 비교 — **A (한국어 raw) vs A' (literal 영어 raw)** 를 같은 tokenizer로 측정해서 원래 가설을 직접 시험
- [ ] section 2.3의 측정 방법론 함정 3가지를 일반 LLM 평가 framework으로 추상화
- [ ] section 3.2의 "Agent-ready 명세 → Claude verbosity 증가"를 별도 미니 실험으로 정량화 (이건 우리 설계가 강제한 게 아니라 Claude의 emergent 행동이라 진짜 흥미로운 finding)
- [ ] section 4의 단순 wrapper를 Claude Code custom command나 plug-in으로 패키징
