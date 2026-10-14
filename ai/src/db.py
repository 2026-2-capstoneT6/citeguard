"""DB 접속 설정. .env에 값이 없으면 로컬 개발 컨테이너(backend/README.md)의 기본값을 쓴다."""

from __future__ import annotations

import os
from urllib.parse import quote

from dotenv import load_dotenv

# backend/README.md의 docker run 값과 같다. 로컬 개발 전용.
_DEFAULTS = {
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5432",
    "POSTGRES_DB": "citeguard",
    "POSTGRES_USER": "citeguard",
    "POSTGRES_PASSWORD": "devpassword",
}


def get_dsn() -> str:
    """DATABASE_URL이 있으면 그대로, 없으면 POSTGRES_*(없으면 기본값)로 조립한다."""
    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if url:
        # SQLAlchemy 방언 표기(postgresql+psycopg://)는 psycopg가 받지 못한다.
        return url.replace("postgresql+psycopg://", "postgresql://", 1)
    v = {k: os.environ.get(k) or d for k, d in _DEFAULTS.items()}
    return (f"postgresql://{quote(v['POSTGRES_USER'])}:{quote(v['POSTGRES_PASSWORD'])}"
            f"@{v['POSTGRES_HOST']}:{v['POSTGRES_PORT']}/{v['POSTGRES_DB']}")
