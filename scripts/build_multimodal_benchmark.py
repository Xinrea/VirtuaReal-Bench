#!/usr/bin/env python3
"""
Build the Multimodal Extension of VirtuaReal-Bench (VirtuaReal-Bench-MM)
and merge with the text benchmark into VirtuaReal-Bench v1.1 (Full: Text + Multimodal).

Multimodal Task Types (236 questions, covering ALL 134 VirtuaReal members):
  1. mm_tachie_to_member_mcq      (134 items, 100% member coverage): Standing art -> identify member (4-choice)
  2. mm_tachie_to_member_qa       (34 items, stratified): Standing art -> open-ended name recall
  3. mm_tachie_to_affiliation_mcq (34 items, stratified): Standing art -> 2-hop visual + branch/generation recall
  4. mm_name_to_grid_mcq          (34 items, stratified): Member name -> select correct standing art in 2x2 A/B/C/D grid
"""

import csv
import json
import os
import random
import re
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = "/home/antigravity/virtuareal_benchmark"
DATA_PATH = f"{BASE_DIR}/data/virtuareal_members.json"
TEXT_BENCH_PATH = f"{BASE_DIR}/benchmark/virtuareal_bench.json"
ASSETS_DIR = f"{BASE_DIR}/assets"
GRIDS_DIR = f"{ASSETS_DIR}/grids"
BENCH_DIR = f"{BASE_DIR}/benchmark"
os.makedirs(GRIDS_DIR, exist_ok=True)

RNG = random.Random(2026122202)

with open(DATA_PATH, encoding="utf-8") as f:
    MEMBERS = json.load(f)["members"]
BY_ID = {m["id"]: m for m in MEMBERS}

with open(TEXT_BENCH_PATH, encoding="utf-8") as f:
    TEXT_BENCH = json.load(f)
TEXT_QUESTIONS = TEXT_BENCH["questions"]

ICONIC_IDS = {
    "eine", "ruki", "nanami", "kouichi", "waku", "miki", "mahiru", "hoshimi",
    "aza", "yagi-michiyuki", "tabibito", "saya", "momose-yukie", "shiki",
    "wakatsuki-chiharu", "shaun", "yua", "chiyuu", "mayumi", "tocci", "joi",
    "rhea", "hakuja", "sybil", "girimi", "leo", "sui", "shiori",
    "yousa", "nanako", "aria", "hanser", "azusa", "kero", "andou-inari",
    "mitsusa", "susam", "nox", "bekki", "lian", "queenie", "yoyi", "milky-green",
}


def base_difficulty(m, extra_hard=False):
    if extra_hard:
        return "hard"
    debut_year = int(m["debut_date"][:4]) if (m.get("debut_date") and m["debut_date"][:4].isdigit()) else 2022
    if m["id"] in ICONIC_IDS:
        return "easy"
    if debut_year >= 2025 or m["status"] in ("已解约", "停止活动", "已退出"):
        return "hard"
    if m["status"] == "已毕业" and m["branch"] == "VirtuaReal Link":
        return "hard"
    return "medium"


def member_label(m):
    return f"{m['name_cn']}（{m['name_en']}）"


def acceptable_member_answers(m):
    ans = [m["name_cn"], m["name_en"], f"{m['name_cn']}{m['name_en']}", f"{m['name_cn']}（{m['name_en']}）"]
    for a in m.get("aliases", [])[:4]:
        clean_a = re.sub(r"\([^)]*\)", "", a).strip()
        if clean_a:
            ans.append(clean_a)
    out = []
    seen = set()
    for x in ans:
        s = x.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def sample_others(exclude_ids, k=3, prefer_branch=None, prefer_gender=None):
    pool = [m for m in MEMBERS if m["id"] not in exclude_ids]
    if prefer_gender:
        pg = [m for m in pool if m["gender"] == prefer_gender]
        if len(pg) >= k:
            pool = pg
    if prefer_branch:
        pb = [m for m in pool if m["branch"] == prefer_branch]
        if len(pb) >= k:
            pool = pb
    return RNG.sample(pool, k)


def load_font(size=36):
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_2x2_grid(member_quad, out_path):
    """Compose 4 standing arts into a clean 2x2 grid with bold A/B/C/D badges (no names!)."""
    cw, ch = 360, 480
    pad = 12
    W = 2 * cw + 3 * pad
    H = 2 * ch + 3 * pad
    canvas = Image.new("RGB", (W, H), (235, 238, 242))
    draw = ImageDraw.Draw(canvas)
    font = load_font(34)
    letters = ["A", "B", "C", "D"]

    for idx, m in enumerate(member_quad):
        r, c = divmod(idx, 2)
        x0 = pad + c * (cw + pad)
        y0 = pad + r * (ch + pad)
        # White card background
        draw.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(255, 255, 255), outline=(180, 185, 195), width=2)
        img_path = f"{ASSETS_DIR}/tachie/{m['id']}.jpg"
        im = Image.open(img_path).convert("RGB")
        im.thumbnail((cw - 24, ch - 24), Image.Resampling.LANCZOS)
        ix = x0 + (cw - im.width) // 2
        iy = y0 + (ch - im.height) // 2
        canvas.paste(im, (ix, iy))
        # High-contrast letter badge in top-left corner
        draw.rectangle([x0 + 8, y0 + 8, x0 + 62, y0 + 60], fill=(22, 24, 34))
        draw.text((x0 + 23, y0 + 14), letters[idx], fill=(255, 255, 255), font=font)

    canvas.save(out_path, "JPEG", quality=88, optimize=True)


# Verify all 134 tachie images exist
missing_imgs = [m["id"] for m in MEMBERS if not os.path.exists(f"{ASSETS_DIR}/tachie/{m['id']}.jpg")]
assert not missing_imgs, f"Missing tachie images: {missing_imgs}"

mm_questions = []
mm_counter = 0

def next_mm_id():
    global mm_counter
    mm_counter += 1
    return f"VRB-MM-{mm_counter:04d}"

ALL_GENS = sorted(
    {m["generation"] for m in MEMBERS if m["branch"] == "VirtuaReal Project" and m["generation"]},
    key=lambda g: int(re.match(r"(\d+)", g).group(1)),
)

# ----------------------------------------------------------------------------
# 1. mm_tachie_to_member_mcq: ALL 134 members (100% visual breadth coverage!)
# ----------------------------------------------------------------------------
for m in MEMBERS:
    distractors = sample_others({m["id"]}, k=3, prefer_branch=m["branch"], prefer_gender=m["gender"])
    opts_raw = [member_label(m)] + [member_label(x) for x in distractors]
    RNG.shuffle(opts_raw)
    letters = ["A", "B", "C", "D"]
    options = {letters[i]: opts_raw[i] for i in range(4)}
    ans_letter = letters[opts_raw.index(member_label(m))]
    rel_img = f"assets/tachie/{m['id']}.jpg"

    mm_questions.append({
        "id": next_mm_id(),
        "modality": "multimodal",
        "question_type": "multiple_choice",
        "dimension": "mm_tachie_to_member",
        "difficulty": base_difficulty(m),
        "target_member_ids": [m["id"]],
        "target_member_names": [m["name_cn"]],
        "target_branch": m["branch"],
        "target_generation": m["generation"],
        "target_status": m["status"],
        "image_path": rel_img,
        "image_url": m["appearance"]["tachie_url"],
        "question": "请观察图中所示的 VirtuaReal 成员官方立绘形象，判断图中是哪一位成员？",
        "options": options,
        "answer": ans_letter,
        "answer_text": member_label(m),
        "acceptable_answers": [ans_letter, member_label(m)],
        "explanation": f"图中官方立绘对应 {member_label(m)}（{m['branch']}" + (f" {m['generation']}" if m["generation"] else "") + f"，发色：{m['appearance']['hair_color']}，瞳色：{m['appearance']['eye_color'] or '未知'}）。",
        "evidence_source": "vrp.moe official tachie",
    })


# Select 3 disjoint stratified subsets of 34 members each for categories 2, 3, 4
# (ensuring every era, branch, and difficulty tier is evenly represented!)
shuffled_members = list(MEMBERS)
RNG.shuffle(shuffled_members)
# Stratified sort by (difficulty, branch, index) then stride-sample
stratified = sorted(shuffled_members, key=lambda x: (base_difficulty(x), x["branch"], x["index"]))
subset_qa = [stratified[i] for i in range(0, len(stratified), 4)][:34]
subset_aff = [stratified[i] for i in range(1, len(stratified), 4)][:34]
subset_grid = [stratified[i] for i in range(2, len(stratified), 4)][:34]

# ----------------------------------------------------------------------------
# 2. mm_tachie_to_member_qa: 34 open-ended visual identification questions
# ----------------------------------------------------------------------------
for m in subset_qa:
    rel_img = f"assets/tachie/{m['id']}.jpg"
    mm_questions.append({
        "id": next_mm_id(),
        "modality": "multimodal",
        "question_type": "short_answer",
        "dimension": "mm_tachie_to_member",
        "difficulty": base_difficulty(m, extra_hard=(m["id"] not in ICONIC_IDS)),
        "target_member_ids": [m["id"]],
        "target_member_names": [m["name_cn"]],
        "target_branch": m["branch"],
        "target_generation": m["generation"],
        "target_status": m["status"],
        "image_path": rel_img,
        "image_url": m["appearance"]["tachie_url"],
        "question": "请识别图中官方立绘对应的 VirtuaReal 成员，直接写出其官方中文名或英文艺名。",
        "options": None,
        "answer": m["name_cn"],
        "answer_text": m["name_cn"],
        "acceptable_answers": acceptable_member_answers(m),
        "explanation": f"图中官方立绘为 {member_label(m)}（{m['branch']}" + (f" {m['generation']}" if m["generation"] else "") + "）。",
        "evidence_source": "vrp.moe official tachie",
    })

# ----------------------------------------------------------------------------
# 3. mm_tachie_to_affiliation_mcq: 34 two-hop visual -> generation/branch MCQ
# ----------------------------------------------------------------------------
for m in subset_aff:
    rel_img = f"assets/tachie/{m['id']}.jpg"
    if m["branch"] == "VirtuaReal Project" and m["generation"]:
        correct = f"VirtuaReal Project {m['generation']}"
        gen_num = int(re.match(r"(\d+)", m["generation"]).group(1))
        nearby = [g for g in ALL_GENS if g != m["generation"] and abs(int(re.match(r"(\d+)", g).group(1)) - gen_num) <= 6]
        if len(nearby) < 3:
            nearby = [g for g in ALL_GENS if g != m["generation"]]
        wrongs = [f"VirtuaReal Project {g}" for g in RNG.sample(nearby, 3)]
    elif m["branch"] == "VirtuaReal Star":
        correct = "VirtuaReal Star"
        wrongs = ["VirtuaReal Project 1期生", "VirtuaReal Link（登乐V计划）", "VirtuaReal Link（四禧丸子）"]
    else:
        if m["unit"] in ("超V学园", "四禧丸子", "JRM Project"):
            correct = f"VirtuaReal Link（{m['unit']}）"
            others = [u for u in ["超V学园", "四禧丸子", "JRM Project"] if u != m["unit"]]
            wrongs = [f"VirtuaReal Link（{others[0]}）", f"VirtuaReal Link（{others[1]}）", "VirtuaReal Star"]
        else:
            correct = "VirtuaReal Link"
            wrongs = ["VirtuaReal Star", "VirtuaReal Project 6期生", "VirtuaReal Project 14期生"]

    opts_raw = [correct] + wrongs[:3]
    RNG.shuffle(opts_raw)
    letters = ["A", "B", "C", "D"]
    options = {letters[i]: opts_raw[i] for i in range(4)}
    ans_letter = letters[opts_raw.index(correct)]

    mm_questions.append({
        "id": next_mm_id(),
        "modality": "multimodal",
        "question_type": "multiple_choice",
        "dimension": "mm_tachie_to_affiliation",
        "difficulty": "hard" if m["id"] not in ICONIC_IDS else "medium",
        "target_member_ids": [m["id"]],
        "target_member_names": [m["name_cn"]],
        "target_branch": m["branch"],
        "target_generation": m["generation"],
        "target_status": m["status"],
        "image_path": rel_img,
        "image_url": m["appearance"]["tachie_url"],
        "question": "请结合图中所示的官方立绘，判断这位 VirtuaReal 成员隶属于以下哪一个分支或期数？",
        "options": options,
        "answer": ans_letter,
        "answer_text": correct,
        "acceptable_answers": [ans_letter, correct],
        "explanation": f"图中成员为 {member_label(m)}，隶属于 {correct}。",
        "evidence_source": "vrp.moe official tachie; zh.wikipedia.org",
    })

# ----------------------------------------------------------------------------
# 4. mm_name_to_grid_mcq: 34 reverse visual matching (2x2 labeled grid A/B/C/D)
# ----------------------------------------------------------------------------
for m in subset_grid:
    qid = next_mm_id()
    distractors = sample_others({m["id"]}, k=3, prefer_branch=m["branch"], prefer_gender=m["gender"])
    quad = [m] + distractors
    RNG.shuffle(quad)
    letters = ["A", "B", "C", "D"]
    ans_letter = letters[quad.index(m)]

    grid_rel = f"assets/grids/{qid}.jpg"
    build_2x2_grid(quad, f"{BASE_DIR}/{grid_rel}")

    options = {
        "A": "图 A",
        "B": "图 B",
        "C": "图 C",
        "D": "图 D",
    }
    grid_legend = "；".join(f"{letters[i]}={quad[i]['name_cn']}" for i in range(4))

    mm_questions.append({
        "id": qid,
        "modality": "multimodal",
        "question_type": "multiple_choice",
        "dimension": "mm_name_to_grid",
        "difficulty": base_difficulty(m),
        "target_member_ids": [m["id"]],
        "target_member_names": [m["name_cn"]],
        "target_branch": m["branch"],
        "target_generation": m["generation"],
        "target_status": m["status"],
        "image_path": grid_rel,
        "image_url": None,
        "grid_members": {letters[i]: quad[i]["id"] for i in range(4)},
        "question": f"下方图片展示了四位 VirtuaReal 成员的官方立绘（左上角分别标记为 A、B、C、D）。请判断哪一张立绘对应成员 {member_label(m)}？",
        "options": options,
        "answer": ans_letter,
        "answer_text": f"图 {ans_letter}",
        "acceptable_answers": [ans_letter, f"图{ans_letter}", f"图 {ans_letter}"],
        "explanation": f"四宫格中对应关系为：{grid_legend}，因此 {member_label(m)} 对应图 {ans_letter}。",
        "evidence_source": "vrp.moe official tachie (2x2 composite grid)",
    })

# Verify 100% member coverage in multimodal split
mm_cov = {mid for q in mm_questions for mid in q["target_member_ids"]}
assert len(mm_cov) == len(MEMBERS), f"Expected {len(MEMBERS)}, got {len(mm_cov)}"

mm_stats = {
    "total_questions": len(mm_questions),
    "unique_members_covered": len(mm_cov),
    "total_members_in_dataset": len(MEMBERS),
    "member_coverage_rate": round(len(mm_cov) / len(MEMBERS), 4),
    "by_question_type": dict(Counter(q["question_type"] for q in mm_questions)),
    "by_dimension": dict(Counter(q["dimension"] for q in mm_questions)),
    "by_difficulty": dict(Counter(q["difficulty"] for q in mm_questions)),
    "by_branch": dict(Counter(q["target_branch"] for q in mm_questions)),
    "mcq_answer_distribution": dict(Counter(q["answer"] for q in mm_questions if q["question_type"] == "multiple_choice")),
}

mm_obj = {
    "benchmark_name": "VirtuaReal-Bench-MM (Multimodal Split)",
    "version": "1.1.0",
    "as_of_date": "2026-12-22",
    "statistics": mm_stats,
    "questions": mm_questions,
}

with open(f"{BENCH_DIR}/virtuareal_bench_mm.json", "w", encoding="utf-8") as f:
    json.dump(mm_obj, f, ensure_ascii=False, indent=2)
with open(f"{BENCH_DIR}/virtuareal_bench_mm.jsonl", "w", encoding="utf-8") as f:
    for q in mm_questions:
        f.write(json.dumps(q, ensure_ascii=False) + "\n")

# Save CSV for multimodal split
csv_fields = [
    "id", "modality", "question_type", "dimension", "difficulty",
    "target_branch", "target_generation", "target_status", "target_member_names",
    "image_path", "question", "option_A", "option_B", "option_C", "option_D",
    "answer", "answer_text", "explanation"
]
with open(f"{BENCH_DIR}/virtuareal_bench_mm.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=csv_fields)
    w.writeheader()
    for q in mm_questions:
        opts = q.get("options") or {}
        w.writerow({
            "id": q["id"],
            "modality": q["modality"],
            "question_type": q["question_type"],
            "dimension": q["dimension"],
            "difficulty": q["difficulty"],
            "target_branch": q["target_branch"],
            "target_generation": q["target_generation"] or "",
            "target_status": q["target_status"],
            "target_member_names": "、".join(q["target_member_names"]),
            "image_path": q["image_path"],
            "question": q["question"],
            "option_A": opts.get("A", ""),
            "option_B": opts.get("B", ""),
            "option_C": opts.get("C", ""),
            "option_D": opts.get("D", ""),
            "answer": q["answer"],
            "answer_text": q["answer_text"],
            "explanation": q["explanation"],
        })

# Merge Text + Multimodal into VirtuaReal-Bench v1.1 Full
full_questions = []
for q in TEXT_QUESTIONS:
    q2 = dict(q)
    q2["modality"] = "text"
    q2.setdefault("image_path", None)
    full_questions.append(q2)
for q in mm_questions:
    full_questions.append(q)

full_cov = {mid for q in full_questions for mid in q["target_member_ids"]}
full_stats = {
    "total_questions": len(full_questions),
    "unique_members_covered": len(full_cov),
    "by_modality": dict(Counter(q["modality"] for q in full_questions)),
    "by_question_type": dict(Counter(q["question_type"] for q in full_questions)),
    "by_dimension": dict(Counter(q["dimension"] for q in full_questions)),
    "by_difficulty": dict(Counter(q["difficulty"] for q in full_questions)),
    "by_branch": dict(Counter(q["target_branch"] for q in full_questions)),
}

full_obj = {
    "benchmark_name": "VirtuaReal-Bench Full (Text + Multimodal)",
    "version": "1.1.0",
    "as_of_date": "2026-12-22",
    "statistics": full_stats,
    "questions": full_questions,
}
with open(f"{BENCH_DIR}/virtuareal_bench_full.json", "w", encoding="utf-8") as f:
    json.dump(full_obj, f, ensure_ascii=False, indent=2)
with open(f"{BENCH_DIR}/virtuareal_bench_full.jsonl", "w", encoding="utf-8") as f:
    for q in full_questions:
        f.write(json.dumps(q, ensure_ascii=False) + "\n")

print("=== MULTIMODAL SPLIT STATS ===")
print(json.dumps(mm_stats, ensure_ascii=False, indent=2))
print("\n=== FULL BENCHMARK (TEXT + MULTIMODAL) STATS ===")
print(json.dumps(full_stats, ensure_ascii=False, indent=2))
