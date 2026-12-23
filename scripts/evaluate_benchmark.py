#!/usr/bin/env python3
"""
VirtuaReal-Bench (VR-Bench) Evaluation Script.

Usage:
  python3 evaluate_benchmark.py \
    --benchmark /home/antigravity/virtuareal_benchmark/benchmark/virtuareal_bench.jsonl \
    --predictions /path/to/model_predictions.jsonl \
    [--output /path/to/report.json]

Prediction JSONL format (one JSON object per line):
  {"id": "VRB-0001", "prediction": "A"}
  {"id": "VRB-0270", "prediction": "艾因"}

Quick self-test modes (no predictions file needed):
  python3 evaluate_benchmark.py --benchmark ... --self-test oracle
  python3 evaluate_benchmark.py --benchmark ... --self-test random
"""

import argparse
import json
import random
import re
from collections import defaultdict


def normalize_text(s):
    if s is None:
        return ""
    s = str(s).strip().lower()
    # Remove spaces, Markdown formatting, and common punctuation for robust Chinese/English matching
    s = re.sub(r"[\s·•\-_（）()【】\[\]「」『』《》\"'，,。.、:：;；!！?？*`#~]+", "", s)
    return s


def extract_mcq_letter(pred, options):
    """Extract option letter A/B/C/D from free-form model output."""
    if not pred:
        return None
    s = str(pred).strip()
    # Direct single letter
    if re.fullmatch(r"[A-Da-d]", s):
        return s.upper()
    # Patterns like "答案：B", "选C", "(A)", "B. xxx", "【D】"
    patterns = [
        r"(?:答案|选择|选|选项|answer)\s*[:：是]?\s*[（(\[【]?\s*([A-Da-d])\s*[）)\]】]?",
        r"^\s*[（(\[【]?\s*([A-Da-d])\s*[）)\]】.．、:：\s]",
        r"\b([A-Da-d])\b",
    ]
    for pat in patterns:
        m = re.search(pat, s, re.I)
        if m:
            return m.group(1).upper()
    # Fallback: match full option text
    norm_pred = normalize_text(s)
    if options and norm_pred:
        for letter, opt_text in options.items():
            if normalize_text(opt_text) and normalize_text(opt_text) in norm_pred:
                return letter
    return None


def score_item(item, pred):
    if pred is None or str(pred).strip() == "":
        return False
    if item["question_type"] == "multiple_choice":
        letter = extract_mcq_letter(pred, item.get("options"))
        return letter == item["answer"]
    else:
        norm_p = normalize_text(pred)
        if not norm_p:
            return False
        req_groups = item.get("required_answer_groups")
        if req_groups:
            for group in req_groups:
                matched = False
                for acc in group:
                    na = normalize_text(acc)
                    if na and (na == norm_p or (len(na) >= 2 and na in norm_p)):
                        matched = True
                        break
                if not matched:
                    return False
            return True
        for acc in item.get("acceptable_answers", [item["answer"]]):
            na = normalize_text(acc)
            if na and (na == norm_p or (len(na) >= 2 and na in norm_p)):
                return True
        return False


def evaluate(bench_items, preds_by_id):
    total = len(bench_items)
    correct = 0
    answered = 0
    buckets = {
        "modality": defaultdict(lambda: [0, 0]),
        "question_type": defaultdict(lambda: [0, 0]),
        "dimension": defaultdict(lambda: [0, 0]),
        "difficulty": defaultdict(lambda: [0, 0]),
        "target_branch": defaultdict(lambda: [0, 0]),
        "target_status": defaultdict(lambda: [0, 0]),
    }
    member_hits = defaultdict(lambda: [0, 0])

    for item in bench_items:
        pred = preds_by_id.get(item["id"])
        if pred is not None and str(pred).strip() != "":
            answered += 1
        ok = score_item(item, pred)
        if ok:
            correct += 1
        for k in buckets:
            b = item.get(k) or ("text" if k == "modality" else "Unknown")
            buckets[k][b][1] += 1
            if ok:
                buckets[k][b][0] += 1
        for mid in item.get("target_member_ids", []):
            member_hits[mid][1] += 1
            if ok:
                member_hits[mid][0] += 1

    members_any_correct = sum(1 for c, t in member_hits.values() if c > 0)
    members_all_correct = sum(1 for c, t in member_hits.values() if c == t)

    def fmt_bucket(d):
        return {
            k: {"correct": v[0], "total": v[1], "accuracy": round(v[0] / v[1], 4) if v[1] else 0.0}
            for k, v in sorted(d.items())
        }

    return {
        "overall": {
            "correct": correct,
            "answered": answered,
            "total": total,
            "accuracy": round(correct / total, 4) if total else 0.0,
        },
        "breadth_metrics": {
            "total_members_tested": len(member_hits),
            "members_with_at_least_1_correct": members_any_correct,
            "member_recall_rate": round(members_any_correct / len(member_hits), 4) if member_hits else 0.0,
            "members_with_100pct_accuracy": members_all_correct,
            "member_mastery_rate": round(members_all_correct / len(member_hits), 4) if member_hits else 0.0,
        },
        "breakdown": {k: fmt_bucket(v) for k, v in buckets.items()},
    }


def main():
    ap = argparse.ArgumentParser(description="Evaluate predictions on VirtuaReal-Bench")
    ap.add_argument("--benchmark", required=True, help="Path to virtuareal_bench.jsonl")
    ap.add_argument("--predictions", help="Path to predictions JSONL ({id, prediction})")
    ap.add_argument("--self-test", choices=["oracle", "random"], help="Run built-in sanity check")
    ap.add_argument("--output", help="Optional path to save evaluation report JSON")
    args = ap.parse_args()

    bench_items = []
    with open(args.benchmark, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                bench_items.append(json.loads(line))

    preds = {}
    if args.self_test == "oracle":
        for item in bench_items:
            preds[item["id"]] = item["answer"]
    elif args.self_test == "random":
        rng = random.Random(42)
        for item in bench_items:
            preds[item["id"]] = rng.choice(["A", "B", "C", "D"]) if item["question_type"] == "multiple_choice" else ""
    elif args.predictions:
        with open(args.predictions, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    obj = json.loads(line)
                    preds[obj["id"]] = obj.get("prediction")
    else:
        ap.error("Provide --predictions or --self-test")

    report = evaluate(bench_items, preds)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
