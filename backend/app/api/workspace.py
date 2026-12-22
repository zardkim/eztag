"""
워크스페이스 API

흐름:
  1. GET  /current-session          현재 editing 세션 조회 (없으면 자동 생성)
  2. POST /load-folder              라이브러리 폴더에서 파일 불러오기
  3. POST /load-files               개별 파일 불러오기
  4. PUT  /items/{id}/stage-tags    태그 변경 임시 저장 (파일 미반영)
  5. PUT  /items/{id}/stage-rename  파일명 변경 임시 저장 (파일 미반영)
  6. POST /session/{id}/apply       전체 스테이징 → 실제 파일에 일괄 반영
  7. POST /items/{id}/apply         단일 파일 즉시 반영
  8. GET  /history                  완료된 세션 히스토리 목록
  9. GET  /history/{session_id}     세션 상세
"""
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.auth import get_current_user
from app.models.workspace import WorkspaceSession, WorkspaceItem, WorkspaceHistoryOp
from app.core.tag_reader import read_tags
from app.core.tag_writer import write_tags

from app.core.config_store import get_workspace_path, get_library_path, get_excluded_folders
from app.core.path_guard import safe_path, is_within, first_root_containing

_log = logging.getLogger(__name__)

def _write_fail_reason(file_path: str) -> str:
    """태그 쓰기가 False 를 돌려준 이유를 사람이 읽을 수 있게.

    "쓰기 실패" 한 줄로는 파일이 잠긴 건지 애초에 지원하지 않는 포맷인지
    구분되지 않아, 원인을 찾는 데 오래 걸렸다.
    """
    from pathlib import Path as _P
    from app.core.audio_formats import TAGGABLE_EXTS
    ext = _P(file_path).suffix.lower().lstrip(".")
    if ext not in TAGGABLE_EXTS:
        return f"태그 쓰기 실패: .{ext} 는 태그 저장을 지원하지 않는 형식입니다"
    return "태그 쓰기 실패: 파일을 열 수 없거나 태그 구조가 손상됐습니다"

# 확장자 목록은 app.core.audio_formats 가 단일 출처다 (v0.18.2).
# 여기에 7개짜리 사본이 따로 있어서, 작업폴더로 가져올 때만 .opus·.aiff·.m4b
# 같은 포맷이 "지원하지 않는 형식" 으로 빠졌다 — 라이브러리 목록에는 뜨는데
# 작업폴더에는 안 들어가는 증상의 원인.
from app.core.audio_formats import AUDIO_EXTS

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


# ── 헬퍼 ──────────────────────────────────────────────────

def _get_or_create_session(db: Session, username: Optional[str] = None) -> WorkspaceSession:
    """현재 editing 상태 세션 반환. 없으면 신규 생성."""
    session = db.query(WorkspaceSession).filter(
        WorkspaceSession.status == "editing"
    ).order_by(WorkspaceSession.id.desc()).first()
    if not session:
        session = WorkspaceSession(status="editing", username=username)
        db.add(session)
        db.commit()
        db.refresh(session)
    return session


def _item_to_dict(item: WorkspaceItem) -> dict:
    return {
        "id": item.id,
        "session_id": item.session_id,
        "file_path": item.file_path,
        "filename": Path(item.file_path).name,
        "original_tags": item.original_tags or {},
        "pending_tags": item.pending_tags or {},
        "pending_rename": item.pending_rename,
        "status": item.status,
        "apply_error": item.apply_error,
        "sort_order": item.sort_order,
        "added_at": item.added_at.isoformat() if item.added_at else None,
        "applied_at": item.applied_at.isoformat() if item.applied_at else None,
        "has_changes": bool(item.pending_tags or item.pending_rename),
    }


def _session_to_dict(session: WorkspaceSession, include_items: bool = False) -> dict:
    d = {
        "id": session.id,
        "status": session.status,
        "name": session.name,
        "username": session.username,
        "note": session.note,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "applied_at": session.applied_at.isoformat() if session.applied_at else None,
        "item_count": len(session.items),
        "pending_count": sum(1 for i in session.items if i.pending_tags or i.pending_rename),
    }
    if include_items:
        d["items"] = [_item_to_dict(i) for i in session.items]
    return d


def _validate_library_path(path: str, db: Session) -> Path:
    """라이브러리 마운트 경로 검증 (library_path 하위 또는 scan_folder).

    심볼릭 링크를 따라가지 않은 어휘적 경로를 반환한다 (`app.core.path_guard` 참고).
    """
    from app.models.scan_folder import ScanFolder
    p = safe_path(path)
    if p is None:
        raise HTTPException(status_code=403, detail=f"허용되지 않는 경로입니다: {path}")
    roots = [Path(f.path).resolve() for f in db.query(ScanFolder).all()]
    roots.append(get_library_path(db))
    if first_root_containing(p, roots) is not None:
        return p
    raise HTTPException(status_code=403, detail=f"허용되지 않는 경로입니다: {path}")


def _validate_workspace_path(path: str, db: Session) -> Path:
    """워크스페이스 경로 검증 (workspace_path 하위인지 확인)."""
    workspace_base = get_workspace_path(db)
    p = safe_path(path)
    if p is not None and is_within(p, workspace_base):
        return p
    raise HTTPException(status_code=403, detail=f"허용되지 않는 워크스페이스 경로입니다: {path}")


# ── 세션 관리 ──────────────────────────────────────────────

@router.get("/current-session")
def get_current_session(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """현재 editing 세션 반환 (없으면 자동 생성)."""
    username = getattr(current_user, "username", None)
    session = _get_or_create_session(db, username)
    return _session_to_dict(session, include_items=True)


@router.post("/session/new")
def new_session(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """새 세션 시작. 기존 editing 세션은 discarded 처리."""
    username = getattr(current_user, "username", None)
    # 기존 editing 세션 버리기
    db.query(WorkspaceSession).filter(
        WorkspaceSession.status == "editing"
    ).update({"status": "discarded"})
    db.commit()
    session = WorkspaceSession(status="editing", username=username)
    db.add(session)
    db.commit()
    db.refresh(session)
    return _session_to_dict(session, include_items=True)


@router.patch("/session/{session_id}")
def update_session(
    session_id: int,
    body: dict,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """세션 이름/메모 수정."""
    session = db.get(WorkspaceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    if "name" in body:
        session.name = body["name"]
    if "note" in body:
        session.note = body["note"]
    db.commit()
    return _session_to_dict(session)


@router.post("/session/{session_id}/discard")
def discard_session(
    session_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """세션 폐기 (아이템 삭제 포함)."""
    session = db.get(WorkspaceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    session.status = "discarded"
    db.commit()
    return {"ok": True}


# ── 파일 불러오기 ──────────────────────────────────────────

class LoadFolderRequest(BaseModel):
    folder_path: str
    recursive: bool = False


@router.post("/load-folder")
def load_folder(
    req: LoadFolderRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """라이브러리 폴더의 오디오 파일들을 현재 세션에 추가."""
    username = getattr(current_user, "username", None)
    # 라이브러리 또는 워크스페이스 경로 허용
    try:
        p = _validate_library_path(req.folder_path, db)
    except HTTPException:
        p = _validate_workspace_path(req.folder_path, db)
    if not p.is_dir():
        raise HTTPException(status_code=404, detail="폴더를 찾을 수 없습니다")

    session = _get_or_create_session(db, username)

    # 이미 세션에 있는 파일 경로 수집
    existing_paths = {i.file_path for i in session.items}

    iterator = p.rglob("*") if req.recursive else p.iterdir()
    audio_files = sorted(
        f for f in iterator
        if f.is_file() and f.suffix.lower() in AUDIO_EXTS
    )

    added = 0
    skipped = 0
    max_order = max((i.sort_order for i in session.items), default=-1)

    for audio in audio_files:
        path_str = str(audio)
        if path_str in existing_paths:
            skipped += 1
            continue
        tags = read_tags(path_str)
        max_order += 1
        item = WorkspaceItem(
            session_id=session.id,
            file_path=path_str,
            original_tags=tags,
            sort_order=max_order,
        )
        db.add(item)
        added += 1

    db.commit()
    db.refresh(session)
    return {
        "ok": True,
        "added": added,
        "skipped": skipped,
        "session": _session_to_dict(session, include_items=True),
    }


class LoadFilesRequest(BaseModel):
    file_paths: list[str]


@router.post("/load-files")
def load_files(
    req: LoadFilesRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """개별 파일들을 현재 세션에 추가."""
    username = getattr(current_user, "username", None)
    session = _get_or_create_session(db, username)
    existing_paths = {i.file_path for i in session.items}
    max_order = max((i.sort_order for i in session.items), default=-1)

    added = 0
    skipped = 0
    errors = []

    for path_str in req.file_paths:
        try:
            try:
                p = _validate_library_path(path_str, db)
            except HTTPException:
                p = _validate_workspace_path(path_str, db)
            if not p.is_file():
                errors.append({"path": path_str, "error": "파일이 아닙니다"})
                continue
            if p.suffix.lower() not in AUDIO_EXTS:
                errors.append({"path": path_str, "error": "지원하지 않는 형식"})
                continue
            if path_str in existing_paths:
                skipped += 1
                continue
            tags = read_tags(path_str)
            max_order += 1
            db.add(WorkspaceItem(
                session_id=session.id,
                file_path=path_str,
                original_tags=tags,
                sort_order=max_order,
            ))
            added += 1
        except HTTPException as e:
            errors.append({"path": path_str, "error": e.detail})

    db.commit()
    db.refresh(session)
    return {
        "ok": True,
        "added": added,
        "skipped": skipped,
        "errors": errors,
        "session": _session_to_dict(session, include_items=True),
    }


# ── 아이템 관리 ────────────────────────────────────────────

@router.get("/items")
def get_items(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """현재 세션의 아이템 목록."""
    session = db.query(WorkspaceSession).filter(
        WorkspaceSession.status == "editing"
    ).order_by(WorkspaceSession.id.desc()).first()
    if not session:
        return {"items": [], "session_id": None}
    return {
        "session_id": session.id,
        "items": [_item_to_dict(i) for i in session.items],
    }


@router.delete("/items/{item_id}")
def remove_item(
    item_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """아이템을 세션에서 제거."""
    item = db.get(WorkspaceItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="아이템을 찾을 수 없습니다")
    db.delete(item)
    db.commit()
    return {"ok": True}


@router.delete("/items")
def clear_items(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """현재 세션의 모든 아이템 제거 (세션 유지)."""
    session = db.query(WorkspaceSession).filter(
        WorkspaceSession.status == "editing"
    ).order_by(WorkspaceSession.id.desc()).first()
    if session:
        db.query(WorkspaceItem).filter(WorkspaceItem.session_id == session.id).delete()
        db.commit()
    return {"ok": True}


# ── 스테이징 ────────────────────────────────────────────────

class StageTagsRequest(BaseModel):
    tags: dict


class BatchStageTagsItem(BaseModel):
    item_id: int
    tags: dict


class BatchStageTagsRequest(BaseModel):
    updates: list[BatchStageTagsItem]


@router.put("/items/batch-stage-tags")
def batch_stage_tags(
    req: BatchStageTagsRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """여러 아이템의 태그를 단일 트랜잭션으로 한 번에 스테이징."""
    if not req.updates:
        return {"ok": True, "count": 0}

    item_ids = [u.item_id for u in req.updates]
    items_map = {
        i.id: i
        for i in db.query(WorkspaceItem).filter(WorkspaceItem.id.in_(item_ids)).all()
    }

    updated_ids = []
    session_id = None
    for u in req.updates:
        item = items_map.get(u.item_id)
        if not item or not u.tags:
            continue
        merged = dict(item.pending_tags or {})
        merged.update(u.tags)
        item.pending_tags = merged
        session_id = item.session_id
        updated_ids.append(u.item_id)

    if session_id and updated_ids:
        db.add(WorkspaceHistoryOp(
            session_id=session_id,
            file_path="(batch)",
            op_type="tag_edit",
            op_detail={"item_ids": updated_ids, "count": len(updated_ids)},
        ))

    db.commit()

    # 갱신된 아이템 목록 반환
    updated_items = [_item_to_dict(items_map[i]) for i in updated_ids if i in items_map]
    return {"ok": True, "count": len(updated_ids), "items": updated_items}


@router.put("/items/{item_id}/stage-tags")
def stage_tags(
    item_id: int,
    req: StageTagsRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """태그 변경을 임시 저장 (파일 미반영)."""
    item = db.get(WorkspaceItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="아이템을 찾을 수 없습니다")

    # 기존 pending_tags에 병합
    merged = dict(item.pending_tags or {})
    merged.update(req.tags)
    item.pending_tags = merged

    # 히스토리 기록
    db.add(WorkspaceHistoryOp(
        session_id=item.session_id,
        file_path=item.file_path,
        op_type="tag_edit",
        op_detail={"tags": req.tags},
    ))
    db.commit()
    return _item_to_dict(item)


class StageRenameRequest(BaseModel):
    new_name: str


@router.put("/items/{item_id}/stage-rename")
def stage_rename(
    item_id: int,
    req: StageRenameRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """파일명 변경을 임시 저장 (파일 미반영)."""
    item = db.get(WorkspaceItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="아이템을 찾을 수 없습니다")

    item.pending_rename = req.new_name
    db.add(WorkspaceHistoryOp(
        session_id=item.session_id,
        file_path=item.file_path,
        op_type="rename",
        op_detail={"old_name": Path(item.file_path).name, "new_name": req.new_name},
    ))
    db.commit()
    return _item_to_dict(item)


@router.delete("/items/{item_id}/stage-tags")
def unstage_tags(
    item_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """스테이징된 태그 변경 취소 (원본으로 되돌리기)."""
    item = db.get(WorkspaceItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="아이템을 찾을 수 없습니다")
    item.pending_tags = None
    item.pending_rename = None
    db.commit()
    return _item_to_dict(item)


@router.get("/items/{item_id}/diff")
def get_item_diff(
    item_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """original_tags vs pending_tags 비교."""
    item = db.get(WorkspaceItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="아이템을 찾을 수 없습니다")

    original = item.original_tags or {}
    pending = item.pending_tags or {}
    all_keys = set(original) | set(pending)

    diff = {}
    for k in all_keys:
        ov = original.get(k)
        pv = pending.get(k)
        if ov != pv:
            diff[k] = {"before": ov, "after": pv}

    return {
        "item_id": item_id,
        "file_path": item.file_path,
        "diff": diff,
        "pending_rename": item.pending_rename,
        "original_name": Path(item.file_path).name,
    }


# ── 적용 (Apply) ───────────────────────────────────────────

def _apply_item(item: WorkspaceItem, db: Session) -> dict:
    """단일 아이템의 스테이징 변경을 실제 파일에 반영."""
    errors = []
    applied_ops = []

    # 1. 태그 쓰기
    if item.pending_tags:
        try:
            # write_tags 는 실패해도 예외를 던지지 않고 False 를 돌려준다.
            # 반환값을 보지 않아서, 저장되지 않은 파일도 "적용 완료" 로 보고됐다.
            if write_tags(item.file_path, item.pending_tags):
                applied_ops.append("tag_write")
            else:
                errors.append(_write_fail_reason(item.file_path))
        except Exception as e:
            errors.append(f"태그 쓰기 실패: {e}")

    # 2. 파일명 변경
    if item.pending_rename and not errors:
        try:
            old_path = Path(item.file_path)
            new_path = old_path.parent / item.pending_rename
            if new_path.exists() and new_path != old_path:
                errors.append(f"파일명 충돌: {item.pending_rename}")
            else:
                old_path.rename(new_path)
                item.file_path = str(new_path)
                applied_ops.append("rename")
        except Exception as e:
            errors.append(f"파일명 변경 실패: {e}")

    if errors:
        item.status = "error"
        item.apply_error = "; ".join(errors)
    else:
        item.status = "applied"
        item.apply_error = None
        item.pending_tags = None
        item.pending_rename = None
        item.applied_at = datetime.now(timezone.utc)

    # 히스토리 기록
    db.add(WorkspaceHistoryOp(
        session_id=item.session_id,
        file_path=item.file_path,
        op_type="apply",
        op_detail={"ops": applied_ops, "errors": errors},
    ))
    return {"ok": not errors, "errors": errors, "ops": applied_ops}


@router.post("/items/{item_id}/apply")
def apply_item(
    item_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """단일 파일만 즉시 적용."""
    item = db.get(WorkspaceItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="아이템을 찾을 수 없습니다")
    result = _apply_item(item, db)
    db.commit()
    return {**result, "item": _item_to_dict(item)}


def _write_file_ops(item_id: int, file_path: str, pending_tags: dict | None, pending_rename: str | None) -> tuple:
    """파일 I/O만 처리 (DB 미접근, 스레드 안전). (item_id, errors, new_path, ops) 반환."""
    errors = []
    applied_ops = []
    new_path = file_path

    if pending_tags:
        try:
            if write_tags(file_path, pending_tags):
                applied_ops.append("tag_write")
            else:
                errors.append(_write_fail_reason(file_path))
        except Exception as e:
            errors.append(f"태그 쓰기 실패: {e}")

    if pending_rename and not errors:
        try:
            old_p = Path(file_path)
            new_p = old_p.parent / pending_rename
            if new_p.exists() and new_p != old_p:
                errors.append(f"파일명 충돌: {pending_rename}")
            else:
                old_p.rename(new_p)
                new_path = str(new_p)
                applied_ops.append("rename")
        except Exception as e:
            errors.append(f"파일명 변경 실패: {e}")

    return item_id, errors, new_path, applied_ops


@router.post("/session/{session_id}/apply")
def apply_session(
    session_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """세션의 모든 스테이징 변경을 실제 파일에 일괄 반영 (파일 I/O 병렬 처리)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    session = db.get(WorkspaceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")

    pending_items = [
        i for i in session.items
        if i.status == "pending" and (i.pending_tags or i.pending_rename)
    ]

    if not pending_items:
        return {"ok": True, "applied": 0, "errors": 0, "message": "변경 사항이 없습니다"}

    # ── 1단계: 파일 I/O 병렬 처리 ──────────────────────────
    workers = min(8, len(pending_items))
    file_results: dict[int, tuple] = {}  # item_id → (errors, new_path, ops)

    with ThreadPoolExecutor(max_workers=workers) as exe:
        futures = {
            exe.submit(
                _write_file_ops,
                item.id,
                item.file_path,
                dict(item.pending_tags) if item.pending_tags else None,
                item.pending_rename,
            ): item.id
            for item in pending_items
        }
        for fut in as_completed(futures):
            try:
                item_id, errors, new_path, ops = fut.result()
            except Exception as e:
                item_id = futures[fut]
                errors, new_path, ops = [f"예상치 못한 오류: {e}"], "", []
            file_results[item_id] = (errors, new_path, ops)

    # ── 2단계: DB 업데이트 (메인 스레드, 단일 트랜잭션) ──────
    now = datetime.now(timezone.utc)
    applied_count = 0
    error_count = 0
    results = []

    for item in pending_items:
        errors, new_path, ops = file_results.get(item.id, (["결과 없음"], item.file_path, []))

        if errors:
            item.status = "error"
            item.apply_error = "; ".join(errors)
            error_count += 1
        else:
            item.status = "applied"
            item.apply_error = None
            item.pending_tags = None
            item.pending_rename = None
            item.applied_at = now
            if new_path and new_path != item.file_path:
                item.file_path = new_path
            applied_count += 1

        db.add(WorkspaceHistoryOp(
            session_id=item.session_id,
            file_path=item.file_path,
            op_type="apply",
            op_detail={"ops": ops, "errors": errors},
        ))
        results.append({"path": item.file_path, "ok": not errors, "errors": errors, "ops": ops})

    # 모두 적용 완료 시 세션 상태 업데이트
    all_done = all(i.status in ("applied", "error", "skipped") for i in session.items)
    if all_done and error_count == 0:
        session.status = "applied"
        session.applied_at = now

    db.commit()
    return {
        "ok": error_count == 0,
        "applied": applied_count,
        "errors": error_count,
        "results": results,
        "session_status": session.status,
    }


# ── 히스토리 ────────────────────────────────────────────────

@router.get("/history")
def get_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """완료된 세션 히스토리 목록 (editing 제외)."""
    q = db.query(WorkspaceSession).filter(
        WorkspaceSession.status != "editing"
    ).order_by(WorkspaceSession.id.desc())

    total = q.count()
    sessions = q.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "sessions": [_session_to_dict(s) for s in sessions],
    }


@router.get("/history/{session_id}")
def get_history_detail(
    session_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """히스토리 세션 상세 (아이템 + 작업 로그)."""
    session = db.get(WorkspaceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")

    ops = db.query(WorkspaceHistoryOp).filter(
        WorkspaceHistoryOp.session_id == session_id
    ).order_by(WorkspaceHistoryOp.created_at).all()

    return {
        **_session_to_dict(session, include_items=True),
        "ops": [
            {
                "id": op.id,
                "file_path": op.file_path,
                "filename": Path(op.file_path).name,
                "op_type": op.op_type,
                "op_detail": op.op_detail,
                "created_at": op.created_at.isoformat() if op.created_at else None,
            }
            for op in ops
        ],
    }


@router.delete("/history/{session_id}")
def delete_history(
    session_id: int,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """히스토리 세션 삭제 (아이템, 로그 포함)."""
    session = db.get(WorkspaceSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    if session.status == "editing":
        raise HTTPException(status_code=400, detail="현재 편집 중인 세션은 삭제할 수 없습니다")
    db.delete(session)
    db.commit()
    return {"ok": True}


# ── 라이브러리 탐색 (피커용) ──────────────────────────────────

@router.get("/workspace/roots")
def workspace_roots(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """워크스페이스 루트 폴더 (피커용)."""
    p = get_workspace_path(db)
    if not p.is_dir():
        return {"roots": [], "configured": False}
    return {
        "roots": [{
            "name": p.name or "workspace",
            "path": str(p),
            "has_children": any(True for x in p.iterdir() if x.is_dir()),
        }],
        "configured": True,
    }


@router.get("/workspace/children")
def workspace_children(
    path: str = Query(...),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """워크스페이스 폴더의 하위 폴더 목록.

    /browse/children · /browse/dest-children 과 같은 "하위 디렉터리 배열" 형태로
    맞춘다. 예전에는 {path, folders, files} 객체였는데 호출부는 folders 만 썼다.

    has_audio 는 더 이상 내려주지 않는다. 자식마다 rglob("*") 로 전체 트리를
    훑어야 해서 NAS 에서 특히 느렸고, 쓰는 곳도 없었다
    (/browse/children 은 같은 이유로 이미 제거된 상태였다).
    """
    p = _validate_workspace_path(path, db)
    if not p.is_dir():
        raise HTTPException(status_code=404, detail="폴더를 찾을 수 없습니다")

    excluded = get_excluded_folders(db)
    children = []
    try:
        for item in sorted(p.iterdir(), key=lambda x: x.name.lower()):
            if not item.is_dir() or item.name.startswith(".") or item.name in excluded:
                continue
            try:
                has_children = any(
                    x.is_dir() and not x.name.startswith(".") and x.name not in excluded
                    for x in item.iterdir()
                )
            except PermissionError:
                has_children = False
            children.append({
                "name": item.name,
                "path": str(item),
                "type": "folder",
                "has_children": has_children,
            })
    except PermissionError:
        pass

    return children


@router.get("/library/roots")
def library_roots(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """라이브러리 루트 폴더. 현재 설정된 라이브러리 경로 하나만 반환한다.

    예전에는 `scan_folders` 테이블의 모든 행도 함께 반환했다. 그런데 그 테이블은
    앱 시작 시 lifespan 이 "현재 라이브러리 경로"를 등록할 때만 쓰이고,
    경로가 바뀌어도 **이전 행을 지우지 않는다**. 게다가 이 테이블을 관리하는
    scan 라우터는 main.py 에 등록돼 있지 않아 사용자가 정리할 방법도 없다.

    그 결과 라이브러리 경로를 한 번이라도 바꾼 설치에서는 사이드바에
    쓰지 않는 예전 경로가 루트로 함께 떠 있었다(예: "music" + "Library").
    """
    p = get_library_path(db)
    if not p.is_dir():
        return {"roots": []}
    return {
        "roots": [{
            "name": p.name or "music",
            "path": str(p),
            "has_children": any(True for x in p.iterdir() if x.is_dir()),
        }],
    }


@router.get("/library/children")
def library_children(
    path: str = Query(...),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """라이브러리 폴더의 하위 폴더 목록.

    /browse/children · /browse/dest-children 과 같은 "하위 디렉터리 배열" 형태로
    맞춘다. 예전에는 {path, folders, files} 객체였는데 호출부는 folders 만 썼다.

    has_audio 는 더 이상 내려주지 않는다. 자식마다 rglob("*") 로 전체 트리를
    훑어야 해서 NAS 에서 특히 느렸고, 쓰는 곳도 없었다
    (/browse/children 은 같은 이유로 이미 제거된 상태였다).
    """
    p = _validate_library_path(path, db)
    if not p.is_dir():
        raise HTTPException(status_code=404, detail="폴더를 찾을 수 없습니다")

    excluded = get_excluded_folders(db)
    children = []
    try:
        for item in sorted(p.iterdir(), key=lambda x: x.name.lower()):
            if not item.is_dir() or item.name.startswith(".") or item.name in excluded:
                continue
            try:
                has_children = any(
                    x.is_dir() and not x.name.startswith(".") and x.name not in excluded
                    for x in item.iterdir()
                )
            except PermissionError:
                has_children = False
            children.append({
                "name": item.name,
                "path": str(item),
                "type": "folder",
                "has_children": has_children,
            })
    except PermissionError:
        pass

    return children
