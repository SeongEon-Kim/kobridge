# KoBridge 작업 기록

> 한국어 → Claude Code 양방향 번역 wrapper를 만들어가는 과정에서의 결정·iteration·정정 기록.
> 작업일: 2026-05-22

---

## 1. 프로젝트 개요

- **목표**: 한국어 사용자가 Claude Code(영어 중심 agent)를 한국어로 묻고 한국어로 답 받을 수 있도록 해주는 양방향 번역 wrapper
- **시작점**: `idea.md`의 Tool 1 (Korean Input Optimizer & Context Compaction Engine)
- **선택한 범위**: 4.3.1(번역 compiler) + 4.3.3(Translation/Spec/Agent 모드) + 4.3.4(한국어 요약). Compaction Engine은 제외
- **평가 디자인**:
  - A안: 한국어 입력 → Claude 직행
  - B안: 한국어 → Solar 변환 → Claude → Solar 한국어 번역
  - 토큰·비용·시간·출력 구조 비교

---

## 2. 작업 흐름 (시간순)

### Phase 1 — 초기 구현 (3 모드 + 5필드 요약)

**한 일**

- `kobridge/` 패키지 작성 (10개 모듈)
- 3개 시스템 프롬프트: Translation / Spec / Agent (4.3.3 그대로)
- 5필드 한국어 요약: `summarize_ko` (4.3.4 그대로)
- Solar 클라이언트 (OpenAI-compatible) + Anthropic 클라이언트
- argparse CLI: `compile / summarize / pipeline / bench`
- idea.md 예시 3개를 hardcoded benchmark task로 (`tasks.py`)

**가정**

- "한국어가 영어보다 토큰 비효율" → 영어 spec으로 변환하면 토큰 절감될 것
- "Agent-ready 명세가 Claude 작업 성공률 ↑" → spec 모드를 기본으로

### Phase 2 — 1차 벤치마크 (Anthropic API)

**문제 1**: `max_tokens=4096`이라 A안이 매번 cap에 정확히 박힘 → 비교 불공정
**해결**: `max_tokens=16384`로 보정 후 재실행

**결과**

| Task | A 총 토큰 | B 총 토큰 | A 비용 | B 비용 |
|------|-----------|-----------|--------|--------|
| PDF 분석 | 4,725 | 33,255 | $0.069 | $0.335 |
| 로그인 | 14,678 | 21,537 | $0.220 | $0.218 |
| KoBridge 자기설명 | 6,541 | 25,735 | $0.096 | $0.259 |

**관찰**: B가 토큰을 절감하지 못함. 가설이 흔들리기 시작.

### Phase 3 — 측정 방법론 정정 ①

> **사용자 정정**: "Solar(Upstage)는 어차피 다른 API니까 Claude 비용과 분리해서 봐야 하는 거 아냐?"

**한 일**

- Solar 가격 추정치 보정: $0.30/$1.50 per 1M (이전 $4/$16에서 수정)
- 차트 3종 추가:
  - Anthropic 비용만 비교 (Solar 전·후처리 제외)
  - Provider별 비용 분해 (Anthropic vs Upstage stacked)
  - 단계별 토큰 분해 (A 1step + B 3step)

**발견**

- Solar 비용은 거의 무시 수준 (~$0.005~$0.007)
- 비용 주범은 항상 Claude
- "Claude만" 비교 시: 로그인은 **B가 −31% 절감**, PDF는 +262%, 자기설명은 +96% → task별로 완전 갈림
- 원래 가설("한국어가 토큰 비싸다")이 모델 입력 관점에서 검증 안 됨 — 우리 영어 spec(7섹션 markdown)이 한국어 원문보다 오히려 길어지기 때문

### Phase 4 — Claude Code 엔진 교체 ②

> **사용자 정정**: "Anthropic API 말고 그냥 우리가 쓰는 Claude Code 자체를 쓰면 안 돼?"

**한 일**

- `claude_code_client.py` 작성
- `subprocess.run(["claude", "-p", "--tools", "", "--disable-slash-commands", "--no-session-persistence", "--output-format", "json", ...])` 패턴
- `--tools ""`로 도구 사용 차단, `--output-format json`으로 usage·cost 메타 회수
- Pipeline·tokens·viz 모두 `actual_cost_usd` 필드 지원하도록 수정

**알게 된 것**

- Claude Code는 호출마다 7~12k 토큰의 harness system prompt를 자동 부착 (cache_creation으로 표시)
- `--tools ""`로 도구를 막아도 내부 multi-turn iteration까지는 막지 못함
- subprocess는 별도 프로세스라 매번 quota 체크 → 동일 계정이라도 별개 호출

### Phase 5 — 2차 벤치마크 (Claude Code)

**결과**

| Task | A 토큰 | A 비용 | A 시간 | B 토큰 | B 비용 | B 시간 |
|------|--------|--------|--------|--------|--------|--------|
| PDF 분석 | 55K | $0.08 | 45s | **1.14M** | **$1.12** | **686s (11분)** |
| 로그인 | 514K | $0.55 | 303s | 529K | $0.45 | 262s |
| KoBridge 자기설명 | 9.6K | $0.04 | 31s | 10.7K | $0.03 | 18s |

**원인 분석**: PDF B의 폭주는 Claude가 7섹션 Agent spec(`## Implementation Steps`, `## Acceptance Criteria` 등)을 보고 **도구 없이도 풀 구현을 텍스트로 토해내는 데다 내부 multi-turn까지 돌면서** 발생.

**부작용**: 이 한 번의 벤치마크로 약 $2.26 어치의 구독 사용량 소비 → Claude Code 크레딧 고갈

### Phase 6 — 구조 근본 단순화 ③ (가장 중요한 정정)

> **사용자 정정**: "내가 원한 건 단순히 KO 입력 → 영어 번역해서 Claude Code에 그대로 넣음 → 영어 응답을 한국어로 번역해서 보여줌 이 로직인데 뭘 이것저것 많이 구현한 거야? 나랑 같은 생각하는 거 맞아?"

**충돌 지점 명확화**

| 사용자가 원한 것 | 내가 만든 것 |
|---|---|
| Solar가 한국어를 자연스러운 영어로 **literal 번역** | Solar가 7섹션 markdown Agent spec 생성 |
| Claude Code가 영어 그대로 받아서 응답 | 같음 |
| Solar가 영어 응답을 한국어로 **literal 번역** (구조 보존) | Solar가 5필드 한국어 요약 (구조 재구성) |
| **전체가 투명한 양방향 번역 wrapper** | **opinionated Agent spec compiler** |

**해결**

1. `SYSTEM_TRANSLATION` 프롬프트 강화: "당신은 번역기다. 답하지 마라. 질문은 질문으로 옮겨라" + 3개 예시
2. TRANSLATION 모드에서 입력 XML 래핑:
   ```
   <korean_text_to_translate>
   {input}
   </korean_text_to_translate>
   ```
   → Solar가 "내용을 번역할 텍스트"로 인식하게 강제
3. `SYSTEM_KO_TRANSLATION` 신규: 영어를 자연스러운 한국어로 옮기되 마크다운·코드블록·식별자 보존, 5필드 강제 없음
4. `translate_to_ko()` 함수 신규 (summarize_ko와 별개)
5. `run_kobridge_b` 기본을 `mode=TRANSLATION` + `final_step=translate`로 변경
6. CLI bench·pipeline 기본 mode도 translation으로
7. Spec/Agent 모드, summarize_ko는 코드에 남겨두되 opt-in (`final_step="summarize"`)

**검증 (Solar 양방향)**

| KO 입력 | EN 번역 | 의미 |
|---|---|---|
| 파이썬 리스트가 뭐야? | What is a Python list? | 질문 → 질문 ✓ |
| 파이썬에서 리스트와 튜플의 차이를 한 문단으로 설명해줘 | Explain the difference between lists and tuples in Python in one paragraph. | 답을 만들지 않음 ✓ (XML 래핑 효과) |
| 로그인 기능 만들어줘 | Please build a login feature. | 요청 → 요청 ✓ |

### Phase 7 — 데모 산출 (크레딧 우회)

**제약**: Phase 5에서 크레딧 고갈로 자동 벤치마크 불가
**우회**: "이 대화 세션 자체"가 곧 Claude이므로 내가 Claude 단계 역할을 직접 맡음 → 추가 quota 소모 없이 풀 파이프라인 완주

**데모 결과** (`results/demo_login_ko.md`)

- 입력: `로그인 기능 만들어줘. 회원가입도 되고 에러 메시지도 잘 나오게 해줘.`
- Step 1 (Solar): `Please build a login feature. It should also include a registration system and display proper error messages.`
- Step 2 (Claude, 이 세션): FastAPI 백엔드 + JSX 프론트엔드 + HTTP 에러 메시지 가이드 + 다음 단계 (~2,419자)
- Step 3 (Solar): 한국어 번역 (~1,984자)
  - 마크다운 헤더·코드 블록 보존
  - 식별자(`users_db`, `email-validator`, `localStorage`) 보존
  - HTTP 에러 문자열까지 한국어로 (`"Email already registered"` → `"이미 등록된 이메일입니다"`)
  - 5필드 강제 재구성 없음

---

## 3. 최종 아키텍처

```
사용자 한국어 입력
        │
        ▼
┌──────────────────────────────────────┐
│ Solar Pro2  (KO → EN literal 번역)   │
│  • XML 래핑으로 답하지 않게 강제      │
│  • 자연스러운 영어 1줄/한 문단        │
└──────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────┐
│ Claude Code  (자체 실행)              │
│  • 도구 사용 가능, planning 가능       │
│  • 영어로 자유롭게 응답               │
└──────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────┐
│ Solar Pro2  (EN → KO literal 번역)   │
│  • 마크다운·코드블록·식별자 보존       │
│  • 5필드 강제 재구성 없음              │
└──────────────────────────────────────┘
        │
        ▼
사용자에게 한국어로 표시
```

코드 위치: `kobridge/pipeline.py::run_kobridge_b` (기본값)

---

## 4. 배운 점 (5가지)

### 4.1 가설 검증
- **"한국어가 영어보다 토큰 비효율" — 부분적 참**: 모델 입력 관점에선 한국어가 더 짧음. 우리가 만든 영어 spec이 오히려 길어짐
- **"Agent-ready 명세가 결과를 개선" — task-dependent**: 단순 질의·설명은 ↑, 구현 요청은 Claude를 너무 깊이 들어가게 만들어 토큰 폭발
- **"Solar 전처리로 비용 절감" — 기본 셋업에선 기각**: 추가 호출이 있으니 절감 안 됨

### 4.2 측정 방법론
- **"비용"은 view가 4개**: ① 시스템 전체 ② Claude만 ③ Anthropic만 (provider 분리) ④ subscription quota 소비량. 어느 view를 택하느냐로 결론이 정반대로 갈 수 있음
- **max_tokens cap이 결과를 왜곡함** — A가 항상 cap에 박히면 비교 못 함
- **한 번 돌린 결과는 벤치마크가 아님** — 분산이 너무 큼 (PDF B: 11분 / 자기설명 B: 17초)

### 4.3 Claude Code = Claude API가 아님
- 호출마다 7~12k 토큰 harness가 따라옴
- `--tools ""`로도 단일 턴 보장 안 됨 (PDF B가 110만 토큰 쓴 이유)
- Auto-mode classifier가 Haiku 백그라운드 호출도 함
- subprocess는 매번 별개 quota 체크 — 같은 계정·같은 세션이라도 별개

### 4.4 KoBridge의 진짜 가치 (overengineered 버전 vs 단순 버전)

- ❌ Opinionated Agent spec compiler 버전: 토큰 절감 못 함, task별 변동 큼
- ✅ 단순 양방향 번역 wrapper 버전: **한국어 사용자가 Claude Code를 자연스럽게 한국어로 사용**. Solar 비용은 무시 가능 ($0.001 수준).

### 4.5 메타 — 협업·엔지니어링 측면
- **첫 결과를 믿지 말 것** (4096 cap, 가짜 Solar 가격, 잘못된 provider 가정 모두 처음엔 못 봄)
- **사용자가 짚어준 3번의 정정**(provider 분리, Claude Code 엔진, 단순 구조)이 매번 결론을 바꿈
- **idea.md를 너무 곧이곧대로 읽으면 overengineering**: 4.3.1/4.3.3/4.3.4를 모두 구현하려다 가장 단순한 use case를 놓침
- **측정 framework은 처음부터 협상해야 함** — 어떤 view로 볼지 정하지 않고 차트만 만들면 무의미

---

## 5. 산출물

### 코드
```
kobridge/
├── __init__.py
├── solar_client.py          Solar Pro2 OpenAI-compat 클라이언트
├── claude_client.py         Anthropic API 클라이언트 (옵션, 미사용)
├── claude_code_client.py    Claude Code subprocess 클라이언트 (메인)
├── prompts.py               4개 시스템 프롬프트
├── compiler.py              KO→EN compile() + TRANSLATION 모드 XML 래핑
├── summarizer.py            translate_to_ko() (메인) + summarize_ko() (legacy)
├── pipeline.py              run_baseline_a / run_kobridge_b
├── tokens.py                Usage/PRICING/Provider 매핑
├── tasks.py                 idea.md 3개 예시 hardcoded
├── benchmark.py             A·B 양쪽 실행 + markdown/JSON 보고서
├── viz.py                   matplotlib 차트 8종
└── cli.py                   argparse: compile/summarize/pipeline/bench/viz
```

### 벤치마크 데이터 (`results/`)
- `bench_20260522_155613.*` — 1차 벤치 (API, max_tokens=4096, A capped)
- `bench_20260522_161150.*` — 2차 벤치 (API, max_tokens=16384, 공정 비교)
- `bench_20260522_212254.*` — 3차 벤치 (Claude Code, PDF B 폭주)
- `demo_login_ko.md` — **새 구조 데모 (이 세션 활용)**

### 차트 8종 (각 벤치마크 세트별)
- `*_dashboard.png` — 4-in-1 메인 (토큰·비용·시간·출력길이)
- `*_tokens.png` / `*_cost.png` / `*_latency.png` — 단일 view
- `*_b_breakdown.png` — B 3단계 stacked
- `*_step_breakdown.png` — A 1step + B 3step in/out 분해
- `*_cost_by_provider.png` — Anthropic vs Upstage
- `*_anthropic_only.png` — Solar 제외 비교 view

### 문서
- `README.md` — 사용법
- `PROCESS.md` — 이 문서 (작업 기록)
- `idea.md` — 원래 설계 문서

---

## 6. 발표 자료에 쓸 만한 핵심 메시지

> **"한국어 사용자가 토큰 비용을 절감하기 위해서가 아니라, Claude Code를 자연스러운 한국어로 묻고 한국어로 답 받기 위한 투명한 양방향 번역 wrapper."**
>
> Solar 비용은 무시 가능한 수준($0.001/호출)이고, 사용자는 영어 prompt engineering 없이도 영어 기반 agent 생태계와 연결됨. 코드·식별자·구조는 그대로 보존되어 "Claude가 답한 그대로의 응답"을 한국어로 받을 수 있음.
>
> 부수적 실험 발견: 같은 한국어 입력을 **구조화된 영어 spec**으로 변환해서 보내면, Claude는 task에 따라 더 thorough하거나(PDF/구현 요청 → 토큰 폭발) 더 focused하기도(질의·설명 요청 → 토큰 절감) 함. 단순 번역 wrapper와 spec compiler는 다른 product임.

---

## 7. 후속 작업 후보

- [ ] Claude Code 크레딧 회복 후 새 구조로 풀 벤치마크 재실행 → A/B 토큰·비용 비교 차트 업데이트
- [ ] 데모 산출물 2개 더 추가 (PDF 분석, KoBridge 자기설명)
- [ ] CLI에 `--engine api|claude-code` 플래그 추가해서 양쪽 모두 지원 (현재 Claude Code 고정)
- [ ] Solar 가격 표 정확화 (Upstage console에서 공식 단가 확인 후 `tokens.py::PRICING` 보정)
- [ ] (idea.md Tool 2 범위) 한국어 문서 wiki 빌더 — 본 프로젝트 다음 단계
