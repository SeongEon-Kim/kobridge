## 1. 프로젝트 개요

- 프로젝트 배경
    - 최근 AI agent 생태계의 패러다임이 **"모델 자체"가 아니라 "모델 주변의 시스템(Harness)"으로 옮겨가고 있다**.
    
    그런데 한국어 사용자는 이 흐름에 두 가지 진입 장벽을 동시에 마주한다.
    
    1. **언어 자체의 비효율** — 한국어는 영어 중심 토크나이저에서 토큰 수가 2~5배까지 부풀려진다.
    2. **생태계의 비대칭** — OpenCode, Hermes Agent, OpenClaw 등 주요 agent harness는 영어 기반 프롬프트/문서를 전제로 설계되어 있다.
- 문제의식
    
    
    | 문제 영역 | 구체적 양상 | 영향 |
    | --- | --- | --- |
    | **입력 비효율** | 한국어 자연어 요청이 모호하고 토큰 수가 많음 | 비용 증가, agent 작업 실패율 상승 |
    | **Context 오염** | 긴 대화/배경 설명이 그대로 누적됨 | "context rot"으로 모든 frontier 모델의 출력 품질이 입력 길이가 길어질수록 저하됨 [Morph](https://www.morphllm.com/context-rot) |
    | **문서 활용 단절** | PDF/회의록을 매번 재해석 | 지식이 축적되지 않고 매 세션마다 휘발 |
- 핵심 목표
    - G1. 한국어 자연어 요청 → Agent-ready 영어 명세로 변환
    (요구사항, 제약조건, 성공기준이 포함된 실행 가능 명세)
    - G2. 긴 입력과 누적 컨텍스트 → Compact Context로 압축
    (Context Rot 방지, 토큰 비용 절감)
    - G3. 한국어 원문 문서 → 재사용 가능한 Markdown KB로 구조화
    (RAG처럼 매번 재검색하지 않고, 지식이 누적되는 구조)
- 활용 API 및 개발 방식
    
    
    | API | 용도 | 본 프로젝트 활용 |
    | --- | --- | --- |
    | **Solar Pro 3** | 한국어 특화 reasoning LLM | 의미 분석, 명세화, 한국어 요약 |
    | **Document Parse** | PDF/문서 → HTML·Markdown 변환 | 한국어 문서를 KB ingest 단계로 전달 |
    
    ![ChatGPT Image 2026년 5월 11일 오후 04_44_42.png](attachment:e78b7d20-170c-4b1c-90ff-89602bb95472:ChatGPT_Image_2026년_5월_11일_오후_04_44_42.png)
    

## 2. 문제 정의

### 2.1 한국어 입력의 비효율성

### 2.1.1 토큰 단위에서의 구조적 불이익

한국어는 영어 중심 토크나이저에서 **토큰 비용이 구조적으로 비싼 언어**다. 구체적 수치는 다음과 같다.

| 출처 | 측정값 |
| --- | --- |
| Tokenization Disparities 논문 (2025) | "비-Latin 문자 및 형태론적으로 복잡한 언어는 영어 대비 3~5배 높은 RTC(Relative Tokenization Cost) 비율을 보이며, 이는 연산 비용 증가와 실효 컨텍스트 활용도 감소로 이어진다" |

![ChatGPT Image 2026년 5월 11일 오후 04_48_38.png](attachment:d98ad754-a882-417e-bd8d-38fd518b530c:ChatGPT_Image_2026년_5월_11일_오후_04_48_38.png)

### 2.1.2 한국어 자연어 요청의 모호성

토큰 효율을 떠나서, 한국어 자연어 요청은 agent가 실행하기에 **명세가 부족**한 경우가 많다. 예를 들어 "로그인 기능 만들어줘. 회원가입도 되고 에러 안 나게 해줘"라는 요청은 인간에게는 자연스럽지만 agent에게는 다음 정보가 누락되어 있다.

```json
어떤 화면을 만들 것인가
어떤 API/엔드포인트가 필요한가
기존 프로젝트 구조 유지 여부
DB schema 변경 허용 여부
인증 방식 (세션? JWT? OAuth?)
에러 처리 수준
성공 판정 기준 (acceptance criteria)
```

이런 누락은 곧 **agent의 임의 해석**으로 이어지고, 임의 해석은 무관한 파일 수정, 테스트 없는 작업 완료 선언 등 silent failure로 연결된다.

### 2.1.3 영어 중심 Agent 생태계와의 호환 문제

Hermes Agent의 skill 시스템, OpenCode의 명령어, OpenClaw의 skill marketplace 등 주요 harness는 모두 영어 prompt와 영어 schema를 기본 전제로 한다. "LLM Wiki Agent는 source 파일을 자동으로 markdown으로 변환한 뒤 ingest하며, slash command (/wiki-ingest, /wiki-query, /wiki-lint, /wiki-graph)로 작동한다"는 식의 영어 워크플로우가 표준이다.

### 2.2 Context 관리의 어려움

- 같은 정보량 → 더 많은 토큰 → 컨텍스트 윈도우 더 빨리 소진 → Compaction 필요 시점 더 빨리 도래 → 매 압축마다 한국어 정보 손실 위험 증가

### 2.3 한국어 문서 활용의 어려움

- PDF/문서 구조 파싱 문제
    - 텍스트만 추출하면 **표·헤더·계층 구조**가 사라진다
    - 스캔본 PDF는 OCR 품질에 따라 정보 손실 발생
    - 한 문서 안에서도 회의록·논문·코드 등 형식이 혼재

"LLM은 문서 파일을 native하게 읽고 처리할 수 없다. 이 격차를 메우려면 파일을 LLM-readable 포맷으로 변환해야 한다. Document parsing은 복잡한 문서 파일을 HTML이나 Markdown 같은 포맷으로 변환하는 과정이며, 다양한 문서 레이아웃·표 형식·요소 다양성 때문에 결코 쉬운 문제가 아니다."

## 3. 전체 솔루션 구조

### 3.1 핵심 아이디어

- 한국어 입력을 Agent-ready prompt로 변환
- 긴 입력과 문서를 compact context로 압축
- 한국어 문서를 Wiki/RAG context로 구조화

![image.png](attachment:251387fe-a5b6-41bb-be1e-bdd241934b6d:77263116-9542-4f94-ae10-ec339e8597ad.png)

### 3.2 전체 시스템 흐름

```
한국어 입력 / 한국어 문서
→ Solar / Document Parse
→ Prompt 변환 / Context Compaction / 문서 구조화
→ Agent-ready Context
→ OpenCode / Hermes / OpenClaw / LLM Agent
→ 한국어 결과 요약
```

## 4. Tool 1. Korean Input Optimizer & Context Compaction Engine

## **4.1 개요**

**Korean Input Optimizer & Context Compaction Engine**은 한국어 사용자의 자연어 요청을 AI Agent가 더 잘 이해하고 실행할 수 있는 형태로 변환하는 Solar 기반 Harness 도구이다.

일반적으로 사용자는 개발 요청이나 작업 지시를 한국어로 자연스럽게 입력한다. 그러나 AI coding agent나 agentic development 도구는 영어 기반의 명확한 작업 명세, 제약조건, 출력 형식, 테스트 기준이 주어졌을 때 더 안정적으로 작동할 가능성이 높다. 또한 한국어 입력은 설명이 길어지거나 맥락이 분산되기 쉬워, 불필요한 token 사용과 context 오염을 유발할 수 있다.

따라서 본 도구는 한국어 입력을 단순히 영어로 번역하는 것이 아니라, **Agent가 실행 가능한 영어 기반 작업 명세로 변환하고, 긴 입력을 핵심 정보 중심의 compact context로 압축하는 것**을 목표로 한다.

즉, 이 도구의 핵심은 다음과 같다.

```
한국어 자연어 입력
→ Solar 기반 의미 분석
→ 요구사항 / 제약조건 / 실행 단계 / 테스트 기준 추출
→ 영어 기반 Agent-ready Prompt 생성
→ 불필요한 context 제거 및 compact context 생성
→ Agent 실행 결과를 다시 한국어로 요약
```

---

## 4.2 해결하고자 하는 문제

### 4.2.1 한국어 자연어 요청은 Agent에게 불명확할 수 있다

사용자가 한국어로 작업을 요청할 때, 요청 자체는 사람에게 자연스럽지만 Agent가 수행하기에는 모호한 경우가 많다.

예를 들어 다음과 같은 요청이 있다고 가정한다.

```
로그인 기능 만들어줘. 회원가입도 되고 에러 안 나게 해줘.
```

사람은 이 요청을 보고 대략적인 의도를 이해할 수 있지만, Agent가 실제로 코드를 수정하거나 작업을 수행하기 위해서는 다음 정보가 추가로 필요하다.

```
- 어떤 화면을 만들어야 하는가
- 어떤 API가 필요한가
- 기존 프로젝트 구조를 유지해야 하는가
- DB schema 변경이 필요한가
- 인증 방식은 무엇인가
- 에러 처리는 어느 수준까지 필요한가
- 테스트 기준은 무엇인가
- 성공 여부를 어떻게 판단할 것인가
```

즉, 한국어 요청을 그대로 Agent에게 전달하면 Agent가 의도를 임의로 해석하거나, 불필요한 파일을 수정하거나, 테스트 기준 없이 작업을 마무리할 가능성이 있다.

---

### 4.2.2 긴 한국어 입력은 token 낭비와 context 오염을 만들 수 있다

한국어로 회의 내용, 작업 배경, 요구사항, 예외사항을 모두 설명하다 보면 입력이 길어지기 쉽다. 긴 입력을 그대로 Agent에게 전달하면 다음과 같은 문제가 생긴다.

```
- 실제 작업에 필요 없는 배경 설명까지 context에 포함됨
- 반복된 설명으로 token 사용량이 증가함
- 핵심 요구사항과 부가 설명이 섞여 Agent가 중요한 정보를 놓칠 수 있음
- 이전 대화 맥락과 현재 작업 맥락이 섞여 context가 오염될 수 있음
- 장기 작업에서 비용과 응답 시간이 증가함
```

따라서 긴 한국어 입력을 그대로 전달하는 방식이 아니라, Agent가 실제로 필요한 정보만 남기는 **Context Compaction** 과정이 필요하다.

---

### 4.2.3 단순 번역만으로는 충분하지 않다

이 도구는 “한국어를 영어로 번역하는 도구”가 아니다. 단순 번역은 원문의 표현을 영어로 바꾸는 데 집중하지만, Agent 활용에서는 표현 변환보다 **실행 가능한 명세화**가 더 중요하다.

예를 들어 다음 두 결과는 큰 차이가 있다.

```
**단순 번역:**
Please make a login feature. Make signup possible too and prevent errors.

**Agent-ready Prompt:**
Implement an authentication feature with login and signup.

Requirements:
1. Add a signup flow with email and password fields.
2. Add a login flow with credential validation.
3. Reuse the existing project structure.
4. Do not modify unrelated files.
5. Display user-friendly error messages.

Acceptance Criteria:
- A new user can sign up.
- Existing users can log in.
- Invalid credentials show an error message.
- Existing tests should pass.
```

본 도구는 후자처럼 Agent가 바로 실행할 수 있는 명세를 만드는 것을 목표로 한다.

---

## 4.3. 핵심 기능

### 4.3.1 Korean-to-English Agent Prompt Compiler

사용자의 한국어 요청을 Solar API를 통해 영어 기반 Agent 실행 명세로 변환한다.

변환 결과에는 다음 요소가 포함된다.

```
- Task Goal
- Requirements
- Constraints
- Implementation Steps
- Acceptance Criteria
- Output Format
- Retry / Failure Handling Guide
```

이를 통해 한국어 사용자는 직접 영어 prompt engineering을 하지 않아도, Agent가 이해하기 쉬운 고품질 영어 명세를 사용할 수 있다.

---

### 4.3.2 Context Compaction

긴 한국어 입력, 대화 내용, 작업 설명을 핵심 정보만 남긴 compact context로 압축한다.

Compaction 과정에서 제거하는 정보는 다음과 같다.

```
- 반복된 설명
- 감정 표현이나 불필요한 배경 설명
- 현재 작업과 직접 관련 없는 맥락
- 이미 결정된 내용을 다시 설명하는 문장
- Agent 실행에 필요 없는 부가 정보
```

반대로 반드시 보존해야 하는 정보는 다음과 같다.

```
- 핵심 목표
- 기능 요구사항
- 제약조건
- 수정 대상
- 금지사항
- 성공 기준
- 테스트 기준
- 사용자가 명시한 선호사항
```

---

### 4.3.3 Prompt Optimization Mode

사용자는 목적에 따라 변환 방식을 선택할 수 있다.

| 모드 | 설명 | 사용 상황 |
| --- | --- | --- |
| Translation Mode | 한국어를 자연스러운 영어로 변환 | 단순 질의, 일반 대화 |
| Spec Mode | 요구사항 중심의 영어 작업 명세 생성 | 개발 요청, 업무 자동화 |
| Compact Mode | 긴 입력을 핵심 정보 중심으로 압축 | 긴 회의 내용, 장황한 요청 |
| Agent Mode | Agent 실행에 최적화된 prompt 생성 | OpenCode, Hermes, OpenClaw 연동 |
| Repair Mode | 에러 로그나 실패 결과를 재수정 명세로 변환 | 디버깅, 반복 수정 |

---

### 4.3.4 Korean Output Translator

Agent가 영어로 생성한 결과를 Solar를 통해 다시 한국어로 번역·요약한다.

단순 번역이 아니라 사용자가 이해하기 쉽게 다음 형식으로 정리한다.

```
- 수행한 작업 요약
- 변경된 내용
- 남은 이슈
- 사용자가 확인해야 할 부분
- 다음 액션
```

이를 통해 사용자는 Agent와 영어로 직접 소통하지 않아도 전체 작업 흐름을 한국어로 이해할 수 있다.

---

## 4.4. 동작 흐름

전체 동작 흐름은 다음과 같다.

```
1. 사용자가 한국어 요청을 입력한다.
2. 시스템이 입력 유형을 분류한다.
   - 단순 질문
   - 개발 요청
   - 긴 설명
   - 에러 로그
   - 문서 기반 질문
3. Solar가 한국어 입력에서 핵심 의도와 요구사항을 추출한다.
4. 불필요한 맥락을 제거하고 compact context를 생성한다.
5. compact context를 영어 기반 Agent-ready Prompt로 변환한다.
6. 변환된 prompt를 Agent 또는 LLM에 전달한다.
7. Agent의 응답을 다시 Solar로 한국어 요약한다.
8. 사용자는 원본 입력, compact context, 영어 명세, 최종 한국어 결과를 비교할 수 있다.
```

---

## 4.5. 시스템 구조

```
[User Korean Input]
        ↓
[Input Classifier]
        ↓
[Solar Context Analyzer]
        ↓
[Context Compaction Engine]
        ↓
[Agent-ready Prompt Generator]
        ↓
[OpenCode / Hermes / OpenClaw / LLM Agent]
        ↓
[Agent Output]
        ↓
[Solar Korean Summary Translator]
        ↓
[Final Korean Response]
```

각 단계의 역할은 다음과 같다.

| 단계 | 역할 |
| --- | --- |
| User Korean Input | 사용자가 한국어로 요청 입력 |
| Input Classifier | 입력 유형을 분류 |
| Solar Context Analyzer | 핵심 의도, 요구사항, 제약조건 추출 |
| Context Compaction Engine | 불필요한 맥락 제거 및 핵심 정보 압축 |
| Agent-ready Prompt Generator | 영어 기반 실행 명세 생성 |
| Agent | 실제 작업 수행 |
| Solar Korean Summary Translator | 결과를 한국어로 번역·요약 |
| Final Korean Response | 사용자에게 최종 결과 제공 |

---

## 4.6. Compaction 전략

본 도구에서의 compaction은 단순 요약이 아니라 **Agent 실행 성공률을 높이기 위한 작업 중심 압축**이다.

### 4.6.1 Prompt Compaction

장황한 한국어 요청을 짧고 명확한 작업 명세로 압축한다.

```
Before:
저희 서비스에 로그인 기능이 필요한데, 회원가입도 되어야 하고,
사용자가 잘못 입력하면 에러도 보여줘야 하고,
기존 UI랑 너무 다르게 만들지는 않았으면 좋겠어요.

After:
Task:
Implement login and signup.

Requirements:
1. Add email/password signup.
2. Add email/password login.
3. Show validation errors.
4. Keep UI consistent with existing components.

Constraints:
- Do not change unrelated files.
```

---

### 4.6.2 Requirement Compaction

사용자의 긴 설명에서 실제 요구사항만 추출한다.

```
보존할 정보:
- 무엇을 만들 것인가
- 어떤 조건을 만족해야 하는가
- 무엇을 하지 말아야 하는가
- 성공 기준은 무엇인가

제거할 정보:
- 반복 설명
- 불확실한 감탄사
- 작업과 무관한 배경
- 이미 명확한 내용의 중복 표현
```

---

### 4.6.3 Conversation Compaction

긴 회의나 대화 내용을 현재 작업에 필요한 결정사항 중심으로 압축한다.

```
Output Format:
Decisions:
- ...

Open Questions:
- ...

Action Items:
- ...

Constraints:
- ...
```

이 기능은 팀 프로젝트에서 회의 내용을 Agent 작업 지시로 변환할 때 유용하다.

---

### 4.6.4 Error-log Compaction

긴 에러 로그를 Agent가 수정하기 쉬운 형태로 압축한다.

```
Input:
긴 build log, test failure log, stack trace

Output:
Root Cause Hypothesis:
- ...

Relevant Files:
- ...

Fix Instruction:
- ...

Validation:
- Run ...
```

이를 통해 Agent에게 장황한 로그 전체를 전달하지 않고, 핵심 원인과 수정 방향만 전달할 수 있다.

---

## 4.7. 입력/출력 예시

### 4.7.1 원본 한국어 입력

```
우리 프로젝트에서 사용자가 PDF를 올리면 내용을 읽고 요약해주는 기능을 만들고 싶어.
근데 그냥 요약만 하면 별로니까 핵심 일정이나 제출물 같은 걸 뽑아주면 좋겠고,
나중에는 질문도 할 수 있게 만들고 싶어.
일단은 너무 복잡하지 않게 MVP로 만들고, 기존 화면 구조는 크게 바꾸지 않았으면 좋겠어.
```

---

### 4.7.2 Compact Context

```
Goal:
Build an MVP feature that processes uploaded PDF files and summarizes their contents.

Core Requirements:
1. Allow users to upload a PDF.
2. Extract and summarize the document content.
3. Identify key schedules and required submissions.
4. Prepare the structure for future Q&A support.

Constraints:
- Keep the MVP simple.
- Do not significantly change the existing UI structure.

Success Criteria:
- User can upload a PDF.
- System returns a summary.
- System extracts schedules and submission items.
```

---

### 4.7.3 Agent-ready Prompt

```
Implement an MVP PDF analysis feature.

Task Goal:
Allow users to upload a PDF and receive a structured summary.

Requirements:
1. Add a PDF upload interface.
2. Process the uploaded PDF through the existing backend flow.
3. Return a structured summary with:
   - Overall summary
   - Key dates
   - Required submissions
4. Keep the current UI structure as much as possible.
5. Design the response format so that future Q&A support can be added.

Constraints:
- Keep implementation minimal for MVP.
- Avoid large refactoring.
- Do not modify unrelated components.

Acceptance Criteria:
- A user can upload a PDF.
- The system displays a summary.
- The system displays key dates and submission items.
- Existing functionality remains unaffected.
```

---

### 4.7.4 최종 한국어 요약

```
요청하신 PDF 분석 MVP 기능을 구현하기 위한 작업 명세를 생성했습니다.
핵심 요구사항은 PDF 업로드, 문서 요약, 핵심 일정 및 제출물 추출입니다.
기존 UI 구조는 최대한 유지하고, 향후 Q&A 기능으로 확장할 수 있도록 응답 형식을 구조화하는 방향으로 정리했습니다.
```

---

## 4.8. 평가 방법

본 도구는 “영어로 바꾸면 더 좋다”는 주장을 단정하지 않고, 실험을 통해 검증한다.

### 4.8.1 Token 사용량 비교

한국어 원본 입력과 Solar 변환 후 Agent-ready Prompt의 token 수를 비교한다.

| 평가 항목 | 설명 |
| --- | --- |
| 원본 한국어 입력 token | 사용자가 입력한 한국어 요청의 token 수 |
| Compact context token | 압축된 context의 token 수 |
| Agent-ready prompt token | 최종 영어 명세의 token 수 |
| 압축률 | 원본 대비 compact context가 얼마나 줄었는지 |
| 전체 호출 비용 | Solar 호출 + Agent 호출 비용을 합산한 비용 |

---

### 4.8.2 Agent 응답 품질 비교

같은 작업을 두 방식으로 실행해 결과를 비교한다.

```
A안: 한국어 요청을 그대로 Agent에 입력
B안: Solar로 compact English spec을 생성한 뒤 Agent에 입력
```

비교 항목은 다음과 같다.

| 평가 항목 | 설명 |
| --- | --- |
| 요구사항 반영률 | 원래 요청의 핵심 요구사항이 반영되었는지 |
| 제약조건 준수율 | 하지 말아야 할 작업을 피했는지 |
| 출력 형식 일관성 | 결과가 구조화되어 있는지 |
| 작업 성공률 | 실제로 요청한 작업을 수행했는지 |
| 재시도 횟수 | 원하는 결과를 얻기까지 필요한 수정 횟수 |
| 사용자 이해도 | 최종 한국어 요약이 이해하기 쉬운지 |

---

### 4.8.3 Context Compaction 품질 평가

Compaction 결과가 단순히 짧기만 한 것이 아니라, 핵심 정보를 보존했는지 평가한다.

| 평가 항목 | 설명 |
| --- | --- |
| 압축률 | 원문 대비 token 수 감소 비율 |
| 정보 보존율 | 핵심 요구사항, 제약조건, 성공 기준이 유지되었는지 |
| 불필요 정보 제거율 | 반복 설명과 배경 정보가 제거되었는지 |
| 실행 가능성 | Agent가 compact context만 보고 작업할 수 있는지 |
| 재사용성 | compact context를 memory나 command로 재사용할 수 있는지 |

---

## 4.9. 기대 효과

### 4.9.1 한국어 사용자의 Agent 접근성 향상

사용자는 영어 prompt engineering을 직접 하지 않아도 한국어로 요청을 입력할 수 있다. 시스템이 이를 Agent가 이해하기 쉬운 영어 명세로 변환하기 때문에, 한국어 사용자도 영어 중심 Agent 생태계를 더 쉽게 활용할 수 있다.

---

### 4.9.2 Token 비용과 Context 낭비 감소

긴 한국어 입력을 그대로 전달하지 않고 핵심 정보만 남긴 compact context로 변환함으로써, 불필요한 token 사용을 줄일 수 있다. 특히 반복 작업이나 장기 대화에서는 context 오염을 줄이고 필요한 정보만 유지하는 효과가 있다.

---

### 4.9.3 Agent 실행 품질 향상 가능성

한국어 요청을 단순 번역하는 것이 아니라 요구사항, 제약조건, 테스트 기준이 포함된 명세로 변환하기 때문에 Agent가 작업 범위를 더 명확히 이해할 수 있다. 이를 통해 작업 성공률, 재시도 횟수, 결과 일관성 개선을 기대할 수 있다.

---

### 4.9.4 Harness로서의 확장성

이 도구는 단일 기능에 그치지 않고 다른 팀원이 구현할 Document Wiki Agent, RAG 시스템, OpenCode/Hermes/OpenClaw 연동과 결합할 수 있다.

예를 들어 Document Wiki Agent가 한국어 문서를 구조화하면, 본 도구는 그 결과를 다시 Agent-ready compact context로 압축할 수 있다. 또한 OpenCode와 연동할 경우, 한국어 개발 요청을 영어 개발 명세로 변환한 뒤 코드 수정 Agent에게 전달하는 중간 Harness 역할을 수행할 수 있다.

---

## 4.10. 데모 시나리오

### Demo 1. 한국어 입력 최적화

사용자가 다음 요청을 입력한다.

```
로그인 기능 만들어줘. 회원가입도 되고 에러 메시지도 잘 나오게 해줘.
```

시스템은 Solar를 호출해 다음 결과를 생성한다.

```
1. Compact Context
2. English Agent-ready Prompt
3. Acceptance Criteria
4. Korean Summary
```

화면에는 다음 정보를 함께 보여준다.

```
- 원본 한국어 입력
- 변환된 영어 명세
- 원본 대비 token 수 비교
- 보존된 요구사항
- 최종 한국어 요약
```

---

### Demo 2. Context Compaction

사용자가 긴 한국어 설명을 입력한다.

```
저희가 지금 하려는 건 한국어로 개발 요청을 하면 그걸 영어로 바꿔서 OpenCode 같은 데 넣고,
결과를 다시 한국어로 번역해주는 건데, 단순 번역보다는 요구사항이나 테스트 기준 같은 걸 잘 잡아줘야 해요.
그리고 가능하면 토큰도 줄었으면 좋겠고, 한국어 문서도 파싱해서 RAG처럼 쓸 수 있으면 좋겠습니다.
```

시스템은 이를 다음과 같은 compact context로 변환한다.

```
Project Goal:
Build a Korean-to-Agent Harness that converts Korean requests into agent-ready prompts.

Core Functions:
1. Convert Korean task requests into English specifications.
2. Preserve requirements, constraints, and acceptance criteria.
3. Reduce unnecessary context.
4. Translate agent outputs back into Korean.
5. Support future integration with Korean document RAG.

Evaluation:
- Token count reduction
- Requirement preservation
- Agent response quality
```

데모 화면에는 다음 정보를 보여준다.

```
- 원본 입력 token 수
- compact context token 수
- 압축률
- 보존된 요구사항
- 제거된 불필요 정보
- Agent-ready prompt
```

---

### Demo 3. Agent 실행 결과 한국어 요약

Agent가 영어로 결과를 반환하면 Solar가 이를 한국어로 요약한다.

```
Agent Output:
Implemented the authentication flow with signup and login pages...

Korean Summary:
로그인 및 회원가입 흐름이 구현되었습니다.
이메일/비밀번호 입력 필드가 추가되었고, 잘못된 입력에 대한 에러 메시지도 표시됩니다.
기존 프로젝트 구조를 유지하는 방향으로 작업되었습니다.
```

이 데모를 통해 사용자는 영어 기반 Agent를 사용하더라도 최종 결과를 한국어로 쉽게 이해할 수 있음을 보여준다.

---

## 4.11. 리스크와 대응 방안

| 리스크 | 설명 | 대응 방안 |
| --- | --- | --- |
| 영어 변환이 항상 성능을 높인다고 보장하기 어려움 | 작업 유형에 따라 한국어 직접 입력이 더 나을 수도 있음 | 성능 향상을 단정하지 않고 비교 실험으로 검증 |
| Solar 호출 비용이 추가됨 | 번역/압축 과정에서 추가 API 호출 발생 | Agent 호출 token 절감량과 품질 개선 효과를 함께 비교 |
| Compaction 과정에서 중요 정보가 사라질 수 있음 | 너무 강하게 압축하면 요구사항 누락 가능 | 요구사항, 제약조건, 성공 기준은 반드시 보존하도록 출력 schema 고정 |
| 영어 명세가 원래 의도를 왜곡할 수 있음 | 번역 과정에서 의미가 바뀔 수 있음 | 원본 한국어와 변환 결과를 함께 보여주고 사용자 확인 단계 제공 |
| Agent 연동이 복잡할 수 있음 | OpenCode/Hermes/OpenClaw 연동에 시간 소요 | 초기 MVP는 LLM 호출 기반으로 구현하고 이후 Agent 연동 확장 |

## 5. Tool 2. Korean Document Wiki Agent / RAG Context Builder

## 5.1 개요

Korean Document Wiki Agent / RAG Context Builder는 한국어 문서(논문, 가이드, 회의록, 코드 등)를 Hermes Agent의 `/llm-wiki` 명령을 통해 읽고, 정리하고, 연결하여 재사용 가능한 Markdown 기반 지식 베이스로 구조화하는 Solar 기반 Harness 도구이다.

기존 방식에서는 같은 문서라도 질문할 때마다 다시 검색하고, 맥락을 매번 재구성해야 했으며, 좋은 답변이 나와도 다음에 재활용되지 않았다. 본 도구는 이 문제를 해결하기 위해 문서를 한 번 구조화하면 이후에는 빠른 검색과 연결된 맥락으로 재사용할 수 있는 구조를 제공한다.

즉, 이 도구의 핵심은 다음과 같다.

```
한국어 원문 문서
→ Hermes Agent /llm-wiki (읽기, 정리, 연결, 구조화)
→ Markdown KB (SCHEMA.md, index.md, log.md, concepts/, entities/)
→ Reuse (빠른 검색, 연결된 맥락, 재사용 가능한 지식 자산)
```

---

## 5.2 해결하고자 하는 문제

### 5.2.1 반복 검색과 맥락 재구성 비용

기존에는 같은 문서나 주제에 대해 질문할 때마다 다음과 같은 작업이 반복되었다.

```
- 원문 문서를 다시 찾아서 열기
- 필요한 부분을 다시 읽고 요약
- LLM에게 같은 맥락을 매번 새로 제공
- 이전에 얻은 좋은 답변이나 정리 내용을 다시 입력
```

이는 단순히 불편한 것을 넘어 매 대화마다 토큰 비용이 중복 발생하고 맥락의 일관성이 떨어지는 문제로 이어진다.

---

### 5.2.2 한국어 문서를 Agent Context로 직접 활용하기 어렵다

한국어 문서는 구조가 일정하지 않고 PDF, 회의록, 강의 노트 등 다양한 형식으로 존재한다. 이를 Agent의 context로 직접 활용하려면 다음과 같은 문제가 발생한다.

```
- PDF에서 텍스트를 추출해도 구조 정보가 사라짐
- 긴 문서를 통째로 context에 넣으면 token 낭비
- 문서 내 여러 개념이 연결되어 있어도 Agent가 관계를 파악하기 어려움
- 문서 전체를 매번 읽히면 처리 속도와 비용이 증가함
```

---

### 5.2.3 좋은 정보가 축적되지 않는 구조

질문을 하고 좋은 답변을 받아도 그 내용이 어딘가에 정리되지 않으면 다음 질문 때 처음부터 다시 시작해야 한다. 기존 방식의 핵심 문제는 **지식이 대화에서 소비되고 사라진다는 것**이다.

```
- 한 번 정리된 내용을 다음 대화에서 재사용할 수 없음
- 문서에서 추출한 핵심 개념이 축적되지 않음
- 관련 문서 간 연결 관계가 유지되지 않음
- Agent가 매번 새로운 맥락에서 시작함
```

---

## 5.3 핵심 기능

### 5.3.1 Document Parser & Structurizer

다양한 형식의 한국어 원문 문서를 읽고 구조화된 형태로 변환한다.

지원 입력 형식은 다음과 같다.

```
- 논문 / 기사 (PDF, markdown, plain text)
- 문서 / 가이드 (PDF, docx, notion export)
- 회의록 / 대화 (txt, md)
- 코드 / 자료 (GitHub README, code comments)
```

Solar Document Parse API를 활용하여 PDF의 텍스트와 구조를 추출하고, Hermes Agent가 이를 읽고 핵심 구성 요소를 식별한다.

구조화 결과에는 다음 요소가 포함된다.

```
- 문서 제목 및 출처
- 핵심 개념 목록
- 주요 주장 / 결론
- 관련 개념 간 연결 관계
- 실용 적용 가능성
- 참고 문헌 / 링크
```

---

### 5.3.2 Wiki Builder (/llm-wiki)

Hermes Agent의 `/llm-wiki` 명령을 통해 구조화된 정보를 Markdown KB로 변환한다.

생성되는 Markdown KB 구조는 다음과 같다.

| 파일/폴더 | 역할 |
| --- | --- |
| `SCHEMA.md` | KB 전체 구조와 작성 규칙 정의 |
| `index.md` | 전체 문서 목록 및 핵심 개념 색인 |
| `log.md` | 처리 이력, 업데이트 기록 |
| `concepts/` | 핵심 개념별 개별 Markdown 파일 |
| `entities/` | 인물, 기관, 프로젝트 등 엔티티 파일 |

각 concept 파일의 구조 예시는 다음과 같다.

```markdown
# [개념명]

## 정의
...

## 핵심 내용
...

## 관련 개념
-[[관련개념1]]
-[[관련개념2]]

## 출처
-[문서명](경로)

## 실용 적용
...
```

---

### 5.3.3 RAG Context Builder

구조화된 Markdown KB를 Agent가 검색하고 활용할 수 있는 RAG(Retrieval-Augmented Generation) 컨텍스트로 변환한다.

RAG 구성 방식은 MVP 단계와 확장 단계로 나뉜다.

| 단계 | 방식 | 설명 |
| --- | --- | --- |
| MVP | Keyword Search + Chunk Retrieval | Vector DB 없이 키워드 기반 검색 |
| 확장 | Vector Embedding + Semantic Search | 의미 기반 유사도 검색 |

검색 결과는 Context Compaction Engine과 연동하여 Agent-ready compact context로 변환된다.

```
사용자 질문
→ index.md에서 관련 concept 검색
→ 해당 concept 파일 로드
→ Context Compaction (Tool 1 연동)
→ Agent-ready context 생성
→ Agent에 전달
```

---

### 5.3.4 Knowledge Graph Linker

문서 내 개념들 간의 연결 관계를 파악하고 그래프 형태로 유지한다.

```
- 개념 간 [[Wiki Link]] 생성
- 관련 문서 간 상호 참조
- 상위/하위 개념 계층 구조 유지
- 시간순 업데이트 이력 관리 (log.md)
```

이를 통해 단순한 문서 모음이 아닌 **연결된 지식 네트워크**를 구성한다.

---

## 5.4 동작 흐름

전체 동작 흐름은 다음과 같다.

```
1. 사용자가 한국어 원문 문서를 입력한다. (논문, 가이드, 회의록, PDF 등)
2. Document Parser가 문서 형식을 인식하고 텍스트와 구조를 추출한다.
3. Hermes Agent의 /llm-wiki가 문서를 읽고 핵심 개념을 추출한다.
4. Wiki Builder가 concepts/, entities/ 구조로 Markdown KB를 생성한다.
5. Knowledge Graph Linker가 개념 간 연결 관계를 설정한다.
6. index.md와 log.md를 업데이트하여 KB를 최신 상태로 유지한다.
7. 사용자가 질문하면 RAG Context Builder가 관련 chunk를 검색한다.
8. 검색 결과를 Tool 1의 Context Compaction과 연동하여 compact context를 생성한다.
9. Agent가 compact context를 기반으로 근거 있는 답변을 생성한다.
10. 답변 결과를 다시 KB에 반영하여 지식을 축적한다.
```

---

## 5.5 시스템 구조

```
[Korean Document Input]
        ↓
[Document Parser & Structurizer]
  (Solar Document Parse API)
        ↓
[/llm-wiki (Hermes Agent)]
        ↓
[Markdown KB]
 ├── SCHEMA.md
 ├── index.md
 ├── log.md
 ├── concepts/
 └── entities/
        ↓
[Knowledge Graph Linker]
        ↓
[RAG Context Builder]
        ↓
[Tool 1: Context Compaction Engine]
        ↓
[Agent-ready Context]
        ↓
[OpenCode / Hermes / LLM Agent]
        ↓
[Korean Answer + KB Update]
```

각 단계의 역할은 다음과 같다.

| 단계 | 역할 |
| --- | --- |
| Korean Document Input | 사용자가 한국어 문서를 입력 |
| Document Parser | 형식 인식 및 텍스트/구조 추출 |
| /llm-wiki | 핵심 개념 추출 및 구조화 |
| Markdown KB | 재사용 가능한 지식 베이스 저장소 |
| Knowledge Graph Linker | 개념 간 연결 관계 생성 및 유지 |
| RAG Context Builder | 질문에 맞는 관련 chunk 검색 |
| Context Compaction | Tool 1 연동, compact context 생성 |
| Agent | 실제 답변 생성 |
| KB Update | 답변 결과를 KB에 반영하여 지식 축적 |

---

## 5.6 Wiki 구조 전략

본 도구에서의 Wiki 구조화는 단순한 문서 저장이 아닌 **Agent가 재사용할 수 있는 지식 자산 구축**이다.

### 5.6.1 Document-level Structuring

원문 문서를 KB에 추가할 때 다음 구조로 변환한다.

```
Before:
[원문 PDF 또는 긴 한국어 문서 전문]

After:
concepts/rag-retrieval.md
---
# RAG Retrieval

## 정의
RAG(Retrieval-Augmented Generation)는 외부 지식 베이스에서
관련 정보를 검색하여 LLM의 생성을 보강하는 방식이다.

## 핵심 내용
- Dense retrieval vs Sparse retrieval
- Chunk size와 검색 품질의 관계
- Re-ranking 전략

## 관련 개념
- [[Vector-Embedding]]
- [[Context-Window]]

## 출처
- [RAG 논문 요약](sources/rag-paper.md)
---
```

---

### 5.6.2 Concept-level Linking

개념 파일 간 연결을 통해 지식 네트워크를 구성한다.

```
보존할 연결 정보:
- 상위 개념 (broader concept)
- 하위 개념 (narrower concept)
- 관련 개념 (related concept)
- 반대 개념 (opposing concept)
- 사용 사례 (use case)

제거할 정보:
- 원문의 서론/결론의 반복 표현
- 논문 형식에서의 형식적 문장
- 이미 다른 concept 파일에 있는 중복 내용
```

---

### 5.6.3 Session-level KB Update

대화나 작업이 끝난 후 새롭게 얻은 지식을 KB에 반영한다.

```
Output Format:
New Concepts:
- [[새로운개념1]]: 정의 및 내용
- [[새로운개념2]]: 정의 및 내용

Updated Concepts:
- [[기존개념1]]: 변경 내용

New Connections:
- [[개념A]] → [[개념B]]: 연결 관계

log.md Update:
- [날짜] [작업 내용] [영향받은 파일]
```

이 기능은 매 대화 이후 KB를 자동으로 보완하여 지식이 복리처럼 축적되도록 한다.

---

### 5.6.4 Query-level Chunk Retrieval

사용자 질문에 맞는 관련 chunk를 검색하여 compact context를 생성한다.

```
Input:
사용자 질문 (한국어)

Output:
Relevant Chunks:
- concepts/rag-retrieval.md (relevance: 0.92)
- concepts/vector-embedding.md (relevance: 0.78)

Compact Context:
[Tool 1 Context Compaction을 통해 생성된 Agent-ready context]

Source References:
- [출처1]
- [출처2]
```

---

## 5.7 입력/출력 예시

### 5.7.1 원본 한국어 문서 입력

```
[입력: RAG 관련 논문 PDF]
본 논문에서는 Retrieval-Augmented Generation(RAG)의 최신 동향을 살펴본다.
특히 Dense Passage Retrieval과 Sparse Retrieval의 비교 분석을 통해
한국어 도메인에서의 적용 가능성을 탐구한다...
(이하 30페이지 분량의 논문 전문)
```

---

### 5.7.2 생성된 Markdown KB

```markdown
# concepts/rag-retrieval.md

## 정의
RAG는 외부 검색 결과를 LLM 생성에 통합하는 방식이다.

## 핵심 비교: Dense vs Sparse
| 방식 | 장점 | 단점 |
|------|------|------|
| Dense | 의미 기반 검색 | 학습 필요 |
| Sparse | 빠른 구현 | 키워드 의존 |

## 한국어 적용 시 고려사항
-형태소 분석 필요
-한국어 특화 임베딩 모델 권장

## 관련 개념
-[[Vector-Embedding]]
-[[Context-Compaction]]
-[[Solar-API]]

## 출처
-[RAG 논문](sources/rag-2024.md)
```

---

### 5.7.3 RAG 기반 질의응답

```
사용자 질문:
한국어 문서에서 RAG를 쓸 때 어떤 점을 주의해야 해?

검색 결과:
- concepts/rag-retrieval.md (관련도: 0.92)
- concepts/korean-nlp.md (관련도: 0.81)

Agent-ready Context (Tool 1 연동):
Relevant knowledge:
1. Korean RAG requires morpheme analysis before tokenization.
2. Korean-specific embedding models (e.g., Solar) outperform
   general models in Korean retrieval tasks.
3. Chunk size of 512 tokens recommended for Korean documents.

Answer the user's question based on the above context.

최종 한국어 답변:
한국어 RAG 적용 시 형태소 분석 전처리가 필수입니다.
Solar와 같은 한국어 특화 임베딩 모델 사용을 권장하며,
chunk 크기는 512 토큰 내외가 효과적입니다.
```

---

## 5.8 평가 방법

### 5.8.1 KB 구축 품질 평가

원문 문서 대비 생성된 Markdown KB의 품질을 평가한다.

| 평가 항목 | 설명 |
| --- | --- |
| 핵심 개념 추출률 | 원문의 핵심 개념이 concepts/ 파일로 생성되었는지 |
| 연결 완성도 | 관련 개념 간 [[Wiki Link]]가 적절히 생성되었는지 |
| 정보 보존율 | 원문의 핵심 내용이 KB에 보존되었는지 |
| 중복 제거율 | 반복 표현이 적절히 제거되었는지 |
| 재사용 가능성 | KB만 보고 Agent가 질문에 답할 수 있는지 |

---

### 5.8.2 RAG 검색 품질 평가

사용자 질문에 대한 검색 결과의 적합성을 평가한다.

| 평가 항목 | 설명 |
| --- | --- |
| 검색 정확도 | 질문과 관련된 chunk가 상위에 검색되는지 |
| 맥락 완성도 | 검색된 chunk만으로 답변이 가능한지 |
| 할루시네이션 감소율 | KB 기반 답변과 일반 답변의 정확도 비교 |
| 응답 일관성 | 같은 질문에 대해 일관된 답변이 나오는지 |
| 출처 추적 가능성 | 답변의 근거를 원문까지 추적할 수 있는지 |

---

### 5.8.3 Tool 1과의 연동 효과 평가

Tool 1의 Context Compaction과 연동했을 때의 효과를 측정한다.

| 평가 항목 | 설명 |
| --- | --- |
| Token 절감율 | 원문 대비 RAG+Compaction 이후 token 수 비교 |
| 답변 품질 | 전체 문서 입력 vs RAG 검색 결과 입력 결과 비교 |
| 처리 속도 | 전체 문서 처리 vs chunk 검색 처리 시간 비교 |

---

## 5.9 기대 효과

### 5.9.1 지식의 복리 효과

문서를 한 번 구조화하면 이후에는 매번 다시 읽히지 않아도 된다. 새로운 문서가 추가될수록 KB는 더 풍부해지고 질문에 대한 답변 품질도 향상된다. 지식이 소비되는 것이 아니라 **복리처럼 축적**된다.

---

### 5.9.2 한국어 문서의 Agent 활용 가능성 확장

PDF, 회의록, 강의 노트 등 구조화되지 않은 한국어 문서도 KB로 변환하면 Agent가 직접 활용할 수 있는 context로 만들 수 있다. 이를 통해 한국어 사용자는 자신이 보유한 문서 자산을 Agent 워크플로우에 통합할 수 있다.

---

### 5.9.3 할루시네이션 감소

근거 있는 KB 기반 답변을 생성함으로써 LLM의 할루시네이션을 줄일 수 있다. 모든 답변이 KB 내 특정 concept 파일에서 검색된 내용을 기반으로 하기 때문에 출처 추적이 가능하다.

---

### 5.9.4 Tool 1과의 시너지

Tool 2에서 생성한 RAG context를 Tool 1의 Context Compaction Engine과 연동하면 다음과 같은 시너지 효과가 발생한다.

```
- 한국어 질문 → Tool 1이 Agent-ready prompt로 변환
- 관련 KB 검색 → Tool 2가 compact context 제공
- Agent가 한국어 문서 기반으로 정확한 답변 생성
- 답변 결과를 다시 한국어로 요약하여 사용자에게 전달
- 새로운 지식을 KB에 반영하여 다음 질문에 활용
```

---

## 5.10 데모 시나리오

### Demo 1. 한국어 문서 → Markdown KB 구축

사용자가 한국어 강의 자료 PDF를 업로드한다.

```
입력: LLM Agent 강의 자료.pdf (50페이지)
```

시스템이 `/llm-wiki`를 통해 다음을 생성한다.

```
생성된 파일:
- concepts/llm-agent.md
- concepts/rag-retrieval.md
- concepts/context-window.md
- concepts/prompt-engineering.md
- entities/hermes-agent.md
- index.md (전체 색인 업데이트)
- log.md (처리 이력 기록)
```

화면에는 다음 정보를 함께 보여준다.

```
- 처리된 문서: LLM Agent 강의 자료.pdf
- 생성된 concept 파일 수: 4개
- 생성된 entity 파일 수: 1개
- 개념 간 연결 수: 12개
- 원문 대비 token 절감율: 73%
```

---

### Demo 2. KB 기반 질의응답

사용자가 KB에 있는 내용에 대해 질문한다.

```
사용자 질문:
Hermes Agent에서 Human-in-the-loop는 어떻게 동작해?

검색 결과:
- entities/hermes-agent.md (관련도: 0.95)
- concepts/agent-loop.md (관련도: 0.82)

Tool 1 연동 compact context:
Human-in-the-loop in Hermes Agent:
1. Agent pauses at key decision points.
2. User confirms or modifies the proposed action.
3. Agent resumes with updated context.

최종 한국어 답변:
Hermes Agent의 Human-in-the-loop는 Agent가 주요 결정 지점에서
사용자의 확인을 받고 진행하는 방식입니다. Agent가 임의로 작업을
진행하지 않고, 사용자가 중간에 개입하여 방향을 수정할 수 있습니다.
```

---

### Demo 3. 새로운 문서 추가 및 KB 확장

회의록을 추가하여 기존 KB와 연결한다.

```
입력: 2026-05-09 Hermes Agent 데모 회의록.md

업데이트 내용:
- entities/hermes-agent.md: 데모 결과 섹션 추가
- concepts/llm-wiki.md: 새로운 연결 관계 추가
- log.md: 2026-05-09 업데이트 이력 기록

새로 생성된 연결:
- [[Hermes-Agent]] → [[LLM-Wiki-Demo-2026]]
- [[Human-in-the-loop]] → [[Demo-Feedback-2026]]
```

사용자는 문서를 추가할수록 KB가 확장되고, 이후 질문의 답변 품질도 함께 향상됨을 확인할 수 있다.

---

## 5.11 리스크와 대응 방식

| 리스크 | 설명 | 대응 방식 |
| --- | --- | --- |
| PDF 파싱 오류 | 스캔본 PDF나 복잡한 레이아웃에서 텍스트 추출 실패 | Solar Document Parse API 활용, 파싱 실패 시 사용자에게 수동 입력 요청 |
| KB 구조 불일치 | 문서마다 다른 구조로 인해 concept 파일 품질이 일정하지 않음 | SCHEMA.md로 출력 스키마를 고정하여 일관성 유지 |
| 검색 정확도 한계 | Keyword search만으로는 의미 기반 질문에 답하기 어려움 | MVP는 keyword + chunk retrieval, 이후 vector embedding으로 확장 |
| KB 규모 증가에 따른 성능 저하 | 파일 수가 많아지면 index.md 검색 속도 저하 | index.md를 계층 구조로 분리, 카테고리별 하위 index 생성 |
| Tool 1과의 연동 복잡성 | Context Compaction 연동 시 파이프라인이 복잡해질 수 있음 | 초기에는 독립 모듈로 구현 후 단계적으로 연동 |
| 한국어 형태소 처리 | 한국어 특성상 검색 성능이 영어 대비 낮을 수 있음 | Solar API의 한국어 특화 기능 활용, 검색 전 형태소 분석 적용 |

## 6. Harness Engineering 적용 당위성

### 6.1 왜 Harness인가

- 단순 앱이 아니라 Agent의 입력, context, 실행 품질을 개선하는 구조
- 사람이 직접 코드를 계속 수정하는 방식이 아니라 Agent가 수행하기 쉬운 환경을 제공

### 6.2 Harness 요소와 적용 방식

| Harness 요소 | 본 프로젝트 적용 |
| --- | --- |
| Context Management | 한국어 입력과 문서를 Agent-ready context로 변환 |
| Context Compaction | 긴 입력과 문서를 핵심 정보 중심으로 압축 |
| Skill | 번역, 요약, 문서 파싱, RAG 검색 기능 제공 |
| Agent | OpenCode, Hermes, OpenClaw 등과 연동 가능 |
| Commands | 반복 작업을 고정 prompt로 실행 |
| Hooks | token 측정, 번역, 검색, 결과 검증 자동화 가능 |

## 7. 평가 계획 및 최종 산출물

### 7.1 평가 계획

| 평가 항목 | 설명 |
| --- | --- |
| Token 사용량 | 한국어 원문 대비 compact context / 영어 명세 token 비교 |
| 응답 품질 | 한국어 직접 입력 vs Solar 변환 입력 결과 비교 |
| 요구사항 보존율 | 핵심 요구사항, 제약조건, 테스트 기준이 유지되었는지 평가 |
| Document RAG 품질 | 질문에 맞는 chunk 검색 및 근거 기반 답변 가능 여부 평가 |
| 사용자 활용성 | 한국어 사용자가 Agent를 더 쉽게 활용할 수 있는지 평가 |

### 7.2 리스크 및 대응 방안

| 리스크 | 대응 방안 |
| --- | --- |
| 영어 변환이 항상 성능을 높인다고 보장하기 어려움 | 성능 향상을 단정하지 않고 비교 실험으로 검증 |
| Compaction 과정에서 중요 정보가 누락될 수 있음 | 요구사항/제약조건/성공 기준 보존 schema 적용 |
| OpenCode/Hermes/OpenClaw 연동이 복잡할 수 있음 | 초기 MVP는 LLM 호출 기반으로 구현 후 확장 |
| RAG 구현 시간이 부족할 수 있음 | Vector DB 없이 keyword search + chunk retrieval로 MVP 구성 |

### 7.3 최종 산출물

- 서비스 링크 또는 데모 영상
- GitHub repository 또는 소스코드 압축 파일
- Harness 관련 코드
- Solar Prompt Compiler 프로토타입
- Context Compaction Engine
- Document Parse 기반 Wiki/RAG 프로토타입
- token 사용량 및 응답 품질 비교 결과