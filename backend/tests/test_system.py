"""后端算法、指标与全流程 API 自动化测试."""

from __future__ import annotations

import io
import json
import zipfile

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.engines.dl_plugins.base_dl import DeepLearningEnhancerBase
from app.engines.registry import registry
from app.main import app
from app.metrics.quality import compute_rgb_histogram, compute_uciqe, compute_uiqm_components
from app.services.samples import ensure_sample_assets, get_sample_paths


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _make_png_bytes(bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", bgr)
    assert ok
    return buf.tobytes()


def test_all_traditional_algorithms_improve_sample():
    ensure_sample_assets()
    raw_path, gt_path, _ = get_sample_paths("reef_blue_cast")
    raw_img = cv2.imread(str(raw_path))
    gt_img = cv2.imread(str(gt_path))
    assert raw_img is not None and gt_img is not None

    raw_hist = compute_rgb_histogram(raw_img)
    raw_uiqm = compute_uiqm_components(raw_img)["uiqm"]
    raw_uciqe = compute_uciqe(raw_img)

    for code in ("ancuti_fusion", "clahe_wb", "msrcr", "udcp"):
        enhancer = registry.get(code)
        out = enhancer.enhance(raw_img)
        assert out.shape == raw_img.shape
        assert out.dtype == np.uint8

        out_hist = compute_rgb_histogram(out)
        out_uiqm = compute_uiqm_components(out)["uiqm"]
        out_uciqe = compute_uciqe(out)
        # Red channel should recover meaningfully compared to heavily attenuated deep-blue input
        assert out_hist["mean_r"] > raw_hist["mean_r"], f"{code} failed to recover red channel"
        assert np.isfinite(out_uiqm) and np.isfinite(out_uciqe)
        assert out_uciqe >= raw_uciqe * 0.85 or out_uiqm >= raw_uiqm


def test_dl_plugin_base_preprocess_postprocess_roundtrip():
    img = np.random.randint(0, 255, size=(123, 177, 3), dtype=np.uint8)
    tensor, hw = DeepLearningEnhancerBase.preprocess_bgr_to_nchw(img, pad_multiple=16)
    assert tensor.shape[0] == 1 and tensor.shape[1] == 3
    assert tensor.shape[2] % 16 == 0 and tensor.shape[3] % 16 == 0
    restored = DeepLearningEnhancerBase.postprocess_nchw_to_bgr(tensor, hw)
    assert restored.shape == img.shape
    assert np.allclose(restored, img, atol=1)


def test_algorithms_samples_and_system_status(client: TestClient):
    resp = client.get("/api/v1/algorithms")
    assert resp.status_code == 200
    algos = resp.json()
    codes = [a["code"] for a in algos]
    assert {"ancuti_fusion", "clahe_wb", "msrcr", "udcp", "dl_reserved_slot"}.issubset(set(codes))

    s_resp = client.get("/api/v1/samples")
    assert s_resp.status_code == 200
    assert len(s_resp.json()["images"]) == 4
    assert s_resp.json()["video"] is not None

    st_resp = client.get("/api/v1/system/status")
    assert st_resp.status_code == 200
    assert st_resp.json()["traditional_algorithm_count"] == 4


def test_single_and_compare_and_history_flow(client: TestClient):
    # 1. Single enhancement using built-in sample with GT
    r_single = client.post(
        "/api/v1/enhance/single",
        data={
            "algorithm_code": "ancuti_fusion",
            "params": json.dumps({"red_comp": 1.0, "gamma": 1.1}),
            "alpha": "0.95",
            "sample_id": "reef_blue_cast",
            "use_sample_gt": "true",
        },
    )
    assert r_single.status_code == 200, r_single.text
    body = r_single.json()
    assert body["item"]["metrics"]["psnr"] is not None
    assert body["item"]["metrics"]["ssim"] is not None
    task_id = body["task_id"]

    # 2. Multi-algorithm compare
    r_cmp = client.post(
        "/api/v1/enhance/compare",
        data={
            "algorithms": json.dumps(["ancuti_fusion", "clahe_wb", "msrcr", "udcp"]),
            "sample_id": "coastal_green_kelp",
            "use_sample_gt": "true",
        },
    )
    assert r_cmp.status_code == 200, r_cmp.text
    cmp_body = r_cmp.json()
    assert len(cmp_body["items"]) == 4

    # 3. History list, detail, CSV export, and delete
    r_hist = client.get("/api/v1/history")
    assert r_hist.status_code == 200
    assert r_hist.json()["total"] >= 2

    r_csv = client.get("/api/v1/history/export")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.headers["content-type"]

    r_del = client.delete(f"/api/v1/history/{task_id}")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] is True


def test_batch_and_video_pipelines(client: TestClient):
    raw_path, _, _ = get_sample_paths("hazy_seabed_rocks")
    img = cv2.imread(str(raw_path))
    png_bytes = _make_png_bytes(cv2.resize(img, (240, 160)))

    # Batch task with 2 uploaded images
    r_batch = client.post(
        "/api/v1/batch/create",
        data={"algorithm_code": "clahe_wb", "alpha": "1.0"},
        files=[
            ("files", ("img1.png", png_bytes, "image/png")),
            ("files", ("img2.png", png_bytes, "image/png")),
        ],
    )
    assert r_batch.status_code == 200, r_batch.text
    batch_id = r_batch.json()["task_id"]

    r_status = client.get(f"/api/v1/tasks/{batch_id}")
    assert r_status.status_code == 200
    assert r_status.json()["status"] == "completed"
    assert r_status.json()["completed_count"] == 2

    r_zip = client.get(f"/api/v1/batch/{batch_id}/download")
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
        names = zf.namelist()
        assert "metrics_report.csv" in names
        assert len([n for n in names if n.startswith("enhanced/")]) == 2

    # Video task using built-in 3s sample video
    r_vid = client.post(
        "/api/v1/video/create",
        data={
            "algorithm_code": "clahe_wb",
            "video_mode": "split",
            "use_sample_video": "true",
        },
    )
    assert r_vid.status_code == 200, r_vid.text
    vid_id = r_vid.json()["task_id"]

    r_vid_st = client.get(f"/api/v1/tasks/{vid_id}")
    assert r_vid_st.status_code == 200
    assert r_vid_st.json()["status"] == "completed"
    assert r_vid_st.json()["output_media_url"] is not None


def test_quick_dataset_library_endpoints(client: TestClient):
    r_ds = client.get("/api/v1/datasets")
    assert r_ds.status_code == 200
    collections = r_ds.json()
    non_empty = [c for c in collections if c["count"] > 0]
    if not non_empty:
        return

    ds_id = non_empty[0]["id"]
    r_imgs = client.get(f"/api/v1/datasets/{ds_id}/images", params={"page": 1, "page_size": 6})
    assert r_imgs.status_code == 200
    items = r_imgs.json()["items"]
    assert len(items) > 0

    first = items[0]
    r_thumb = client.get(first["thumb_url"])
    assert r_thumb.status_code == 200
    assert r_thumb.headers["content-type"].startswith("image/jpeg")

    # Single enhance directly from dataset library (auto GT if available)
    r_single = client.post(
        "/api/v1/enhance/single",
        data={
            "algorithm_code": "clahe_wb",
            "dataset_id": ds_id,
            "dataset_filename": first["filename"],
            "save_history": "false",
        },
    )
    assert r_single.status_code == 200, r_single.text
    if first["has_gt"]:
        assert r_single.json()["item"]["metrics"]["psnr"] is not None

    # Batch create directly from dataset items without uploading files
    picked = [{"dataset_id": ds_id, "filename": it["filename"]} for it in items[:2]]
    r_batch = client.post(
        "/api/v1/batch/create",
        data={
            "algorithm_code": "clahe_wb",
            "dataset_items": json.dumps(picked),
        },
    )
    assert r_batch.status_code == 200, r_batch.text
    tid = r_batch.json()["task_id"]
    r_st = client.get(f"/api/v1/tasks/{tid}")
    assert r_st.status_code == 200
    assert r_st.json()["status"] == "completed"
    assert r_st.json()["completed_count"] == len(picked)
    client.delete(f"/api/v1/history/{tid}")

