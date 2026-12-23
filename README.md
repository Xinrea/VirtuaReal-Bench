# VirtuaReal-Bench (VR-Bench)

[![Leaderboard](https://img.shields.io/badge/Leaderboard-GitHub%20Pages-1e4fd6)](https://xinrea.cn/VirtuaReal-Bench/)
[![Version](https://img.shields.io/badge/Version-v1.1-141416)](https://github.com/Xinrea/VirtuaReal-Bench)
[![Members](https://img.shields.io/badge/Coverage-134%2F134%20(100%25)-0d7a6f)](data/virtuareal_members.json)
[![Questions](https://img.shields.io/badge/Questions-763%20(528%20Text%20%2B%20235%20MM)-b45309)](benchmark/virtuareal_bench_full.jsonl)

> **在线排行榜（GitHub Pages）**：https://xinrea.cn/VirtuaReal-Bench/  
> **数据截至时间**：**2026-12-22**  
> **覆盖范围**：**VirtuaReal 全部 134 位成员（100% 全员覆盖）**，涵盖 VirtuaReal Project（1–28 期生，100 人）、VirtuaReal Star（6 人）与 VirtuaReal Link（28 人，含超V学园、登乐V计划、JRM Project、四禧丸子及 2025 年底加入的明前奶绿），囊括全部在籍及历史毕业、停止活动、退出与解约成员。

**VirtuaReal-Bench (VR-Bench)** 是一个面向大语言模型（LLM）与多模态大模型（VLM）的**垂直领域长尾知识广度评测基准**。全套评测集共 **763 题**（**528 道纯文本题 + 235 道视觉多模态题**），涵盖 10 项知识与视觉能力维度，并通过自动化脱敏审计实现 **0 姓名泄露、0 重复题干、0 维基标记残留**（Oracle 自检 763/763 = 100%）。

---

## 排行榜概览（Leaderboard Snapshot）

完整交互式榜单（含 10 维度对比、2019–2026 出道年份曲线与真题多模型作答预览）请访问：👉 **[https://xinrea.cn/VirtuaReal-Bench/](https://xinrea.cn/VirtuaReal-Bench/)**

| Rank | Model | Overall (763) | Text (528) | Multimodal (235) | MCQ | Short-Answer | Member Recall (134) | Member Mastery (134) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | **Kimi K3.1 Pro** (`moonshotai/kimi-k3.1-pro`) | **61.47%** (469/763) | **57.01%** | **71.49%** | **65.29%** | **43.70%** | 97.76% (131/134) | **5.22%** (7/134) |
| **2** | **Gemini 4 Carbon** (`google/gemini-4-carbon`) | **49.80%** (380/763) | 48.67% | 52.34% | 54.62% | 27.41% | **98.51%** (132/134) | 2.24% (3/134) |
| **3** | **Gemini 4 Neon** (`google/gemini-4-neon`) | **46.92%** (358/763) | 48.48% | 43.40% | 51.27% | 26.67% | 97.76% (131/134) | **5.22%** (7/134) |
| **4** | **Gemini 4 Hydrogen** (`google/gemini-4-hydrogen`) | **45.22%** (345/763) | 46.02% | 43.40% | 50.16% | 22.22% | 94.78% (127/134) | 1.49% (2/134) |
| **5** | **Claude Opus 5.6** (`anthropic/claude-opus-5.6`) | **43.38%** (331/763) | 44.13% | 41.70% | 46.34% | 29.63% | 94.03% (126/134) | 2.24% (3/134) |
| **6** | **Seed 2.1 Turbo** (`bytedance-seed/seed-2-1-turbo`) | **42.33%** (323/763) | 41.48% | 44.26% | 45.86% | 25.93% | 95.52% (128/134) | 2.99% (4/134) |
| **7** | **GPT-6.3 Astra** (`openai/gpt-6.3-astra`) | **42.07%** (321/763) | 41.86% | 42.55% | 46.97% | 19.26% | 93.28% (125/134) | 2.24% (3/134) |
| **8** | **Gemini Helium** (`google/gemini-helium`) | **40.63%** (310/763) | 41.29% | 39.15% | 44.43% | 22.96% | 92.54% (124/134) | 2.24% (3/134) |
| **9** | **DeepSeek V4.1 Flash 1214** (`deepseek/deepseek-v4.1-flash-1214`) | **35.52%** (271/763) | 36.55% | 33.19% | 39.65% | 16.30% | 89.55% (120/134) | 0.75% (1/134) |
| **10** | **MiniMax M4** (`minimax/minimax-m4`) | **33.68%** (257/763) | 33.33% | 34.47% | 38.69% | 10.37% | 88.06% (118/134) | 0.00% (0/134) |
| **11** | **GLM 5.4** (`z-ai/glm-5.4`) | **33.55%** (256/763) | 35.98% | 28.09% | 38.38% | 11.11% | 93.28% (125/134) | 0.00% (0/134) |
| **12** | **GLM 5.3 Flash** (`z-ai/glm-5.3-flash`) | **32.11%** (245/763) | 32.77% | 30.64% | 37.10% | 8.89% | 89.55% (120/134) | 0.00% (0/134) |
| `T` | **DeepSeek V4 Pro 0813** (`deepseek/deepseek-v4-pro-0813`, Text-only) | 34.28% *(528)* | 34.28% | N/A | 34.66% | 32.67% | 80.60% (108/134) | 2.24% (3/134) |
| — | Random Baseline (`seed=42`) | 19.53% (149/763) | 19.13% | 20.43% | 23.73% | 0.00% | 73.13% (98/134) | 0.00% (0/134) |

---

## 目录结构

```text
VirtuaReal-Bench/
├── README.md
├── docs/                                   # GitHub Pages 静态排行榜网页
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── data/
│   │   ├── leaderboard.json                # 排行榜聚合指标（由脚本自动生成）
│   │   └── samples.json                    # 网页样例题库
│   └── assets/samples/                     # 网页样例立绘与四宫格缩略图
├── data/                                   # 全部 134 位成员结构化档案
│   ├── virtuareal_members.json
│   ├── virtuareal_members.jsonl
│   └── virtuareal_members.csv
├── assets/                                 # 多模态评测视觉素材（301 张 JPEG）
│   ├── tachie/{id}.jpg                     # 134 位成员标准白底官方立绘
│   ├── avatar/{id}.jpg                     # 134 位成员官方头像
│   └── grids/VRB-MM-0203.jpg .. 0235.jpg   # 33 张 2×2 A/B/C/D 立绘对比四宫格
├── benchmark/                              # 评测题库（v1.1）
│   ├── virtuareal_bench_full.jsonl         # 统一完整评测集（763 题，推荐评测输入）
│   ├── virtuareal_bench_full.json          # 统一完整评测集（含统计元信息）
│   ├── virtuareal_bench.jsonl              # 纯文本子集（528 题：427 单选 + 101 简答）
│   ├── virtuareal_bench_mcq.jsonl          # 纯文本单选题子集（427 题）
│   ├── virtuareal_bench_qa.jsonl           # 纯文本开放简答题子集（101 题）
│   ├── virtuareal_bench_mm.jsonl           # 多模态子集（235 题：201 单选 + 34 简答）
│   └── *.json / *.csv                      # 对应 JSON 与表格格式
├── results/                                # 模型评测结果与榜单注册表
│   ├── models_meta.json                    # 排行榜模型元信息配置
│   ├── deepseek_v41_flash_1214_preds.jsonl
│   ├── deepseek_v41_flash_1214_report.json
│   ├── random_baseline_preds.jsonl
│   └── random_baseline_report.json
└── scripts/                                # 构建、评测与榜单更新脚本
    ├── build_dataset.py
    ├── build_benchmark.py
    ├── build_multimodal_benchmark.py
    ├── evaluate_benchmark.py               # 离线自动评分（含知识广度指标）
    ├── run_openrouter_eval.py              # OpenRouter 并发断点续跑评测脚本
    └── update_leaderboard.py               # 自动刷新 docs/data/leaderboard.json
```

---

## 一、成员规整数据集（`data/virtuareal_members.*`）

### 多源交叉校验来源
- **vrp.moe**（全部 134 位成员档案、期数、出道/毕业日期、中文背景设定、Bilibili 账号与官方立绘）
- **VirtuaReal 官网 API (`vrp.live`)**（在籍及历史成员官方口号、代表色、特长/喜好）
- **Virtual YouTuber Wiki (Fandom)**（116 篇成员词条的 `{{Character}}` 信息栏、默认形象 `Appearance` 描述、画师、粉丝名、应援 Emoji）
- **萌娘百科 (`zh.moegirl.org.cn`)** 与 **维基百科中文版** 及 **官方立绘核验**（补充最新 24–28 期生、四禧丸子、Star 及早期 Link 成员的发色、瞳色与视觉外观描述）

### 成员统计概览
| 统计项 | 分布 |
| --- | --- |
| 总成员数 | **134 位** |
| 分支分布 | VirtuaReal Project **100** / VirtuaReal Link **28** / VirtuaReal Star **6** |
| 活动状态 | 活动中 **58** / 已毕业 **60** / 停止活动 **8** / 已退出 **4** / 已解约 **4** |
| 性别设定 | 女 **107** / 男 **27** |
| 字段完整率 | 形象描述 **134/134**、发色 **134/134**、瞳色 **133/134**、中文人设简介 **134/134**、代表色 **134/134**、B 站 UID **134/134**、生日 **131/134**、身高 **124/134** |

---

## 二、评测题库构成（763 题，10 大维度）

| 模态 | 维度标识符 | 维度名称 | 题数 | 说明 |
| --- | --- | --- | :---: | --- |
| 纯文本 | `affiliation_generation` | 所属分支与期数 | 134 | 判断成员所属分支、期数或子组合 |
| 纯文本 | `appearance_visual` | 视觉外观文本描述 | 136 | 由发色、瞳色与服饰细节反推成员或属性 |
| 纯文本 | `identity_lore` | 人设背景与世界观 | 113 | 由脱敏官方背景设定反推成员 |
| 纯文本 | `name_mapping` | 中英文艺名对应 | 47 | 中英文艺名互译与映射 |
| 纯文本 | `profile_attributes` | 档案属性与标语 | 40 | 生日、种族身份设定、官方个人标语 |
| 纯文本 | `creator_community` | 画师与粉丝文化 | 30 | 初始画师、粉丝名/勋章、Star 公开中之人 |
| 纯文本 | `cross_member_reasoning` | 跨成员对比与企划史 | 28 | 同期生辨析、跨期异常项剔除与企划里程碑 |
| 多模态 | `mm_tachie_to_member` | 立绘辨识成员 | 168 | 看官方立绘识别成员（134 单选 + 34 开放简答） |
| 多模态 | `mm_tachie_to_affiliation` | 立绘判断所属期数 | 34 | 看官方立绘判断所属期数/分支 |
| 多模态 | `mm_name_to_grid` | 四宫格立绘寻人 | 33 | 根据给定成员姓名在 2×2 标记立绘网格中定位对应图像 |
| **合计** | **10 维度** | **全员 100% 覆盖** | **763** | **628 单选题 + 135 开放简答题；Easy 214 / Medium 239 / Hard 310** |

---

## 三、快速复现与提交排行榜

### 1. 通过 OpenRouter 评测新模型

```bash
export OPENROUTER_API_KEY="sk-or-..."

python3 scripts/run_openrouter_eval.py \
  --model <provider/model-id> \
  --benchmark benchmark/virtuareal_bench_full.jsonl \
  --base-dir . \
  --predictions results/<model_slug>_preds.jsonl \
  --report results/<model_slug>_report.json \
  --concurrency 12
```

### 2. 使用自有预测文件离线评分

预测文件为 JSONL 格式，每行包含 `{"id": "VRB-0001", "prediction": "A"}` 或简答字符串：

```bash
python3 scripts/evaluate_benchmark.py \
  --benchmark benchmark/virtuareal_bench_full.jsonl \
  --predictions results/<model_slug>_preds.jsonl \
  --output results/<model_slug>_report.json
```

评测报告除总准确率与各维度/难度/分支/状态细分外，还提供两项**知识广度核心指标**：
- `member_recall_rate`：全部 134 位成员中至少答对 1 题的成员占比
- `member_mastery_rate`：某成员所有关联题目全部答对的成员占比

### 3. 更新 GitHub Pages 排行榜

在 `results/models_meta.json` 中补充新模型元信息后运行：

```bash
python3 scripts/update_leaderboard.py
```

脚本将自动重新计算全量维度与 2019–2026 出道年份曲线，更新 `docs/data/leaderboard.json`，提交 PR 合并后 GitHub Pages 即可同步更新。

---

## 引用（Citation）

```bibtex
@misc{virtuareal_bench_2026,
  title  = {VirtuaReal-Bench: A Multimodal Knowledge Breadth Benchmark Covering All 134 VirtuaReal Talents},
  author = {Xinrea},
  year   = {2026},
  url    = {https://github.com/Xinrea/VirtuaReal-Bench}
}
```
