"""추가 협업 자료 업로드 (담당: 조장) — 인수인계서에 PR·대화·회의록·문서를 덧붙인다.

자료는 인수인계서와 같은 ChromaDB 컬렉션(document_id)에 source·file·order를 달아 저장한다.
업무(챕터)가 아니므로 MySQL에는 넣지 않고, 체크리스트와 리포트의 업무 목록에도 나타나지 않는다.
같은 이름의 파일을 다시 올리면 이전 내용을 바꾼다.
"""

import re
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from core.auth import CurrentUser, get_current_user, require_role
from core.chroma_client import get_collection
from core.database import get_db
from core.llm import embed_texts
from models.document import get_document_owner

router = APIRouter(tags=["material"])

SOURCE_TYPES = {"pr": "PR", "chat": "대화", "minutes": "회의록", "doc": "문서"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 인수인계서 업로드와 같은 상한
CHUNK_CHARS = 1500
EMBED_BATCH = 100


def split_records(text: str, label: str, chunk_chars: int = CHUNK_CHARS) -> list[str]:
    """문단(빈 줄)을 순서대로 모아 chunk_chars 안팎으로 자른다. 긴 문단은 줄, 그다음 글자 수로 나눈다."""
    pieces = []
    for paragraph in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        parts = [paragraph] if len(paragraph) <= chunk_chars else paragraph.split("\n")
        for part in parts:
            pieces += [part[i : i + chunk_chars] for i in range(0, len(part), chunk_chars)]
    chunks, current = [], ""
    for piece in (p.strip() for p in pieces):
        if not piece:
            continue
        if current and len(current) + len(piece) + 2 > chunk_chars:
            chunks.append(current)
            current = ""
        current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return [f"[{label}]\n{chunk}" for chunk in chunks]


def _require_owner(db: Session, document_id: str, current_user: CurrentUser) -> None:
    require_role(current_user, "mentor")
    if get_document_owner(db, document_id) != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="권한이 없습니다")


@router.post("/document/{document_id}/materials", status_code=201)
def upload_materials(
    document_id: str,
    source_type: str = Form(...),
    files: list[UploadFile] = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_owner(db, document_id, current_user)
    if source_type not in SOURCE_TYPES:
        raise HTTPException(status_code=400, detail="source_type은 pr, chat, minutes, doc 중 하나여야 합니다")

    # 전부 읽어 검증한 뒤에 저장한다 — 중간 파일에서 실패해 일부만 들어가는 일이 없게.
    parsed: dict[str, list[str]] = {}
    for upload in files:
        name = upload.filename or "제목 없음"
        raw = upload.file.read()
        if len(raw) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail=f"'{name}' 파일 크기는 10MB를 초과할 수 없습니다")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail=f"'{name}'을 텍스트로 읽을 수 없습니다 (.txt, .md만 지원)")
        chunks = split_records(text, f"{SOURCE_TYPES[source_type]} · {name}")
        if not chunks:
            raise HTTPException(status_code=400, detail=f"'{name}' 파일 내용이 비어 있습니다")
        parsed[name] = chunks

    collection = get_collection(document_id)
    for name, chunks in parsed.items():
        vectors = []
        for start in range(0, len(chunks), EMBED_BATCH):
            vectors += embed_texts(chunks[start : start + EMBED_BATCH])
        collection.delete(where={"file": name})  # 임베딩이 성공한 뒤에 바꾼다
        collection.add(
            ids=[str(uuid.uuid4()) for _ in chunks],
            embeddings=vectors,
            documents=chunks,
            metadatas=[
                {"document_id": document_id, "source": source_type, "file": name, "order": order}
                for order in range(len(chunks))
            ],
        )
    return _list_materials(document_id)


@router.get("/document/{document_id}/materials")
def list_materials(
    document_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_owner(db, document_id, current_user)
    return _list_materials(document_id)


def _list_materials(document_id: str) -> list[dict]:
    metadatas = get_collection(document_id).get(include=["metadatas"])["metadatas"]
    counts: dict[tuple[str, str], int] = {}
    for meta in metadatas:
        if meta and meta.get("file"):
            key = (meta["file"], meta["source"])
            counts[key] = counts.get(key, 0) + 1
    return [{"file": file, "source_type": source, "chunks": n} for (file, source), n in sorted(counts.items())]
