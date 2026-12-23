"""在真实水下测试集（UIEB_T90、U45、UIEB_C60）上批量评测 4 种传统算法并生成报告表格."""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.engines.registry import registry
from app.metrics.quality import compute_reference_metrics, compute_uciqe, compute_uiqm_components


ALGO_CODES = ["ancuti_fusion", "clahe_wb", "msrcr", "udcp"]


def eval_dataset(name: str, raw_dir: Path, gt_dir: Path | None = None) -> list[dict]:
    files = sorted(p for p in raw_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    if not files:
        return []

    raw_uiqms, raw_uciqes = [], []
    per_algo = {
        code: {"uiqm": [], "uciqe": [], "psnr": [], "ssim": [], "ms": []} for code in ALGO_CODES
    }

    for f in files:
        raw = cv2.imread(str(f), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        # Cap long side at 800px for consistent fair speed comparison
        h, w = raw.shape[:2]
        if max(h, w) > 800:
            scale = 800.0 / max(h, w)
            raw = cv2.resize(raw, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

        gt = None
        if gt_dir is not None and (gt_dir / f.name).exists():
            gt = cv2.imread(str(gt_dir / f.name), cv2.IMREAD_COLOR)
            if gt is not None and gt.shape[:2] != raw.shape[:2]:
                gt = cv2.resize(gt, (raw.shape[1], raw.shape[0]), interpolation=cv2.INTER_AREA)

        raw_uiqms.append(compute_uiqm_components(raw)["uiqm"])
        raw_uciqes.append(compute_uciqe(raw))

        for code in ALGO_CODES:
            enhancer = registry.get(code)
            t0 = time.perf_counter()
            out = enhancer.enhance(raw)
            ms = (time.perf_counter() - t0) * 1000.0

            per_algo[code]["uiqm"].append(compute_uiqm_components(out)["uiqm"])
            per_algo[code]["uciqe"].append(compute_uciqe(out))
            per_algo[code]["ms"].append(ms)
            if gt is not None:
                ref = compute_reference_metrics(out, gt)
                per_algo[code]["psnr"].append(ref["psnr"])
                per_algo[code]["ssim"].append(ref["ssim"])

    rows = [
        {
            "dataset": name,
            "count": len(raw_uiqms),
            "method": "原始输入 (Raw)",
            "uiqm": round(float(np.mean(raw_uiqms)), 4),
            "uciqe": round(float(np.mean(raw_uciqes)), 4),
            "psnr": None,
            "ssim": None,
            "avg_ms": 0.0,
        }
    ]
    for code in ALGO_CODES:
        d = per_algo[code]
        rows.append(
            {
                "dataset": name,
                "count": len(d["uiqm"]),
                "method": registry.get(code).info.name,
                "uiqm": round(float(np.mean(d["uiqm"])), 4),
                "uciqe": round(float(np.mean(d["uciqe"])), 4),
                "psnr": round(float(np.mean(d["psnr"])), 2) if d["psnr"] else None,
                "ssim": round(float(np.mean(d["ssim"])), 4) if d["ssim"] else None,
                "avg_ms": round(float(np.mean(d["ms"])), 1),
            }
        )
    return rows


def main() -> None:
    all_rows: list[dict] = []
    suites = [
        ("UIEB-T90 (有参考90对)", ROOT / "datasets/UIEB_T90/raw", ROOT / "datasets/UIEB_T90/gt"),
        ("U45 (真实无参考45张)", ROOT / "datasets/U45/all", None),
        ("UIEB-C60 (挑战无参考60张)", ROOT / "datasets/UIEB_C60", None),
    ]
    for title, raw_dir, gt_dir in suites:
        if raw_dir.exists():
            print(f"Evaluating {title}...", flush=True)
            all_rows.extend(eval_dataset(title, raw_dir, gt_dir))

    csv_path = ROOT / "docs/benchmark_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fp:
        writer = csv.DictWriter(
            fp, fieldnames=["dataset", "count", "method", "uiqm", "uciqe", "psnr", "ssim", "avg_ms"]
        )
        writer.writeheader()
        writer.writerows(all_rows)

    md_lines = [
        "# 真实水下测试集定量对比实验结果",
        "",
        "以下数据基于本系统内置 4 种传统算法在公开学术测试集 **UIEB-T90（90 对有参考）**、**U45（45 张真实无参考）** 和 **UIEB-C60（60 张高难度无参考）** 上的实测均值（图像长边统一不超过 800 px，纯 CPU 推理）：",
        "",
        "| 数据集 | 样本数 | 算法 | UIQM ↑ | UCIQE ↑ | PSNR (dB) ↑ | SSIM ↑ | 平均耗时 (ms) ↓ |",
        "| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in all_rows:
        psnr_s = f"{r['psnr']:.2f}" if r["psnr"] is not None else "-"
        ssim_s = f"{r['ssim']:.4f}" if r["ssim"] is not None else "-"
        ms_s = f"{r['avg_ms']:.1f}" if r["avg_ms"] > 0 else "-"
        md_lines.append(
            f"| {r['dataset']} | {r['count']} | {r['method']} | {r['uiqm']:.4f} | {r['uciqe']:.4f} | {psnr_s} | {ssim_s} | {ms_s} |"
        )

    md_path = ROOT / "docs/benchmark_results.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print("\n".join(md_lines))


if __name__ == "__main__":
    main()
