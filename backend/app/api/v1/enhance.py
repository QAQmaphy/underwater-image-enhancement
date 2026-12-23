"""单图增强与多算法横向对比接口."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.schemas import CompareEnhanceResponse, SingleEnhanceResponse
from app.services.dataset_library import resolve_dataset_image
from app.services.image_service import (
    decode_image_bytes,
    load_image_file,
    run_compare_enhancement,
    run_single_enhancement,
)
from app.services.samples import get_sample_paths

router = APIRouter()


def _parse_json_dict(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"params JSON 格式错误: {exc}") from exc


async def _resolve_input_and_gt(
    file: UploadFile | None,
    gt_file: UploadFile | None,
    sample_id: str | None,
    dataset_id: str | None,
    dataset_filename: str | None,
    use_sample_gt: bool,
):
    gt_bgr = None
    if file is not None and file.filename:
        raw_bytes = await file.read()
        img_bgr = decode_image_bytes(raw_bytes)
        filename = file.filename
    elif dataset_id and dataset_filename:
        try:
            ds_path, ds_gt_path, filename = resolve_dataset_image(dataset_id, dataset_filename)
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        img_bgr = load_image_file(ds_path)
        if use_sample_gt and ds_gt_path is not None:
            gt_bgr = load_image_file(ds_gt_path)
    elif sample_id:
        try:
            sample_path, sample_gt_path, filename = get_sample_paths(sample_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        img_bgr = load_image_file(sample_path)
        if use_sample_gt and sample_gt_path is not None:
            gt_bgr = load_image_file(sample_gt_path)
    else:
        raise HTTPException(status_code=400, detail="请上传水下图片、选择内置样例或从快捷测试库选图")

    if gt_file is not None and gt_file.filename:
        gt_bgr = decode_image_bytes(await gt_file.read())

    return img_bgr, filename, gt_bgr


@router.post("/enhance/single", response_model=SingleEnhanceResponse, summary="单张水下图像增强")
async def enhance_single(
    algorithm_code: str = Form("ancuti_fusion"),
    params: str = Form("{}"),
    alpha: float = Form(1.0),
    sample_id: str | None = Form(None),
    dataset_id: str | None = Form(None),
    dataset_filename: str | None = Form(None),
    use_sample_gt: bool = Form(True),
    save_history: bool = Form(True),
    file: UploadFile | None = File(None),
    gt_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> SingleEnhanceResponse:
    parsed_params = _parse_json_dict(params)
    try:
        img_bgr, filename, gt_bgr = await _resolve_input_and_gt(
            file=file,
            gt_file=gt_file,
            sample_id=sample_id,
            dataset_id=dataset_id,
            dataset_filename=dataset_filename,
            use_sample_gt=use_sample_gt,
        )
        return run_single_enhancement(
            db=db,
            image_bgr=img_bgr,
            filename=filename,
            algorithm_code=algorithm_code,
            params=parsed_params,
            alpha=alpha,
            gt_bgr=gt_bgr,
            save_history=save_history,
        )
    except HTTPException:
        raise
    except (KeyError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/enhance/compare", response_model=CompareEnhanceResponse, summary="多算法横向对比")
async def enhance_compare(
    algorithms: str = Form('["ancuti_fusion","clahe_wb","msrcr","udcp"]'),
    alpha: float = Form(1.0),
    sample_id: str | None = Form(None),
    dataset_id: str | None = Form(None),
    dataset_filename: str | None = Form(None),
    use_sample_gt: bool = Form(True),
    file: UploadFile | None = File(None),
    gt_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> CompareEnhanceResponse:
    try:
        algo_list = json.loads(algorithms)
        if not isinstance(algo_list, list):
            raise ValueError("algorithms 必须是数组")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"algorithms 参数格式错误: {exc}") from exc

    try:
        img_bgr, filename, gt_bgr = await _resolve_input_and_gt(
            file=file,
            gt_file=gt_file,
            sample_id=sample_id,
            dataset_id=dataset_id,
            dataset_filename=dataset_filename,
            use_sample_gt=use_sample_gt,
        )
        return run_compare_enhancement(
            db=db,
            image_bgr=img_bgr,
            filename=filename,
            algorithm_codes=[str(c) for c in algo_list],
            alpha=alpha,
            gt_bgr=gt_bgr,
        )
    except HTTPException:
        raise
    except (KeyError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
