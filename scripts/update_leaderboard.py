#!/usr/bin/env python3
"""
Build or update GitHub Pages leaderboard data (`docs/data/leaderboard.json` and
`docs/data/samples.json`) from benchmark datasets and `results/` evaluation outputs.

Usage:
  python3 scripts/update_leaderboard.py
"""

import json
import os
import random
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
from evaluate_benchmark import evaluate, score_item  # noqa: E402

BENCH_PATH = os.path.join(ROOT_DIR, "benchmark", "virtuareal_bench_full.jsonl")
MEMBERS_PATH = os.path.join(ROOT_DIR, "data", "virtuareal_members.json")
RESULTS_DIR = os.path.join(ROOT_DIR, "results")
META_PATH = os.path.join(RESULTS_DIR, "models_meta.json")
DOCS_DATA_DIR = os.path.join(ROOT_DIR, "docs", "data")
DOCS_SAMPLES_IMG_DIR = os.path.join(ROOT_DIR, "docs", "assets", "samples")


DIMENSION_META = {
    "affiliation_generation": {
        "label_zh": "所属分支与期数",
        "label_en": "Affiliation & Generation",
        "modality": "text",
    },
    "appearance_visual": {
        "label_zh": "视觉外观文本描述",
        "label_en": "Visual Appearance (Text)",
        "modality": "text",
    },
    "identity_lore": {
        "label_zh": "人设背景与世界观",
        "label_en": "Identity & Lore",
        "modality": "text",
    },
    "name_mapping": {
        "label_zh": "中英文艺名对应",
        "label_en": "Bilingual Name Mapping",
        "modality": "text",
    },
    "profile_attributes": {
        "label_zh": "档案属性与标语",
        "label_en": "Profile Attributes",
        "modality": "text",
    },
    "creator_community": {
        "label_zh": "画师与粉丝文化",
        "label_en": "Creator & Community",
        "modality": "text",
    },
    "cross_member_reasoning": {
        "label_zh": "跨成员对比与企划史",
        "label_en": "Cross-Member Reasoning",
        "modality": "text",
    },
    "mm_tachie_to_member": {
        "label_zh": "立绘辨识成员",
        "label_en": "Standing Art → Member",
        "modality": "multimodal",
    },
    "mm_tachie_to_affiliation": {
        "label_zh": "立绘判断所属期数",
        "label_en": "Standing Art → Affiliation",
        "modality": "multimodal",
    },
    "mm_name_to_grid": {
        "label_zh": "四宫格立绘寻人",
        "label_en": "Name → 2×2 Art Grid",
        "modality": "multimodal",
    },
}


def load_jsonl(path):
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))
    return items


def ensure_random_baseline(bench_items):
    preds_path = os.path.join(RESULTS_DIR, "random_baseline_preds.jsonl")
    report_path = os.path.join(RESULTS_DIR, "random_baseline_report.json")
    rng = random.Random(42)
    recs = []
    preds_by_id = {}
    for item in bench_items:
        pred = rng.choice(["A", "B", "C", "D"]) if item["question_type"] == "multiple_choice" else ""
        preds_by_id[item["id"]] = pred
        recs.append({
            "id": item["id"],
            "modality": item.get("modality", "text"),
            "question_type": item["question_type"],
            "dimension": item["dimension"],
            "prediction": pred,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "error": None,
        })
    with open(preds_path, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report = evaluate(bench_items, preds_by_id)
    report["run_metadata"] = {
        "model": "baseline/random-seed-42",
        "benchmark": "benchmark/virtuareal_bench_full.jsonl",
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
        "api_errors": 0,
        "elapsed_seconds": 0.0,
    }
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


def compute_extended_metrics(bench_items, preds_by_id, members_by_id):
    subsplits = defaultdict(lambda: [0, 0])
    debut_years = defaultdict(lambda: [0, 0])
    member_stats = defaultdict(lambda: [0, 0])

    for item in bench_items:
        pred = preds_by_id.get(item["id"])
        ok = score_item(item, pred)
        mod = item.get("modality") or "text"
        qtype = "mcq" if item["question_type"] == "multiple_choice" else "qa"
        key = f"{mod}_{qtype}"
        subsplits[key][1] += 1
        if ok:
            subsplits[key][0] += 1

        # Debut year calculation for single-member or same-year items
        mids = item.get("target_member_ids") or []
        years = set()
        for mid in mids:
            member_stats[mid][1] += 1
            if ok:
                member_stats[mid][0] += 1
            m = members_by_id.get(mid)
            if m and m.get("debut_date"):
                yr = str(m["debut_date"])[:4]
                if yr.isdigit():
                    years.add(yr)
        if len(years) == 1:
            yr = next(iter(years))
            debut_years[yr][1] += 1
            if ok:
                debut_years[yr][0] += 1

    def fmt(d):
        return {
            k: {
                "correct": v[0],
                "total": v[1],
                "accuracy": round(v[0] / v[1], 4) if v[1] else 0.0,
            }
            for k, v in sorted(d.items())
        }

    mastered_members = []
    zero_hit_members = 0
    for mid, (c, t) in member_stats.items():
        if c == 0:
            zero_hit_members += 1
        if t > 0 and c == t:
            m = members_by_id.get(mid, {})
            mastered_members.append(m.get("name_cn", mid))

    return {
        "modality_x_type": fmt(subsplits),
        "debut_year": fmt(debut_years),
        "mastered_members": sorted(mastered_members),
        "zero_hit_members": zero_hit_members,
    }


def build_samples(bench_items, primary_preds_by_id):
    """Select curated representative samples across all dimensions & modalities."""
    os.makedirs(DOCS_SAMPLES_IMG_DIR, exist_ok=True)
    # Remove stale files
    for fname in os.listdir(DOCS_SAMPLES_IMG_DIR):
        os.remove(os.path.join(DOCS_SAMPLES_IMG_DIR, fname))

    by_dim = defaultdict(list)
    for item in bench_items:
        by_dim[item["dimension"]].append(item)

    selected = []
    # Pick curated diverse items:
    # 1. Multimodal samples (4 items: tachie_to_member MCQ, tachie_to_member QA, tachie_to_affiliation, name_to_grid)
    mm_tachie = by_dim["mm_tachie_to_member"]
    mm_tachie_mcq = next((x for x in mm_tachie if x["question_type"] == "multiple_choice" and x["difficulty"] == "easy"), mm_tachie[0])
    mm_tachie_qa = next((x for x in mm_tachie if x["question_type"] == "short_answer"), None)
    mm_affil = next((x for x in by_dim["mm_tachie_to_affiliation"] if x["difficulty"] == "medium"), by_dim["mm_tachie_to_affiliation"][0])
    mm_grid = by_dim["mm_name_to_grid"][0]

    for cand in [mm_tachie_mcq, mm_grid, mm_affil, mm_tachie_qa]:
        if cand:
            selected.append(cand)

    # 2. Text samples across all 7 dimensions (mix of MCQ and QA, Easy/Medium/Hard)
    text_plan = [
        ("affiliation_generation", "multiple_choice"),
        ("appearance_visual", "multiple_choice"),
        ("identity_lore", "multiple_choice"),
        ("name_mapping", "short_answer"),
        ("profile_attributes", "multiple_choice"),
        ("creator_community", "short_answer"),
        ("cross_member_reasoning", "multiple_choice"),
        ("appearance_visual", "short_answer"),
    ]
    seen_ids = {s["id"] for s in selected}
    for dim, qtype in text_plan:
        pool = [x for x in by_dim[dim] if x["question_type"] == qtype and x["id"] not in seen_ids]
        if not pool:
            pool = [x for x in by_dim[dim] if x["id"] not in seen_ids]
        if pool:
            # Pick a representative item near the middle for variety
            chosen = pool[len(pool) // 3]
            selected.append(chosen)
            seen_ids.add(chosen["id"])

    out_samples = []
    for item in selected:
        sample_img = None
        if item.get("image_path"):
            src = os.path.join(ROOT_DIR, item["image_path"])
            if os.path.exists(src):
                dst_name = f"{item['id']}{os.path.splitext(src)[1].lower()}"
                shutil.copy2(src, os.path.join(DOCS_SAMPLES_IMG_DIR, dst_name))
                sample_img = f"assets/samples/{dst_name}"

        pred = primary_preds_by_id.get(item["id"])
        sample_obj = {
            "id": item["id"],
            "modality": item.get("modality", "text"),
            "question_type": item["question_type"],
            "dimension": item["dimension"],
            "dimension_zh": DIMENSION_META.get(item["dimension"], {}).get("label_zh", item["dimension"]),
            "difficulty": item["difficulty"],
            "target_member_names": item.get("target_member_names", []),
            "target_branch": item.get("target_branch"),
            "target_status": item.get("target_status"),
            "question": item["question"],
            "options": item.get("options"),
            "answer": item["answer"],
            "answer_text": item.get("answer_text", item["answer"]),
            "acceptable_answers": item.get("acceptable_answers"),
            "explanation": item.get("explanation"),
            "image_path": sample_img,
            "reference_model_name": "DeepSeek V4.1 Flash 1214",
            "reference_prediction": pred,
            "reference_correct": score_item(item, pred) if pred is not None else None,
        }
        out_samples.append(sample_obj)

    return out_samples


def main():
    bench_items = load_jsonl(BENCH_PATH)
    with open(MEMBERS_PATH, encoding="utf-8") as f:
        mdata = json.load(f)
    members = mdata["members"] if isinstance(mdata, dict) else mdata
    members_by_id = {m["id"]: m for m in members}

    ensure_random_baseline(bench_items)

    # Load model metadata registry
    registry = []
    if os.path.exists(META_PATH):
        with open(META_PATH, encoding="utf-8") as f:
            registry = json.load(f)

    registered_reports = {m["report_file"] for m in registry if m.get("report_file")}
    # Auto-discover any extra *_report.json files in results/
    for fname in sorted(os.listdir(RESULTS_DIR)):
        if fname.endswith("_report.json") and fname not in registered_reports:
            slug = fname[: -len("_report.json")]
            preds_candidate = f"{slug}_preds.jsonl"
            registry.append({
                "id": slug.replace("_", "-"),
                "name": slug.replace("_", " ").title(),
                "model_id": slug,
                "organization": "Community",
                "type": "model",
                "modalities": ["text", "vision"],
                "eval_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "runner": "Custom",
                "report_file": fname,
                "preds_file": preds_candidate if os.path.exists(os.path.join(RESULTS_DIR, preds_candidate)) else None,
                "notes": "",
            })

    entries = []
    primary_preds_by_id = {}

    for meta in registry:
        report_path = os.path.join(RESULTS_DIR, meta["report_file"])
        if not os.path.exists(report_path):
            print(f"Skipping {meta['id']}: missing {report_path}", file=sys.stderr)
            continue
        with open(report_path, encoding="utf-8") as f:
            report = json.load(f)

        preds_by_id = {}
        if meta.get("preds_file"):
            preds_path = os.path.join(RESULTS_DIR, meta["preds_file"])
            if os.path.exists(preds_path):
                for rec in load_jsonl(preds_path):
                    preds_by_id[rec["id"]] = rec.get("prediction")
                if meta["id"] == "deepseek-v4.1-flash-1214":
                    primary_preds_by_id = preds_by_id

        extended = compute_extended_metrics(bench_items, preds_by_id, members_by_id) if preds_by_id else None
        run_meta = report.get("run_metadata") or {}

        entry = {
            "id": meta["id"],
            "name": meta["name"],
            "model_id": meta.get("model_id") or run_meta.get("model") or meta["id"],
            "organization": meta.get("organization", "Unknown"),
            "type": meta.get("type", "model"),
            "modalities": meta.get("modalities", ["text", "vision"]),
            "eval_date": meta.get("eval_date", ""),
            "runner": meta.get("runner", ""),
            "notes": meta.get("notes", ""),
            "overall": report["overall"],
            "breadth_metrics": report["breadth_metrics"],
            "breakdown": report["breakdown"],
            "extended": extended,
            "run_metadata": {
                "total_prompt_tokens": run_meta.get("total_prompt_tokens", 0),
                "total_completion_tokens": run_meta.get("total_completion_tokens", 0),
                "api_errors": run_meta.get("api_errors", 0),
                "elapsed_seconds": run_meta.get("elapsed_seconds", 0.0),
            },
        }
        entries.append(entry)

    # Sort models by overall accuracy descending (models first or purely by score; keep rank only for non-baselines)
    entries.sort(key=lambda e: (e["overall"]["accuracy"], e["breadth_metrics"]["member_recall_rate"]), reverse=True)
    rank = 1
    for e in entries:
        if e["type"] == "model":
            e["rank"] = rank
            rank += 1
        else:
            e["rank"] = None

    # Dataset statistics
    branch_counts = Counter(m["branch"] for m in members)
    status_counts = Counter(m["status"] for m in members)
    dim_counts = Counter(it["dimension"] for it in bench_items)
    diff_counts = Counter(it["difficulty"] for it in bench_items)
    mod_counts = Counter(it.get("modality", "text") for it in bench_items)
    qtype_counts = Counter(it["question_type"] for it in bench_items)

    leaderboard_payload = {
        "benchmark": {
            "name": "VirtuaReal-Bench",
            "short_name": "VR-Bench",
            "version": "v1.1",
            "data_cutoff": "2026-12-22",
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repository": "https://github.com/Xinrea/VirtuaReal-Bench",
            "total_questions": len(bench_items),
            "total_members": len(members),
            "modalities": dict(mod_counts),
            "question_types": dict(qtype_counts),
            "difficulties": dict(diff_counts),
            "member_branches": dict(branch_counts),
            "member_statuses": dict(status_counts),
            "dimensions": {
                k: {**v, "count": dim_counts.get(k, 0)}
                for k, v in DIMENSION_META.items()
            },
        },
        "entries": entries,
    }

    os.makedirs(DOCS_DATA_DIR, exist_ok=True)
    lb_out = os.path.join(DOCS_DATA_DIR, "leaderboard.json")
    with open(lb_out, "w", encoding="utf-8") as f:
        json.dump(leaderboard_payload, f, ensure_ascii=False, indent=2)

    samples = build_samples(bench_items, primary_preds_by_id)
    samples_out = os.path.join(DOCS_DATA_DIR, "samples.json")
    with open(samples_out, "w", encoding="utf-8") as f:
        json.dump({"samples": samples}, f, ensure_ascii=False, indent=2)

    print(f"Wrote {lb_out} ({len(entries)} entries)")
    print(f"Wrote {samples_out} ({len(samples)} samples)")
    for e in entries:
        print(
            f"  [{e['type']:8s}] {e['name']:28s} | Overall {e['overall']['accuracy']*100:5.2f}% | "
            f"Text {e['breakdown']['modality']['text']['accuracy']*100:5.2f}% | "
            f"MM {e['breakdown']['modality']['multimodal']['accuracy']*100:5.2f}% | "
            f"Recall {e['breadth_metrics']['member_recall_rate']*100:5.2f}%"
        )


if __name__ == "__main__":
    main()
