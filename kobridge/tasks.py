"""Hard-coded benchmark tasks from idea.md examples."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BenchmarkTask:
    id: str
    title: str
    korean_input: str


IDEA_MD_TASKS: list[BenchmarkTask] = [
    BenchmarkTask(
        id="pdf_analysis_mvp",
        title="PDF 분석 MVP 기능 (idea.md 4.7.1)",
        korean_input=(
            "우리 프로젝트에서 사용자가 PDF를 올리면 내용을 읽고 요약해주는 기능을 만들고 싶어. "
            "근데 그냥 요약만 하면 별로니까 핵심 일정이나 제출물 같은 걸 뽑아주면 좋겠고, "
            "나중에는 질문도 할 수 있게 만들고 싶어. "
            "일단은 너무 복잡하지 않게 MVP로 만들고, 기존 화면 구조는 크게 바꾸지 않았으면 좋겠어."
        ),
    ),
    BenchmarkTask(
        id="login_feature",
        title="로그인/회원가입 기능 (idea.md 4.10 Demo 1)",
        korean_input="로그인 기능 만들어줘. 회원가입도 되고 에러 메시지도 잘 나오게 해줘.",
    ),
    BenchmarkTask(
        id="kobridge_self_describe",
        title="KoBridge 자체 설명 (idea.md 4.10 Demo 2)",
        korean_input=(
            "저희가 지금 하려는 건 한국어로 개발 요청을 하면 그걸 영어로 바꿔서 OpenCode 같은 데 넣고, "
            "결과를 다시 한국어로 번역해주는 건데, 단순 번역보다는 요구사항이나 테스트 기준 같은 걸 잘 잡아줘야 해요. "
            "그리고 가능하면 토큰도 줄었으면 좋겠고, 한국어 문서도 파싱해서 RAG처럼 쓸 수 있으면 좋겠습니다."
        ),
    ),
]
