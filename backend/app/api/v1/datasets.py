"""快捷测试图库浏览与缩略图缓存接口."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.services.dataset_library import (
    get_or_create_thumbnail,
    list_dataset_collections,
    list_dataset_images,
)

router = APIRouter()


@router.get("/datasets", summary="获取本地快捷测试数据集分组概览")
def get_datasets() -> list[dict]:
    return list_dataset_collections()


@router.get("/datasets/{dataset_id}/images", summary="分页浏览指定测试数据集中的图片")
def get_dataset_images(
    dataset_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    keyword: str | None = Query(None),
) -> dict:
    try:
        return list_dataset_images(dataset_id, page=page, page_size=page_size, keyword=keyword)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/thumb/{filename}", summary="获取测试集图片轻量化缓存缩略图")
def get_dataset_thumbnail(dataset_id: str, filename: str) -> FileResponse:
    try:
        thumb_path = get_or_create_thumbnail(dataset_id, filename)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileResponse(
        path=thumb_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )
