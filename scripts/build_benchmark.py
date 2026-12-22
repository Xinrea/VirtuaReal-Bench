#!/usr/bin/env python3
"""
Build VirtuaReal-Bench: A comprehensive knowledge-breadth benchmark covering
ALL 134 VirtuaReal members (Project 1st-28th Gen, Star, Link; active & former).

Dimensions:
  1. affiliation_generation  (所属分支、期数与子组合)
  2. name_mapping            (中英文名/艺名对应)
  3. appearance_visual       (虚拟形象、发色、瞳色、服饰与视觉特征)
  4. identity_lore           (人设背景故事与种族/身份设定反推)
  5. profile_attributes      (生日、星座、身高、口号与喜好/特长)
  6. creator_community       (画师、粉丝名、应援Emoji与公开中之人)
  7. cross_member_reasoning  (同期生辨析、跨成员筛选与企划特色)

Outputs:
  - benchmark/virtuareal_bench.jsonl  (standard evaluation format, 1 item/line)
  - benchmark/virtuareal_bench.json   (full benchmark with metadata & statistics)
  - benchmark/virtuareal_bench_mcq.jsonl (MCQ-only split for pure automated eval)
  - benchmark/virtuareal_bench_qa.jsonl  (Short-answer QA split)
  - benchmark/virtuareal_bench.csv    (spreadsheet-friendly inspection copy)
"""

import csv
import json
import os
import random
import re
from collections import Counter, defaultdict

DATA_PATH = "/home/antigravity/virtuareal_benchmark/data/virtuareal_members.json"
BENCH_DIR = "/home/antigravity/virtuareal_benchmark/benchmark"
os.makedirs(BENCH_DIR, exist_ok=True)

RNG = random.Random(20261222)

with open(DATA_PATH, encoding="utf-8") as f:
    DATASET = json.load(f)
MEMBERS = DATASET["members"]
BY_ID = {m["id"]: m for m in MEMBERS}

# Iconic / widely known members for difficulty calibration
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


def mask_member_names(text, m):
    """Mask a member's own names/aliases/partial given names in bio or appearance text to prevent lexical leakage."""
    if not text:
        return ""
    out = text
    cn = m["name_cn"]
    tokens = [cn, m["name_en"]]
    # Partial Chinese surname/given-name tokens for 3+ char names (e.g., 桃濑雪绘->雪绘, 若月千春->千春, 八木迪之->八木, 铃风寿寿歌->寿寿歌)
    if len(cn) >= 4:
        tokens.extend([cn[:2], cn[-2:], cn[-3:]])
    elif len(cn) == 3:
        tokens.append(cn[-2:])
    # Explicit extra leakage-prone tokens (Japanese kana, short nicknames, full lore names)
    EXTRA_MASKS = {
        "kingsk": ["红狼KING科斯塔", "KING科斯塔", "KINGSK", "KING", "科科"],
        "andou-inari": ["安堂いなり", "いなり", "安堂", "稻荷"],
        "suzukaze-suzuka": ["寿寿歌", "铃风"],
        "kero": ["小可", "Kero"],
        "kouichi": ["光一", "中单光一"],
        "milky-green": ["奶绿", "明前奶绿"],
        "rin-miyazono": ["宫园凛", "阿凛", "H酱", "凛"],
        "yousa": ["泠鸢", "yousa"],
        "nanako": ["菜菜子", "Nanako"],
        "sumire-hina": ["菫妃奈", "堇妃奈", "妃奈", "阿菫"],
        "mama-mara": ["魔魔マラ", "魔魔", "Mara", "マラ"],
    }
    tokens.extend(EXTRA_MASKS.get(m["id"], []))
    # Add aliases
    for a in m.get("aliases", []):
        clean_a = re.sub(r"\([^)]*\)", "", a).strip()
        if len(clean_a) >= 2:
            tokens.append(clean_a)
    # Multi-word English names
    for part in re.split(r"[\s·•]+", m["name_en"]):
        if len(part) >= 4 and part.lower() not in ("star", "green", "iris", "mama", "prime"):
            tokens.append(part)
    # Sort longest first
    tokens = sorted(set(t for t in tokens if t and len(t) >= 2), key=len, reverse=True)
    for tok in tokens:
        if re.match(r"^[A-Za-z0-9_.-]+$", tok):
            out = re.sub(rf"(?i)\b{re.escape(tok)}\b", "[某成员]", out)
            out = re.sub(rf"(?i){re.escape(tok)}", "[某成员]", out)
        else:
            out = out.replace(tok, "[某成员]")
    # Strip trailing "全名[某成员]。" sentence if present
    out = re.sub(r"全名\[某成员\]。", "", out)
    # Clean consecutive placeholders
    out = re.sub(r"(\[某成员\][\s·•]*){2,}", "[某成员]", out)
    return out.strip()


def make_mcq(qid, dimension, difficulty, m_list, question, correct_text, distractors, explanation, source="vrp.moe"):
    """Create a validated 4-option MCQ with shuffled options."""
    # Deduplicate distractors and ensure none equals correct_text
    clean_d = []
    seen = {correct_text.strip().lower()}
    for d in distractors:
        ds = str(d).strip()
        if ds and ds.lower() not in seen:
            seen.add(ds.lower())
            clean_d.append(ds)
        if len(clean_d) == 3:
            break
    if len(clean_d) < 3:
        return None
    opts_raw = [correct_text.strip()] + clean_d
    RNG.shuffle(opts_raw)
    letters = ["A", "B", "C", "D"]
    options = {letters[i]: opts_raw[i] for i in range(4)}
    ans_letter = letters[opts_raw.index(correct_text.strip())]
    target = m_list[0]
    return {
        "id": qid,
        "question_type": "multiple_choice",
        "dimension": dimension,
        "difficulty": difficulty,
        "target_member_ids": [x["id"] for x in m_list],
        "target_member_names": [x["name_cn"] for x in m_list],
        "target_branch": target["branch"] if len({x["branch"] for x in m_list}) == 1 else "Multi-Branch",
        "target_generation": target["generation"] if len({x["generation"] for x in m_list}) == 1 else "Cross-Generation",
        "target_status": target["status"] if len({x["status"] for x in m_list}) == 1 else "Mixed",
        "question": question,
        "options": options,
        "answer": ans_letter,
        "answer_text": correct_text.strip(),
        "acceptable_answers": [ans_letter, correct_text.strip()],
        "explanation": explanation,
        "evidence_source": source,
    }


def make_qa(qid, dimension, difficulty, m_list, question, answer, acceptable_answers, explanation, source="vrp.moe"):
    target = m_list[0]
    acc = []
    seen = set()
    for a in [answer] + list(acceptable_answers):
        s = str(a).strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            acc.append(s)
    return {
        "id": qid,
        "question_type": "short_answer",
        "dimension": dimension,
        "difficulty": difficulty,
        "target_member_ids": [x["id"] for x in m_list],
        "target_member_names": [x["name_cn"] for x in m_list],
        "target_branch": target["branch"] if len({x["branch"] for x in m_list}) == 1 else "Multi-Branch",
        "target_generation": target["generation"] if len({x["generation"] for x in m_list}) == 1 else "Cross-Generation",
        "target_status": target["status"] if len({x["status"] for x in m_list}) == 1 else "Mixed",
        "question": question,
        "options": None,
        "answer": answer.strip(),
        "answer_text": answer.strip(),
        "acceptable_answers": acc,
        "explanation": explanation,
        "evidence_source": source,
    }


def sample_other_members(exclude_ids, predicate=None, k=3, prefer_same_branch=None, prefer_same_gender=None):
    pool = [m for m in MEMBERS if m["id"] not in exclude_ids and (predicate is None or predicate(m))]
    if prefer_same_branch:
        same_b = [m for m in pool if m["branch"] == prefer_same_branch]
        if len(same_b) >= k:
            pool = same_b
    if prefer_same_gender:
        same_g = [m for m in pool if m["gender"] == prefer_same_gender]
        if len(same_g) >= k:
            pool = same_g
    if len(pool) < k:
        pool = [m for m in MEMBERS if m["id"] not in exclude_ids and (predicate is None or predicate(m))]
    if len(pool) < k:
        return []
    return RNG.sample(pool, k)


def clean_snippet(text, max_len=200):
    if not text:
        return ""
    s = re.sub(r"\s+", " ", text).strip()
    if len(s) <= max_len:
        return s
    # Cut cleanly at sentence boundary if possible
    cut = s[:max_len]
    for sep in ("。", "！", "？", ". ", "; "):
        pos = cut.rfind(sep)
        if pos > max_len * 0.55:
            return cut[:pos + len(sep)].strip()
    return cut.rstrip("，,; ") + "……"


def acceptable_member_answers(m):
    ans = [m["name_cn"], m["name_en"], f"{m['name_cn']}{m['name_en']}", f"{m['name_cn']}（{m['name_en']}）"]
    for a in m.get("aliases", [])[:3]:
        clean_a = re.sub(r"\([^)]*\)", "", a).strip()
        if clean_a:
            ans.append(clean_a)
    return ans


questions = []
q_counter = 0

def next_id(prefix="VRB"):
    global q_counter
    q_counter += 1
    return f"{prefix}-{q_counter:04d}"


# ============================================================================
# TIER 1: GUARANTEED FULL-ROSTER COVERAGE (ALL 134 MEMBERS)
# Every single one of the 134 members gets:
#   (A) Affiliation / Generation / Sub-unit MCQ
#   (B) Appearance / Visual Characteristic MCQ (or Hair/Eye/Visual-to-Member)
#   (C) Lore / Profile / Name Mapping Question (mix of MCQ & Short-Answer QA)
# ============================================================================

ALL_GENS = sorted({m["generation"] for m in MEMBERS if m["branch"] == "VirtuaReal Project" and m["generation"]},
                  key=lambda g: int(re.match(r"(\d+)", g).group(1)))

# --- (A) Affiliation & Generation MCQ for ALL 134 members ---
for idx, m in enumerate(MEMBERS):
    if m["branch"] == "VirtuaReal Project" and m["generation"]:
        gen = m["generation"]
        gen_num = int(re.match(r"(\d+)", gen).group(1))
        # Pick 3 nearby/plausible wrong generations
        nearby = [g for g in ALL_GENS if g != gen and abs(int(re.match(r"(\d+)", g).group(1)) - gen_num) <= 5]
        if len(nearby) < 3:
            nearby = [g for g in ALL_GENS if g != gen]
        wrong_gens = RNG.sample(nearby, 3)
        q_text = f"虚拟艺人 {member_label(m)} 隶属于 VirtuaReal Project 的哪一期生？"
        exp = f"{member_label(m)} 隶属于 VirtuaReal Project {gen}" + (f"（组合：{m['unit']}）" if m["unit"] else "") + f"，出道时间为 {m['debut_date'] or '未知'}。"
        item = make_mcq(
            next_id(), "affiliation_generation", base_difficulty(m),
            [m], q_text, gen, wrong_gens, exp, source="vrp.moe; zh.wikipedia.org"
        )
        if item:
            questions.append(item)
    else:
        # Star or Link member: test exact branch / sub-unit affiliation
        if m["branch"] == "VirtuaReal Star":
            correct = "VirtuaReal Star"
            distractors = ["VirtuaReal Project 本部", "VirtuaReal Link（登乐V计划）", "VirtuaReal Link（四禧丸子）"]
            q_text = f"以下关于虚拟艺人 {member_label(m)} 在 VirtuaReal 企划中所属分支的表述，哪一项是正确的？"
            exp = f"{member_label(m)} 隶属于 VirtuaReal Star 分支（面向知名创作者/艺人的合作企划）。"
        elif m["unit"] in ("超V学园", "四禧丸子", "JRM Project"):
            correct = f"VirtuaReal Link（{m['unit']}）"
            other_units = [u for u in ["超V学园", "四禧丸子", "JRM Project", "登乐V计划（非JRM）"] if u != m["unit"]]
            distractors = [f"VirtuaReal Link（{other_units[0]}）", f"VirtuaReal Link（{other_units[1]}）", "VirtuaReal Star"]
            q_text = f"虚拟艺人 {member_label(m)} 加入 VirtuaReal 时所属的分支与原属团体/企划是哪一项？"
            exp = f"{member_label(m)} 通过 {m['unit']} 隶属于 VirtuaReal Link。"
        elif m["generation"] == "登乐V计划":
            correct = "VirtuaReal Link（登乐V计划出身）"
            distractors = ["VirtuaReal Star", "VirtuaReal Link（超V学园）", "VirtuaReal Link（四禧丸子）"]
            q_text = f"虚拟艺人 {member_label(m)} 隶属于 VirtuaReal 的哪一个分支企划？"
            exp = f"{member_label(m)} 是《登乐V计划》出身，加入 VirtuaReal Link。"
        else:
            correct = "VirtuaReal Link"
            distractors = ["VirtuaReal Star", "VirtuaReal Project（一期生）", "VirtuaReal Project（十期生）"]
            q_text = f"虚拟艺人 {member_label(m)} 隶属于 VirtuaReal 的哪一个分支企划？"
            exp = f"{member_label(m)} 隶属于 VirtuaReal Link（出道/加入时间：{m['debut_date'] or '未知'}）。"
        item = make_mcq(
            next_id(), "affiliation_generation", base_difficulty(m),
            [m], q_text, correct, distractors, exp, source="vrp.moe; zh.wikipedia.org"
        )
        if item:
            questions.append(item)


# --- (B) Appearance & Visual Characteristics for ALL 134 members ---
# Alternate between:
#   B1: Given masked detailed appearance description -> identify the member (MCQ)
#   B2: Given member -> identify hair color + eye color combination (MCQ, strictly unique among options!)
for idx, m in enumerate(MEMBERS):
    app = m["appearance"]
    desc_zh = app.get("description_zh")
    desc_en = app.get("description_en")
    hair = app.get("hair_color")
    eye = app.get("eye_color")
    tags = app.get("visual_tags") or []

    # Decide question style (mix of appearance->member and member->hair/eye)
    use_visual_to_member = (idx % 3 != 2) and (bool(desc_zh) or (bool(desc_en) and len(desc_en) >= 70))

    if use_visual_to_member:
        if desc_zh:
            # Remove real_person_note sentences from appearance_zh to keep it visual
            vis_text = re.sub(r"中之人公开[^。]*。", "", desc_zh)
            vis_text = re.sub(r"后更名为[^。]*。", "", vis_text)
            vis_text = re.sub(r"形象设计为[^。]*。", "", vis_text)
            vis_text = mask_member_names(vis_text, m)
            vis_snip = clean_snippet(vis_text, 170)
            q_text = f"以下虚拟形象外观描述对应的是哪一位 VirtuaReal 成员？\n「{vis_snip}」"
        else:
            vis_text = mask_member_names(desc_en, m)
            vis_snip = clean_snippet(vis_text, 220)
            q_text = f"根据以下 VirtuaReal 成员的默认虚拟形象外观描述（英文维基资料），判断该描述对应的是哪一位成员？\n\"{vis_snip}\""
        # Distractors: same gender & preferably different hair color so there's zero visual confusion
        cands = sample_other_members(
            {m["id"]},
            predicate=lambda x: (x["appearance"]["hair_color"] != hair) or (x["appearance"]["eye_color"] != eye),
            k=3,
            prefer_same_branch=m["branch"],
            prefer_same_gender=m["gender"],
        )
        if len(cands) == 3:
            exp = f"该形象描述对应 {member_label(m)}（发色：{hair or '未知'}，瞳色：{eye or '未知'}）。"
            item = make_mcq(
                next_id(), "appearance_visual", base_difficulty(m),
                [m], q_text, member_label(m), [member_label(x) for x in cands],
                exp, source="virtualyoutuber.fandom.com; moegirl.org.cn"
            )
            if item:
                questions.append(item)
                continue

    # Fallback / B2: Member -> Hair + Eye Color MCQ
    if hair and eye:
        correct_combo = f"发色：{hair}；瞳色：{eye}"
        # Sample 3 genuinely distinct hair+eye combos from other VirtuaReal members
        other_combos = []
        seen_c = {(hair, eye)}
        pool = [x for x in MEMBERS if x["id"] != m["id"] and x["appearance"]["hair_color"] and x["appearance"]["eye_color"]]
        RNG.shuffle(pool)
        for x in pool:
            hc, ec = x["appearance"]["hair_color"], x["appearance"]["eye_color"]
            # Ensure both hair and eye aren't overly similar substrings
            if (hc, ec) not in seen_c and hc != hair:
                seen_c.add((hc, ec))
                other_combos.append(f"发色：{hc}；瞳色：{ec}")
            if len(other_combos) == 3:
                break
        q_text = f"VirtuaReal 成员 {member_label(m)} 默认初始形象的发色与瞳色搭配最符合以下哪一项？"
        exp = f"{member_label(m)} 的默认形象特征为发色 {hair}、瞳色 {eye}" + (f"，常见视觉标签包括：{'、'.join(tags[:4])}。" if tags else "。")
        item = make_mcq(
            next_id(), "appearance_visual", base_difficulty(m, extra_hard=(m["id"] not in ICONIC_IDS)),
            [m], q_text, correct_combo, other_combos, exp,
            source="virtualyoutuber.fandom.com; moegirl.org.cn"
        )
        if item:
            questions.append(item)
    else:
        # e.g. mitsuri (has hair_color + description_en)
        vis_text = mask_member_names(desc_en or desc_zh, m)
        vis_snip = clean_snippet(vis_text, 220)
        cands = sample_other_members({m["id"]}, k=3, prefer_same_branch=m["branch"], prefer_same_gender=m["gender"])
        q_text = f"根据以下 VirtuaReal 成员的默认虚拟形象外观描述，判断该描述对应的是哪一位成员？\n\"{vis_snip}\""
        item = make_mcq(
            next_id(), "appearance_visual", base_difficulty(m),
            [m], q_text, member_label(m), [member_label(x) for x in cands],
            f"该形象描述对应 {member_label(m)}。", source="virtualyoutuber.fandom.com"
        )
        if item:
            questions.append(item)


# --- (C) Identity/Lore & Profile Questions for ALL 134 members ---
# Every member gets a lore-to-member OR name-mapping OR profile-attribute question!
for idx, m in enumerate(MEMBERS):
    bio = m.get("bio_zh") or ""
    masked_bio = mask_member_names(bio, m)
    # Verify bio is rich enough (>40 chars) and doesn't leak name
    bio_ok = len(masked_bio) >= 40 and (m["name_cn"] not in masked_bio) and (m["name_en"].lower() not in masked_bio.lower())

    if idx % 3 == 0 and bio_ok:
        # Lore -> Member Short-Answer QA (tests pure open-ended recall!)
        snip = clean_snippet(masked_bio, 180)
        q_text = f"请根据以下 VirtuaReal 官方角色设定简介，写出该成员的中文名（或英文艺名）：\n「{snip}」"
        exp = f"该设定属于 {m['branch']}" + (f" {m['generation']}" if m["generation"] else "") + f" 成员 {member_label(m)}。"
        questions.append(make_qa(
            next_id(), "identity_lore", base_difficulty(m, extra_hard=(m["id"] not in ICONIC_IDS)),
            [m], q_text, m["name_cn"], acceptable_member_answers(m), exp, source="vrp.moe; vrp.live"
        ))
    elif bio_ok:
        # Lore -> Member MCQ
        snip = clean_snippet(masked_bio, 180)
        cands = sample_other_members({m["id"]}, k=3, prefer_same_branch=m["branch"], prefer_same_gender=m["gender"])
        q_text = f"以下官方角色背景设定对应的是哪一位 VirtuaReal 成员？\n「{snip}」"
        exp = f"该背景设定属于 {member_label(m)}（{m['branch']}" + (f" / {m['generation']}" if m["generation"] else "") + "）。"
        item = make_mcq(
            next_id(), "identity_lore", base_difficulty(m),
            [m], q_text, member_label(m), [member_label(x) for x in cands],
            exp, source="vrp.moe; vrp.live"
        )
        if item:
            questions.append(item)
    else:
        # Fallback: English <-> Chinese Name Mapping QA
        q_text = f"VirtuaReal 成员「{m['name_cn']}」对应的官方英文艺名（罗马音/拉丁拼写）是什么？"
        questions.append(make_qa(
            next_id(), "name_mapping", base_difficulty(m),
            [m], q_text, m["name_en"], [m["name_en"], m["name_en"].lower()],
            f"{m['name_cn']} 的官方英文艺名为 {m['name_en']}。", source="vrp.moe"
        ))


# ============================================================================
# TIER 2: TARGETED MULTI-DIMENSIONAL DEPTH & BREADTH QUESTIONS
# Add ~100 high-signal questions across:
#   - name_mapping (EN -> CN / CN -> EN)
#   - profile_attributes (birthday, species/identity, slogan)
#   - creator_community (illustrator, fan_name, oshi_mark, real_person_note)
#   - cross_member_reasoning (同期生, 同分支/异常剔除, 全社特色)
# ============================================================================

# 2.1 Name Mapping (25 items: 15 MCQ + 10 QA across diverse eras)
nm_pool = [m for m in MEMBERS if m["name_cn"].lower() != m["name_en"].lower()]
RNG.shuffle(nm_pool)
for i, m in enumerate(nm_pool[:25]):
    if i < 15:
        cands = sample_other_members({m["id"]}, k=3, prefer_same_branch=m["branch"])
        q_text = f"VirtuaReal 成员的英文艺名「{m['name_en']}」对应的官方中文名是哪一位？"
        item = make_mcq(
            next_id(), "name_mapping", base_difficulty(m),
            [m], q_text, m["name_cn"], [x["name_cn"] for x in cands],
            f"英文艺名 {m['name_en']} 对应的 VirtuaReal 成员是 {m['name_cn']}（{m['branch']}{' ' + m['generation'] if m['generation'] else ''}）。",
            source="vrp.moe"
        )
        if item:
            questions.append(item)
    else:
        q_text = f"请写出 VirtuaReal 成员「{m['name_cn']}」（{m['branch']}{' ' + m['generation'] if m['generation'] else ''}）的官方英文艺名。"
        questions.append(make_qa(
            next_id(), "name_mapping", base_difficulty(m),
            [m], q_text, m["name_en"], [m["name_en"], m["name_en"].split()[-1]],
            f"{m['name_cn']} 的官方英文艺名为 {m['name_en']}。", source="vrp.moe"
        ))

# 2.2 Profile Attributes: Birthday (15 MCQ) + Species/Identity (15 MCQ/QA) + Slogan (10 QA)
bday_pool = [m for m in MEMBERS if m.get("birthday") and re.search(r"\d+月\d+日", m["birthday"])]
RNG.shuffle(bday_pool)
for m in bday_pool[:15]:
    bday = m["birthday"]
    other_bdays = list({x["birthday"] for x in bday_pool if x["birthday"] != bday})
    wrong_b = RNG.sample(other_bdays, 3)
    q_text = f"VirtuaReal 成员 {member_label(m)} 的官方设定生日是哪一天？"
    item = make_mcq(
        next_id(), "profile_attributes", "hard" if m["id"] not in ICONIC_IDS else "medium",
        [m], q_text, bday, wrong_b,
        f"{member_label(m)} 的官方设定生日为 {bday}" + (f"（{m['zodiac']}）" if m["zodiac"] else "") + "。",
        source="vrp.moe; vrp.live"
    )
    if item:
        questions.append(item)

# Distinctive species/identity (exclude plain "人类" / "汉族" to keep interesting and unambiguous)
spec_pool = [
    m for m in MEMBERS
    if m.get("species_or_identity")
    and m["species_or_identity"] not in ("人类", "汉族", "人", "人类（Homo sapiens）", "人 Homo sapiens", "未知")
    and len(m["species_or_identity"]) >= 2
]
RNG.shuffle(spec_pool)
for i, m in enumerate(spec_pool[:15]):
    sp = m["species_or_identity"]
    # Pick 3 distractors with completely different species
    other_sp = list({x["species_or_identity"] for x in spec_pool if x["species_or_identity"] != sp and sp not in x["species_or_identity"] and x["species_or_identity"] not in sp})
    if len(other_sp) >= 3:
        q_text = f"在官方档案设定中，VirtuaReal 成员 {member_label(m)} 的种族或身份设定是什么？"
        item = make_mcq(
            next_id(), "profile_attributes", base_difficulty(m),
            [m], q_text, sp, RNG.sample(other_sp, 3),
            f"根据官方档案，{member_label(m)} 的种族/身份设定为「{sp}」。",
            source="vrp.moe; vrp.live"
        )
        if item:
            questions.append(item)

# Slogan -> Member (10 Short-Answer QA for iconic/distinctive slogans without name leakage)
slogan_pool = [
    m for m in MEMBERS
    if m.get("slogan") and len(m["slogan"]) >= 6
    and mask_member_names(m["slogan"], m) == m["slogan"]
]
RNG.shuffle(slogan_pool)
for m in slogan_pool[:10]:
    q_text = f"哪一位 VirtuaReal 成员的官方个人标语/口号是「{m['slogan']}」？（写出中文名或英文艺名）"
    questions.append(make_qa(
        next_id(), "profile_attributes", "hard" if m["id"] not in ICONIC_IDS else "medium",
        [m], q_text, m["name_cn"], acceptable_member_answers(m),
        f"「{m['slogan']}」是 {member_label(m)} 的官方标语。", source="vrp.live; vrp.moe"
    ))

# 2.3 Creator & Community: Illustrator (12 MCQ), Fan Name (15 QA/MCQ), Oshi Mark (8 MCQ)
ill_pool = [m for m in MEMBERS if m.get("illustrator") and len(m["illustrator"]) >= 2 and "http" not in m["illustrator"]]
RNG.shuffle(ill_pool)
for m in ill_pool[:12]:
    ill = m["illustrator"].split("/")[0].strip()
    other_ills = list({x["illustrator"].split("/")[0].strip() for x in ill_pool if x["illustrator"].split("/")[0].strip() != ill})
    if len(other_ills) >= 3:
        q_text = f"VirtuaReal 成员 {member_label(m)} 的初始形象设计画师（妈妈）是以下哪一位？"
        item = make_mcq(
            next_id(), "creator_community", "hard",
            [m], q_text, ill, RNG.sample(other_ills, 3),
            f"{member_label(m)} 的初始形象设计画师为 {ill}。",
            source="virtualyoutuber.fandom.com; moegirl.org.cn"
        )
        if item:
            questions.append(item)

fan_pool = [m for m in MEMBERS if m.get("fan_name") and len(m["fan_name"]) >= 2 and "Previously" not in m["fan_name"]]
RNG.shuffle(fan_pool)
for i, m in enumerate(fan_pool[:15]):
    fn = m["fan_name"].split("/")[0].strip()
    # Strip English parenthetical translation if present for cleaner Chinese fan name
    fn_clean = re.sub(r"\s*\([A-Za-z0-9 ,.'-]+\)", "", fn).strip() or fn
    if i < 9:
        other_fns = []
        for x in fan_pool:
            if x["id"] == m["id"]:
                continue
            xf = re.sub(r"\s*\([A-Za-z0-9 ,.'-]+\)", "", x["fan_name"].split("/")[0].strip()).strip()
            if xf and xf != fn_clean and xf not in other_fns:
                other_fns.append(xf)
        if len(other_fns) >= 3:
            q_text = f"VirtuaReal 成员 {member_label(m)} 的粉丝名称（或粉丝牌名称）是以下哪一项？"
            item = make_mcq(
                next_id(), "creator_community", base_difficulty(m),
                [m], q_text, fn_clean, RNG.sample(other_fns, 3),
                f"{member_label(m)} 的粉丝名/粉丝牌为「{fn_clean}」。",
                source="virtualyoutuber.fandom.com; moegirl.org.cn"
            )
            if item:
                questions.append(item)
    else:
        q_text = f"VirtuaReal 成员 {member_label(m)} 的粉丝通常被称为什么（或直播间粉丝勋章名是什么）？"
        acc = [fn_clean, fn] + [p.strip() for p in m["fan_name"].split("/") if p.strip()]
        questions.append(make_qa(
            next_id(), "creator_community", base_difficulty(m, extra_hard=(m["id"] not in ICONIC_IDS)),
            [m], q_text, fn_clean, acc,
            f"{member_label(m)} 的粉丝名/粉丝牌为「{fn_clean}」。",
            source="virtualyoutuber.fandom.com; moegirl.org.cn"
        ))

# 2.4 Cross-Member & Structural Reasoning (25 items: 同期生, 异常剔除, 特色/全社知识)
# 2.4a Batchmate identification (12 MCQ)
by_gen = defaultdict(list)
for m in MEMBERS:
    if m["branch"] == "VirtuaReal Project" and m["generation"]:
        by_gen[m["generation"]].append(m)

multi_gens = [g for g, ms in by_gen.items() if len(ms) >= 2]
RNG.shuffle(multi_gens)
for g in multi_gens[:12]:
    ms = by_gen[g]
    pair = RNG.sample(ms, 2)
    a, b = pair[0], pair[1]
    wrongs = sample_other_members(
        {x["id"] for x in ms},
        predicate=lambda x: x["branch"] == "VirtuaReal Project",
        k=3
    )
    q_text = f"以下哪一位 VirtuaReal 成员与 {member_label(a)} 是同期生（同属 {g}）？"
    item = make_mcq(
        next_id(), "cross_member_reasoning", base_difficulty(a),
        [a, b], q_text, member_label(b), [member_label(w) for w in wrongs],
        f"{member_label(a)} 与 {member_label(b)} 均为 VirtuaReal Project {g} 成员（同期全员：{'、'.join(x['name_cn'] for x in ms)}）。",
        source="vrp.moe; zh.wikipedia.org"
    )
    if item:
        questions.append(item)

# 2.4b Odd-one-out generation/group questions (8 MCQ)
big_groups = [
    ("VirtuaReal Star", [m for m in MEMBERS if m["branch"] == "VirtuaReal Star"]),
    ("四禧丸子（VirtuaReal Link）", [m for m in MEMBERS if m["unit"] == "四禧丸子"]),
    ("超V学园（VirtuaReal Link）", [m for m in MEMBERS if m["unit"] == "超V学园"]),
    ("VirtuaReal Project 六期生", by_gen["6期生"]),
    ("VirtuaReal Project 八期生", by_gen["8期生"]),
    ("VirtuaReal Project 十四期生", by_gen["14期生"]),
    ("VirtuaReal Project 二十期生", by_gen["20期生"]),
    ("VirtuaReal Project 二十七期生", by_gen["27期生"]),
]
for gname, ms in big_groups:
    if len(ms) >= 3:
        in_group = RNG.sample(ms, 3)
        intruder = sample_other_members({x["id"] for x in ms}, k=1)[0]
        q_text = f"以下四位 VirtuaReal 成员中，哪一位【不属于】{gname}？"
        exp = f"{member_label(intruder)} 属于 {intruder['branch']}" + (f" {intruder['generation']}" if intruder["generation"] else "") + f"，不属于 {gname}；其余三位均属于 {gname}。"
        item = make_mcq(
            next_id(), "cross_member_reasoning", "medium",
            [intruder] + in_group, q_text, member_label(intruder), [member_label(x) for x in in_group],
            exp, source="vrp.moe; zh.wikipedia.org"
        )
        if item:
            questions.append(item)

# 2.4c Curated VirtuaReal Milestone / Special Facts Short-Answer QA (10 items)
curated_qa = [
    (
        "cross_member_reasoning", "medium", ["melody"],
        "在 VirtuaReal Project 截至 2026 年的 28 期成员中，哪一期生是唯一一期“单人出道”的期数？该成员的中文名是什么？",
        "24期生，泽音",
        ["24期生 泽音", "二十四期生 泽音", "二十四期生，泽音", "泽音", "Melody", "24期 泽音"],
        "VirtuaReal Project 二十四期生（2025年1月17日出道）仅泽音（Melody）一人出道，是唯一单人出道的一期。",
        "vrp.moe; zh.moegirl.org.cn"
    ),
    (
        "creator_community", "easy", ["nanako"],
        "VirtuaReal Star 成员菜菜子（Nanako）公开的中之人是哪位中国大陆著名演员？",
        "蔡明",
        ["蔡明", "蔡明老师"],
        "菜菜子（Nanako）是中国大陆著名演员蔡明的官方虚拟艺人形象。",
        "zh.wikipedia.org; zh.moegirl.org.cn"
    ),
    (
        "creator_community", "medium", ["sakura-haruka"],
        "VirtuaReal Star 成员樱樱火（Sakura Haruka）公开的中之人是哪位 Bilibili 知名主持人/视频创作者？",
        "软软冰",
        ["软软冰"],
        "樱樱火（Sakura Haruka）是 Bilibili 知名主持人、视频创作者软软冰的虚拟形象。",
        "zh.wikipedia.org; zh.moegirl.org.cn"
    ),
    (
        "creator_community", "hard", ["ureme"],
        "VirtuaReal Star 成员幽乐咩（Ureme）公开的中之人是哪位配音演员（也是 B 站看板娘 22 的配音）？",
        "幽舞越山",
        ["幽舞越山", "张幽舞", "CV幽舞越山"],
        "幽乐咩（Ureme）是配音演员幽舞越山（张幽舞）的虚拟形象。",
        "zh.wikipedia.org; zh.moegirl.org.cn"
    ),
    (
        "cross_member_reasoning", "easy", ["eine", "ruki"],
        "VirtuaReal Project 2019 年 5 月推出的首批“一期生”共有哪两位成员？（写出中文名）",
        "艾因、琉绮",
        ["艾因、琉绮", "艾因 琉绮", "琉绮、艾因", "艾因和琉绮", "Eine、Ruki"],
        "VirtuaReal Project 一期生共有两位成员：艾因（Eine）与琉绮（Ruki）。",
        "vrp.moe; zh.wikipedia.org"
    ),
    (
        "cross_member_reasoning", "medium", ["bekki", "lian", "queenie", "yoyi"],
        "2024 年 12 月 31 日整体加入 VirtuaReal Link 的 3D 虚拟偶像女团“四禧丸子”由哪四位成员组成？（写出中文名）",
        "恬豆、梨安、沐霂、又一",
        ["恬豆、梨安、沐霂、又一", "沐霂、恬豆、梨安、又一", "恬豆 梨安 沐霂 又一", "恬豆、梨安、沐霖、又一"],
        "四禧丸子由恬豆（Bekki）、梨安（Lian）、沐霂（Queenie）与又一（Yoyi）四位成员组成。",
        "vrp.moe; zh.moegirl.org.cn"
    ),
    (
        "cross_member_reasoning", "hard", ["mizuki", "ayumi", "richi", "garu", "kurau", "hajime", "mikoto", "urushiha"],
        "VirtuaReal Project 二十期生原本以哪两个四人小组合的名义企划出道？",
        "Kismet 与 INTRO",
        ["Kismet、INTRO", "Kismet和INTRO", "Kismet 与 INTRO", "Kismet, Intro", "Kismet INTRO"],
        "二十期生分为 Kismet（弥月、入福步、离枝、月沢）与 INTRO（库拉乌、晴一、蜜言、漆羽）两个组合。",
        "zh.wikipedia.org; zh.moegirl.org.cn"
    ),
    (
        "cross_member_reasoning", "hard", ["chuchu", "sumire", "viridis", "komichi"],
        "截至 2026 年底，VirtuaReal Project 二十八期生由哪四位成员组成？（写出中文名）",
        "灯羽啾、枝堇、小松绿、四时小路",
        ["羽啾、枝堇、小松绿、四时小路", "灯羽啾、枝堇、小松绿、四时小路", "小松绿、四时小路、羽啾、枝堇"],
        "VirtuaReal Project 二十八期生（2026年8月出道）成员为灯羽啾/羽啾（Chu2u）、枝堇（Sumire）、小松绿（Viridis）与四时小路（Komichi）。",
        "vrp.moe; zh.moegirl.org.cn"
    ),
    (
        "appearance_visual", "easy", ["nanami"],
        "VirtuaReal Project 二期生七海（Nana7mi）的经典默认初始立绘身穿以哪种海洋动物为头套造型的连帽卫衣？",
        "鲨鱼",
        ["鲨鱼", "鲨鱼连帽衫", "鲨鱼卫衣", "shark"],
        "七海（Nana7mi）默认初始形象为棕色长发、身穿鲨鱼头造型连帽卫衣的少女。",
        "virtualyoutuber.fandom.com"
    ),
    (
        "cross_member_reasoning", "medium", ["milky-green"],
        "2025 年 12 月 28 日加入 VirtuaReal Link、人设是在“Laplace”花店打工且养着布偶猫店长“坚果”的虚拟艺人是谁？",
        "明前奶绿",
        ["明前奶绿", "Milky Green", "奶绿"],
        "明前奶绿（Milky Green）于 2025 年 12 月 28 日加入 VirtuaReal Link。",
        "vrp.moe; zh.moegirl.org.cn"
    ),
    (
        "cross_member_reasoning", "hard", ["lynn", "eli"],
        "在 VirtuaReal Link 原属“超V学园”的四位成员中，哪两位在角色设定上是双胞胎姐妹？",
        "林伊与林玲",
        ["林伊、林玲", "林玲、林伊", "林伊和林玲", "Eli、Lynn"],
        "超V学园中林伊（Eli，学号01）是姐姐，林玲（Lynn，学号00）是双胞胎妹妹。",
        "zh.moegirl.org.cn"
    ),
    (
        "appearance_visual", "medium", ["viridis"],
        "VirtuaReal Project 二十八期生小松绿（Viridis）的初始立绘头顶棕色贝雷帽上，有一个常被调侃的标志性食物装饰是什么？",
        "荷包蛋（煎蛋）",
        ["荷包蛋", "煎蛋", "太阳蛋", "荷包蛋（煎蛋）"],
        "小松绿（Viridis）官方简介及立绘中，其贝雷帽顶部有一个荷包蛋（煎蛋）造型装饰。",
        "vrp.moe; zh.moegirl.org.cn"
    ),
    (
        "cross_member_reasoning", "medium", ["pako", "nagisa", "hihi", "yukisyo"],
        "VirtuaReal Project 二十一期生（帕可、米汀、向阳、雪烛）四人的同期组合名称是什么？",
        "On the Trip",
        ["On the Trip", "OntheTrip"],
        "二十一期生帕可、米汀、向阳、雪烛的官方组合名称为 On the Trip。",
        "zh.moegirl.org.cn"
    ),
    (
        "identity_lore", "easy", ["aza"],
        "VirtuaReal Project 六期生阿萨（Aza）的默认形象带有尖耳与黑色恶魔尾巴，他的发色与挑染色是什么？",
        "金色短发配蓝绿色挑染",
        ["金色配蓝绿色挑染", "金发蓝绿挑染", "金色、蓝绿色", "金发"],
        "阿萨（Aza）默认形象为金色短发配蓝绿色挑染、蓝粉瞳色，戴耳麦式尖耳装饰并有黑色恶魔尾。",
        "virtualyoutuber.fandom.com"
    ),
    (
        "cross_member_reasoning", "hard", ["yousa", "hanser"],
        "在 VirtuaReal Star 的 6 位成员中，哪两位知名音乐人/配音员在 2023–2024 年合约到期后先后退出了企划？",
        "泠鸢yousa 与 hanser",
        ["泠鸢yousa、hanser", "泠鸢、hanser", "泠鸢yousa和hanser", "泠鸢与hanser", "hanser、泠鸢yousa"],
        "泠鸢yousa（2023年7月）与 hanser（2023年12月/2024年3月）在合约到期后先后退出 VirtuaReal Star。",
        "zh.wikipedia.org; vrp.moe"
    ),
]

for dim, diff, mids, q_txt, ans, acc, exp, src in curated_qa:
    ml = [BY_ID[i] for i in mids]
    questions.append(make_qa(next_id(), dim, diff, ml, q_txt, ans, acc, exp, source=src))

# Verify 100% member coverage & trim/check exact count
covered_ids = set()
for q in questions:
    for mid in q["target_member_ids"]:
        covered_ids.add(mid)

missing_cov = set(BY_ID.keys()) - covered_ids
assert not missing_cov, f"Uncovered members: {missing_cov}"

# Compute benchmark statistics
stats = {
    "total_questions": len(questions),
    "unique_members_covered": len(covered_ids),
    "total_members_in_dataset": len(MEMBERS),
    "member_coverage_rate": round(len(covered_ids) / len(MEMBERS), 4),
    "by_question_type": dict(Counter(q["question_type"] for q in questions)),
    "by_dimension": dict(Counter(q["dimension"] for q in questions)),
    "by_difficulty": dict(Counter(q["difficulty"] for q in questions)),
    "by_branch": dict(Counter(q["target_branch"] for q in questions)),
    "by_status": dict(Counter(q["target_status"] for q in questions)),
}

# Re-number cleanly by shuffled-but-deterministic order or grouped? Keep structured IDs VRB-0001..VRB-NNNN
bench_obj = {
    "benchmark_name": "VirtuaReal-Bench (VR-Bench)",
    "version": "1.0.0",
    "as_of_date": "2026-12-22",
    "purpose": "Evaluate LLM knowledge breadth across all 134 VirtuaReal virtual artists (Project 1st–28th Gen, Star, Link; both active and historical/graduated members), covering affiliation, visual appearance, lore, profile attributes, creators/community, and cross-member reasoning.",
    "statistics": stats,
    "questions": questions,
}

with open(f"{BENCH_DIR}/virtuareal_bench.json", "w", encoding="utf-8") as f:
    json.dump(bench_obj, f, ensure_ascii=False, indent=2)

with open(f"{BENCH_DIR}/virtuareal_bench.jsonl", "w", encoding="utf-8") as f:
    for q in questions:
        f.write(json.dumps(q, ensure_ascii=False) + "\n")

with open(f"{BENCH_DIR}/virtuareal_bench_mcq.jsonl", "w", encoding="utf-8") as f:
    for q in questions:
        if q["question_type"] == "multiple_choice":
            f.write(json.dumps(q, ensure_ascii=False) + "\n")

with open(f"{BENCH_DIR}/virtuareal_bench_qa.jsonl", "w", encoding="utf-8") as f:
    for q in questions:
        if q["question_type"] == "short_answer":
            f.write(json.dumps(q, ensure_ascii=False) + "\n")

csv_fields = [
    "id", "question_type", "dimension", "difficulty", "target_branch",
    "target_generation", "target_status", "target_member_names",
    "question", "option_A", "option_B", "option_C", "option_D",
    "answer", "answer_text", "explanation", "evidence_source"
]
with open(f"{BENCH_DIR}/virtuareal_bench.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=csv_fields)
    w.writeheader()
    for q in questions:
        opts = q.get("options") or {}
        w.writerow({
            "id": q["id"],
            "question_type": q["question_type"],
            "dimension": q["dimension"],
            "difficulty": q["difficulty"],
            "target_branch": q["target_branch"],
            "target_generation": q["target_generation"] or "",
            "target_status": q["target_status"],
            "target_member_names": "、".join(q["target_member_names"]),
            "question": q["question"],
            "option_A": opts.get("A", ""),
            "option_B": opts.get("B", ""),
            "option_C": opts.get("C", ""),
            "option_D": opts.get("D", ""),
            "answer": q["answer"],
            "answer_text": q["answer_text"],
            "explanation": q["explanation"],
            "evidence_source": q["evidence_source"],
        })

print(json.dumps(stats, ensure_ascii=False, indent=2))
