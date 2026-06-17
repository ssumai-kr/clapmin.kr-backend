# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

```bash
# 가상환경 활성화 (bash)
source venv/Scripts/activate

# 의존성 설치
pip install -r requirements.txt

# 서버 실행 (개발 - 파일 변경 시 자동 재시작)
uvicorn app.main:app --reload

# 어드민 계정 생성 (최초 1회)
python scripts/create_admin.py <username> <password>
```

API 문서: `http://localhost:8000/docs` (Swagger UI, 서버 실행 후 자동 생성)

## Architecture

FastAPI + SQLite (SQLAlchemy) 기반 개인 블로그 백엔드. 단일 어드민 계정만 존재하며, 조회 API는 public, 쓰기 API는 JWT 인증 필수.

```
app/
├── main.py          # FastAPI 앱 생성, CORS, 라우터 등록, 테이블 자동 생성
├── database.py      # SQLAlchemy 엔진/세션/Base 정의
├── core/
│   ├── config.py    # 환경변수 로드 (SECRET_KEY, DATABASE_URL, CORS_ORIGINS)
│   ├── security.py  # bcrypt 해싱, JWT 발급/검증
│   └── deps.py      # get_db / get_current_user 의존성 (라우터에서 Depends로 주입)
├── models/          # SQLAlchemy ORM 모델 (users, posts, projects 테이블)
├── schemas/         # Pydantic 스키마 (request/response 검증)
└── routers/         # 엔드포인트 (auth, posts, projects)
```

## Key Patterns

**인증 흐름**: `POST /api/auth/login` → JWT 발급 → 쓰기 엔드포인트에 `Authorization: Bearer <token>` 헤더로 전달. 라우터에서 `_: User = Depends(get_current_user)` 형태로 보호.

**조회수**: `GET /api/posts/{slug}` 호출 시 `post.view_count`를 +1 하고 커밋. 별도 엔드포인트 없음.

**DB**: 서버 시작 시 `Base.metadata.create_all(bind=engine)`으로 테이블 자동 생성. 스키마 변경 시 Alembic 없이 직접 DB 파일 삭제 후 재생성하거나 ALTER 수동 실행 필요.

**태그 필터**: `GET /api/posts?tag=python` — DB 쿼리 후 Python에서 필터링 (SQLite JSON 인덱스 미사용).

## Environment Variables

`.env.example` 복사 후 `.env` 생성. 필수 값:

| 변수 | 설명 |
|------|------|
| `SECRET_KEY` | JWT 서명 키 (`python -c "import secrets; print(secrets.token_hex(32))"`) |
| `DATABASE_URL` | 기본값 `sqlite:///./clapmin.db` — PostgreSQL 전환 시 이 값만 변경 |
| `CORS_ORIGINS` | 쉼표 구분, 공백 없이 (`http://localhost:5173,https://clapmin.kr`) |

## Dependencies Note

`passlib` 대신 `bcrypt`를 직접 사용함 — passlib 1.7.4가 bcrypt 4.x와 호환되지 않는 문제로 교체.
