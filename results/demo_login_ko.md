# 백엔드 (FastAPI)

```python
# auth.py
from fastapi import FastAPI, HTTPException
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta

pwd = CryptContext(schemes=["bcrypt"])
SECRET = "change-me"  # 프로덕션 환경에서는 환경 변수 사용
users_db = {}  # 실제 DB로 교체 필요

def hash_password(p): return pwd.hash(p)
def verify_password(p, h): return pwd.verify(p, h)

def make_token(email):
    return jwt.encode(
        {"sub": email, "exp": datetime.utcnow() + timedelta(hours=24)},
        SECRET, algorithm="HS256"
    )
```

```python
# main.py
@app.post("/register")
def register(email: str, password: str):
    if email in users_db:
        raise HTTPException(400, "이미 등록된 이메일입니다")
    if len(password) < 8:
        raise HTTPException(422, "비밀번호는 최소 8자 이상이어야 합니다")
    users_db[email] = hash_password(password)
    return {"token": make_token(email)}

@app.post("/login")
def login(email: str, password: str):
    h = users_db.get(email)
    if not h or not verify_password(password, h):
        raise HTTPException(401, "잘못된 이메일 또는 비밀번호입니다")
    return {"token": make_token(email)}
```

## 프론트엔드 (오류 표시)

```jsx
async function handleSubmit(email, password) {
  try {
    const res = await fetch('/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    });
    if (!res.ok) {
      const err = await res.json();
      setError(err.detail);  // "잘못된 이메일 또는 비밀번호입니다", 등
      return;
    }
    const { token } = await res.json();
    localStorage.setItem('token', token);
  } catch (e) {
    setError('네트워크 오류. 다시 시도해 주세요.');
  }
}
```

## 사용자 대상 오류 메시지
- **400** — "이미 등록된 이메일입니다" (기존 이메일로 등록 시도)
- **401** — "잘못된 이메일 또는 비밀번호입니다" (로그인 실패 — 계정 열거 방지를 위해 일반적인 메시지 유지)
- **422** — "비밀번호는 최소 8자 이상이어야 합니다" (유효성 검사)
- 네트워크 실패 — "연결 오류. 인터넷 연결을 확인하세요."

## 권장 다음 단계
- 메모리 내 `users_db`를 PostgreSQL로 교체
- `email-validator` 같은 라이브러리로 이메일 형식 검증 추가
- 로그인 시도 제한 (5회 실패 시 15분 잠금)으로 무차별 대입 방지
- 토큰 저장을 위해 `localStorage` 대신 HTTPS 전용 쿠키 사용