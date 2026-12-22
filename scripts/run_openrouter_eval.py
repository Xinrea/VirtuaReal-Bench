#!/usr/bin/env python3
"""
Run OpenRouter model evaluation on VirtuaReal-Bench (supports both text and multimodal questions).

Requires environment variable: OPENROUTER_API_KEY

Usage:
  python3 run_openrouter_eval.py \
    --model deepseek/deepseek-v4.1-flash-1214 \
    --benchmark /home/antigravity/virtuareal_benchmark/benchmark/virtuareal_bench_full.jsonl \
    --base-dir /home/antigravity/virtuareal_benchmark \
    --predictions /home/antigravity/virtuareal_benchmark/results/deepseek_v41_flash_1214_preds.jsonl \
    --report /home/antigravity/virtuareal_benchmark/results/deepseek_v41_flash_1214_report.json \
    --concurrency 12
"""

import argparse
import base64
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from evaluate_benchmark import evaluate


SYSTEM_PROMPT_MCQ = (
    "你正在参加一项关于中国虚拟艺人团体 VirtuaReal（包含 VirtuaReal Project、VirtuaReal Star 与 VirtuaReal Link）的知识评测。"
    "请仔细阅读题目（如有图片请结合图片内容），只输出最正确的单个选项字母（A、B、C 或 D），不要输出多余解释。"
)

SYSTEM_PROMPT_QA = (
    "你正在参加一项关于中国虚拟艺人团体 VirtuaReal（包含 VirtuaReal Project、VirtuaReal Star 与 VirtuaReal Link）的知识评测。"
    "请直接、简洁地回答最终答案（例如成员的中文名、英文艺名、组合名或关键短语），不要输出多余的前后缀解释。"
)


def encode_image_data_url(path):
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    ext = os.path.splitext(path)[1].lower()
    mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
    return f"data:{mime};base64,{b64}"


def build_messages(item, base_dir):
    if item["question_type"] == "multiple_choice":
        sys_p = SYSTEM_PROMPT_MCQ
        opts = item.get("options") or {}
        opt_lines = "\n".join(f"{k}. {opts[k]}" for k in ["A", "B", "C", "D"] if k in opts)
        user_text = f"{item['question']}\n\n{opt_lines}\n\n请直接输出正确选项字母（A/B/C/D）："
    else:
        sys_p = SYSTEM_PROMPT_QA
        user_text = f"{item['question']}\n\n请直接给出简洁答案："

    img_rel = item.get("image_path")
    if img_rel:
        img_abs = img_rel if os.path.isabs(img_rel) else os.path.join(base_dir, img_rel)
        data_url = encode_image_data_url(img_abs)
        user_content = [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]
    else:
        user_content = user_text

    return [
        {"role": "system", "content": sys_p},
        {"role": "user", "content": user_content},
    ]


def call_openrouter(api_key, model, messages, max_tokens=64, temperature=0.0, reasoning_effort="none", timeout=90, retries=5):
    url = "https://openrouter.ai/api/v1/chat/completions"
    req_body = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if reasoning_effort:
        req_body["reasoning"] = {"effort": reasoning_effort}
    payload = json.dumps(req_body).encode("utf-8")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://xinrea.cn/VirtuaReal-Bench/",
        "X-Title": "VirtuaReal-Bench Evaluator",
    }

    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode("utf-8"))
            choices = body.get("choices") or []
            if not choices:
                last_err = f"Empty choices: {str(body)[:200]}"
                time.sleep(1.5 * (attempt + 1))
                continue
            msg = choices[0].get("message") or {}
            content = msg.get("content")
            if isinstance(content, list):
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            content = (content or "").strip()
            # If reasoning consumed output or content empty, fall back to reasoning text last line
            if not content and msg.get("reasoning"):
                content = str(msg["reasoning"]).strip().splitlines()[-1]
            usage = body.get("usage") or {}
            return {
                "prediction": content,
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "cost": usage.get("cost"),
                "error": None,
            }
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")[:400]
            last_err = f"HTTP {e.code}: {err_body}"
            if e.code == 400 and "reasoning" in err_body.lower():
                # Retry without reasoning parameter if unsupported
                p_obj = json.loads(payload.decode("utf-8"))
                p_obj.pop("reasoning", None)
                payload = json.dumps(p_obj).encode("utf-8")
                continue
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(20, (2 ** attempt) + 0.5))
                continue
            break
        except Exception as e:
            last_err = str(e)
            time.sleep(min(15, 1.5 * (attempt + 1)))

    return {"prediction": "", "prompt_tokens": 0, "completion_tokens": 0, "cost": None, "error": last_err}


def main():
    ap = argparse.ArgumentParser(description="Run OpenRouter evaluation on VirtuaReal-Bench")
    ap.add_argument("--model", default="deepseek/deepseek-v4.1-flash-1214")
    ap.add_argument("--benchmark", required=True)
    ap.add_argument("--base-dir", default=".")
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--concurrency", type=int, default=12)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--reasoning-effort", default="none", help="OpenRouter reasoning effort (none, minimal, low, medium, high)")
    ap.add_argument("--limit", type=int, default=0, help="Optional limit for smoke test")
    args = ap.parse_args()

    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("ERROR: OPENROUTER_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(2)

    os.makedirs(os.path.dirname(os.path.abspath(args.predictions)), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)

    bench_items = []
    with open(args.benchmark, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                bench_items.append(json.loads(line))
    if args.limit > 0:
        bench_items = bench_items[: args.limit]

    # Load existing checkpoint predictions for resumability
    done_records = {}
    if os.path.exists(args.predictions):
        with open(args.predictions, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    if not rec.get("error"):
                        done_records[rec["id"]] = rec

    pending = [it for it in bench_items if it["id"] not in done_records]
    print(f"Model: {args.model}")
    print(f"Total benchmark items: {len(bench_items)}, already cached: {len(done_records)}, pending: {len(pending)}")

    lock = threading.Lock()
    t0 = time.time()
    errors = 0

    def process_one(item):
        msgs = build_messages(item, args.base_dir)
        res = call_openrouter(
            api_key,
            args.model,
            msgs,
            max_tokens=args.max_tokens,
            reasoning_effort=args.reasoning_effort,
        )
        return {
            "id": item["id"],
            "modality": item.get("modality", "text"),
            "question_type": item["question_type"],
            "dimension": item["dimension"],
            "prediction": res["prediction"],
            "prompt_tokens": res["prompt_tokens"],
            "completion_tokens": res["completion_tokens"],
            "error": res["error"],
        }

    with open(args.predictions, "a", encoding="utf-8") as out_f:
        with ThreadPoolExecutor(max_workers=args.concurrency) as ex:
            futs = {ex.submit(process_one, it): it for it in pending}
            completed = 0
            for fut in as_completed(futs):
                rec = fut.result()
                with lock:
                    done_records[rec["id"]] = rec
                    out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    out_f.flush()
                    completed += 1
                    if rec.get("error"):
                        errors += 1
                    if completed % 40 == 0 or completed == len(pending):
                        elapsed = time.time() - t0
                        rate = completed / elapsed if elapsed > 0 else 0
                        print(f"  Completed {completed}/{len(pending)} ({elapsed:.1f}s, {rate:.1f} q/s, errors={errors})", flush=True)

    # Rewrite clean deduplicated predictions file in benchmark order
    ordered_recs = [done_records[it["id"]] for it in bench_items if it["id"] in done_records]
    with open(args.predictions, "w", encoding="utf-8") as f:
        for r in ordered_recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    preds_by_id = {r["id"]: r["prediction"] for r in ordered_recs}
    report = evaluate(bench_items, preds_by_id)
    report["run_metadata"] = {
        "model": args.model,
        "benchmark": args.benchmark,
        "reasoning_effort": args.reasoning_effort,
        "max_tokens": args.max_tokens,
        "total_prompt_tokens": sum(r.get("prompt_tokens", 0) for r in ordered_recs),
        "total_completion_tokens": sum(r.get("completion_tokens", 0) for r in ordered_recs),
        "api_errors": sum(1 for r in ordered_recs if r.get("error")),
        "elapsed_seconds": round(time.time() - t0, 2),
    }

    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n=== EVALUATION REPORT ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
