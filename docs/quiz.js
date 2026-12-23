(() => {
  const STORAGE_KEY = 'vrb_human_quiz_v1';
  const MIN_STATS_QUESTIONS = 20;

  const DIMENSION_LABELS = {
    affiliation_generation: '所属分支与期数',
    appearance_visual: '视觉外观文本描述',
    identity_lore: '人设背景与世界观',
    name_mapping: '中英文艺名对应',
    profile_attributes: '档案属性与标语',
    creator_community: '画师与粉丝文化',
    cross_member_reasoning: '跨成员对比与企划史',
    mm_tachie_to_member: '立绘辨识成员',
    mm_tachie_to_affiliation: '立绘判断所属期数',
    mm_name_to_grid: '四宫格立绘寻人',
  };

  const DIFF_LABELS = {
    easy: '简单 Easy',
    medium: '中等 Medium',
    hard: '困难 Hard',
  };

  const qState = {
    bankLoaded: false,
    loading: false,
    items: [],
    itemsById: new Map(),
    started: false,
    deck: [], // shuffled array of question IDs
    cursor: 0, // index in deck of current question
    records: [], // [{ id, prediction, correct }]
    currentAnswered: false,
    currentRecord: null,
    showDetail: false,
    resetConfirmTimer: null,
    awaitingResetConfirm: false,
  };

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtPct(v) {
    return typeof v === 'number' && !Number.isNaN(v) ? `${(v * 100).toFixed(2)}%` : '—';
  }

  // Exact match to scripts/evaluate_benchmark.py normalize_text()
  function normalizeQuizText(s) {
    if (s === null || s === undefined) return '';
    return String(s)
      .trim()
      .toLowerCase()
      .replace(/[\s·•\-_（）()【】\[\]「」『』《》"'，,。.、:：;；!！?？*`#~]+/g, '');
  }

  // Exact match to scripts/evaluate_benchmark.py score_item()
  function scoreQuizItem(item, pred) {
    if (pred === null || pred === undefined || String(pred).trim() === '') return false;
    if (item.question_type === 'multiple_choice') {
      return String(pred).trim().toUpperCase() === String(item.answer).trim().toUpperCase();
    }
    const normP = normalizeQuizText(pred);
    if (!normP) return false;
    if (Array.isArray(item.required_answer_groups) && item.required_answer_groups.length) {
      for (const group of item.required_answer_groups) {
        let matched = false;
        for (const acc of group) {
          const na = normalizeQuizText(acc);
          if (na && (na === normP || (na.length >= 2 && normP.includes(na)))) {
            matched = true;
            break;
          }
        }
        if (!matched) return false;
      }
      return true;
    }
    const acceptable = Array.isArray(item.acceptable_answers) && item.acceptable_answers.length
      ? item.acceptable_answers
      : [item.answer];
    for (const acc of acceptable) {
      const na = normalizeQuizText(acc);
      if (na && (na === normP || (na.length >= 2 && normP.includes(na)))) {
        return true;
      }
    }
    return false;
  }

  function shuffleIds(ids) {
    const arr = ids.slice();
    for (let i = arr.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  function saveState() {
    try {
      const payload = {
        v: 1,
        started: qState.started,
        deck: qState.deck,
        cursor: qState.cursor,
        records: qState.records,
        currentAnswered: qState.currentAnswered,
        currentRecord: qState.currentRecord,
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // Ignore quota / privacy mode storage errors
    }
  }

  function loadSavedState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || parsed.v !== 1 || !Array.isArray(parsed.deck) || !Array.isArray(parsed.records)) {
        return null;
      }
      return parsed;
    } catch {
      return null;
    }
  }

  function clearSavedState() {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
  }

  // Compute exact LLM-aligned evaluation metrics from human answers so far
  function computeMetrics() {
    const total = qState.records.length;
    let correct = 0;
    const modality = { text: [0, 0], multimodal: [0, 0] };
    const qtype = { multiple_choice: [0, 0], short_answer: [0, 0] };
    const difficulty = { easy: [0, 0], medium: [0, 0], hard: [0, 0] };
    const dimension = {};
    const memberHits = new Map(); // memberId -> [correct, total]

    for (const rec of qState.records) {
      const item = qState.itemsById.get(rec.id);
      if (!item) continue;
      const ok = Boolean(rec.correct);
      if (ok) correct += 1;

      const mod = item.modality === 'multimodal' ? 'multimodal' : 'text';
      modality[mod][1] += 1;
      if (ok) modality[mod][0] += 1;

      const qt = item.question_type === 'multiple_choice' ? 'multiple_choice' : 'short_answer';
      qtype[qt][1] += 1;
      if (ok) qtype[qt][0] += 1;

      const diff = item.difficulty || 'medium';
      if (!difficulty[diff]) difficulty[diff] = [0, 0];
      difficulty[diff][1] += 1;
      if (ok) difficulty[diff][0] += 1;

      const dim = item.dimension || 'other';
      if (!dimension[dim]) dimension[dim] = [0, 0];
      dimension[dim][1] += 1;
      if (ok) dimension[dim][0] += 1;

      for (const mid of item.target_member_ids || []) {
        const entry = memberHits.get(mid) || [0, 0];
        entry[1] += 1;
        if (ok) entry[0] += 1;
        memberHits.set(mid, entry);
      }
    }

    let membersAny = 0;
    let membersAll = 0;
    for (const [c, t] of memberHits.values()) {
      if (c > 0) membersAny += 1;
      if (t > 0 && c === t) membersAll += 1;
    }
    const membersTested = memberHits.size;

    const rate = ([c, t]) => (t > 0 ? { correct: c, total: t, accuracy: c / t } : { correct: 0, total: 0, accuracy: null });

    return {
      overall: total > 0 ? { correct, total, accuracy: correct / total } : { correct: 0, total: 0, accuracy: null },
      text: rate(modality.text),
      multimodal: rate(modality.multimodal),
      mcq: rate(qtype.multiple_choice),
      qa: rate(qtype.short_answer),
      recall: membersTested > 0
        ? { correct: membersAny, total: membersTested, accuracy: membersAny / membersTested }
        : { correct: 0, total: 0, accuracy: null },
      mastery: membersTested > 0
        ? { correct: membersAll, total: membersTested, accuracy: membersAll / membersTested }
        : { correct: 0, total: 0, accuracy: null },
      difficulty,
      dimension,
    };
  }

  function buildRankSummary(overallAcc) {
    const lbData = window.VRB?.getLeaderboardData?.();
    if (!lbData || !Array.isArray(lbData.entries) || typeof overallAcc !== 'number') {
      return '';
    }
    const fullModels = lbData.entries
      .filter((e) => e.type === 'model' && e.eval_scope === 'full')
      .sort((a, b) => (b.overall?.accuracy ?? 0) - (a.overall?.accuracy ?? 0));
    if (!fullModels.length) return '';

    const higher = fullModels.filter((m) => (m.overall?.accuracy ?? 0) > overallAcc);
    const rank = higher.length + 1;
    const beaten = fullModels.find((m) => (m.overall?.accuracy ?? 0) <= overallAcc);
    const nextAbove = higher.length ? higher[higher.length - 1] : null;

    if (rank === 1) {
      const margin = ((overallAcc - fullModels[0].overall.accuracy) * 100).toFixed(2);
      return `按当前综合准确率换算，暂列全量榜 <strong>#1</strong>（领先 ${esc(fullModels[0].name)} +${margin} pp）`;
    }
    if (!beaten) {
      const gap = ((fullModels[fullModels.length - 1].overall.accuracy - overallAcc) * 100).toFixed(2);
      return `按当前综合准确率换算，暂列全量榜 <strong>#${rank}</strong>（距 ${esc(fullModels[fullModels.length - 1].name)} 差 ${gap} pp）`;
    }
    const gap = nextAbove ? `，距上一名 ${esc(nextAbove.name)} 差 ${((nextAbove.overall.accuracy - overallAcc) * 100).toFixed(2)} pp` : '';
    return `按当前综合准确率换算，暂列全量榜 <strong>#${rank}</strong>（超越 ${esc(beaten.name)} ${fmtPct(beaten.overall.accuracy)}${gap}）`;
  }

  function renderStatsBar() {
    const answered = qState.records.length;
    const unlocked = answered >= MIN_STATS_QUESTIONS;
    const metrics = computeMetrics();
    const totalPool = qState.items.length || 763;

    const countEl = document.getElementById('quiz-answered-badge');
    if (countEl) {
      countEl.textContent = `已答 ${answered} / ${totalPool} 题`;
    }

    const statusEl = document.getElementById('quiz-stats-status');
    const progFillEl = document.getElementById('quiz-unlock-fill');
    const progWrapEl = document.getElementById('quiz-unlock-progress');

    if (!unlocked) {
      const remain = MIN_STATS_QUESTIONS - answered;
      if (statusEl) {
        statusEl.innerHTML = `统计锁定中：已作答 <strong class="mono">${answered} / ${MIN_STATS_QUESTIONS}</strong> 题，再答 <strong class="mono">${remain}</strong> 题后解锁与 LLM 同口径的完整准确率数据`;
      }
      if (progWrapEl) progWrapEl.hidden = false;
      if (progFillEl) progFillEl.style.width = `${Math.min(100, (answered / MIN_STATS_QUESTIONS) * 100)}%`;
    } else {
      const rankHtml = buildRankSummary(metrics.overall.accuracy);
      if (statusEl) {
        statusEl.innerHTML = rankHtml || `已解锁完整统计（基于已作答的 <strong class="mono">${answered}</strong> 题实时计算）`;
      }
      if (progWrapEl) progWrapEl.hidden = true;
    }

    const metricCells = [
      { id: 'qm-overall', label: '综合 Overall', stat: metrics.overall, cls: 'is-accent', unit: '' },
      { id: 'qm-text', label: '纯文本 Text', stat: metrics.text, cls: '', unit: '' },
      { id: 'qm-mm', label: '多模态 MM', stat: metrics.multimodal, cls: 'is-mm', unit: '' },
      { id: 'qm-mcq', label: '单选 MCQ', stat: metrics.mcq, cls: '', unit: '' },
      { id: 'qm-qa', label: '简答 QA', stat: metrics.qa, cls: '', unit: '' },
      { id: 'qm-recall', label: '成员召回', stat: metrics.recall, cls: 'is-breadth', unit: ' 人' },
      { id: 'qm-mastery', label: '全对精通', stat: metrics.mastery, cls: '', unit: ' 人' },
    ];

    const gridEl = document.getElementById('quiz-metrics-grid');
    if (gridEl) {
      gridEl.classList.toggle('is-locked', !unlocked);
      gridEl.innerHTML = metricCells
        .map((cell) => {
          if (!unlocked) {
            return `
              <div class="quiz-metric-item">
                <span class="qm-label">${cell.label}</span>
                <span class="qm-val mono is-muted">--.-%</span>
                <span class="qm-sub mono">满 20 题显示</span>
              </div>
            `;
          }
          const valStr = cell.stat.total > 0 ? fmtPct(cell.stat.accuracy) : '—';
          const subStr = cell.stat.total > 0 ? `${cell.stat.correct}/${cell.stat.total}${cell.unit}` : '暂无题';
          return `
            <div class="quiz-metric-item">
              <span class="qm-label">${cell.label}</span>
              <span class="qm-val mono ${cell.stat.total > 0 ? cell.cls : 'is-muted'}">${valStr}</span>
              <span class="qm-sub mono">${subStr}</span>
            </div>
          `;
        })
        .join('');
    }

    const detailBtn = document.getElementById('btn-quiz-detail');
    if (detailBtn) {
      detailBtn.disabled = !unlocked;
      detailBtn.textContent = qState.showDetail && unlocked ? '收起维度明细' : '维度明细';
    }

    const drawerEl = document.getElementById('quiz-detail-drawer');
    if (drawerEl) {
      if (!unlocked || !qState.showDetail) {
        drawerEl.hidden = true;
      } else {
        drawerEl.hidden = false;
        const dimRows = Object.keys(DIMENSION_LABELS)
          .map((k) => {
            const [c, t] = metrics.dimension[k] || [0, 0];
            const acc = t > 0 ? fmtPct(c / t) : '—';
            const sub = t > 0 ? `${c}/${t}` : '0/0';
            return `<div class="qd-row"><span>${DIMENSION_LABELS[k]}</span><span class="mono"><strong>${acc}</strong> <small>${sub}</small></span></div>`;
          })
          .join('');
        const diffRows = ['easy', 'medium', 'hard']
          .map((k) => {
            const [c, t] = metrics.difficulty[k] || [0, 0];
            const acc = t > 0 ? fmtPct(c / t) : '—';
            const sub = t > 0 ? `${c}/${t}` : '0/0';
            return `<div class="qd-row"><span>${DIFF_LABELS[k]}</span><span class="mono"><strong>${acc}</strong> <small>${sub}</small></span></div>`;
          })
          .join('');

        drawerEl.innerHTML = `
          <div class="qd-grid">
            <div>
              <div class="qd-title">10 项能力维度表现</div>
              <div class="qd-list qd-list-2col">${dimRows}</div>
            </div>
            <div>
              <div class="qd-title">难度分层表现</div>
              <div class="qd-list">${diffRows}</div>
            </div>
          </div>
        `;
      }
    }
  }

  function renderStage() {
    const stageEl = document.getElementById('quiz-stage');
    if (!stageEl) return;

    if (qState.loading) {
      stageEl.innerHTML = '<div class="quiz-placeholder">正在加载完整 763 题评测题库...</div>';
      return;
    }

    if (!qState.started) {
      stageEl.innerHTML = `
        <div class="quiz-intro">
          <div class="quiz-intro-body">
            <h3>准备好挑战 13 位大模型了吗？</h3>
            <p>
              每次作答将从 VirtuaReal-Bench 完整 <strong>763 题</strong>（528 道纯文本 + 235 道多模态立绘/四宫格）中<strong>随机不放回抽题</strong>，并采用与 LLM 评测脚本完全一致的判分规则与统计维度。
            </p>
            <ul class="quiz-rules">
              <li>单选题点击选项（或按键盘 <code>A/B/C/D</code>、<code>1-4</code>）立即判分；开放简答题支持官方别名容错匹配。</li>
              <li>答题区顶部实时展示与 LLM 一致的统计指标；为避免小样本波动，<strong>做满 20 题后</strong>自动解锁全部 7 项准确率与等效排名。</li>
              <li>答题进度保存在本地浏览器，随时可以继续或点击右上角「重置测试」重新洗牌。</li>
            </ul>
            <div class="quiz-intro-actions">
              <button type="button" class="btn btn-primary" id="btn-quiz-start">开始碳基生物测试</button>
            </div>
          </div>
        </div>
      `;
      return;
    }

    // Completed all 763 items
    if (qState.cursor >= qState.deck.length) {
      const m = computeMetrics();
      stageEl.innerHTML = `
        <div class="quiz-intro">
          <div class="quiz-intro-body">
            <h3>全量 763 题通关！</h3>
            <p>你已完成 VirtuaReal-Bench 全部 ${qState.deck.length} 道评测题，综合准确率 <strong class="mono">${fmtPct(m.overall.accuracy)}</strong>（${m.overall.correct}/${m.overall.total}）。</p>
            <div class="quiz-intro-actions">
              <button type="button" class="btn btn-primary" id="btn-quiz-restart-done">重新洗牌再测一次</button>
            </div>
          </div>
        </div>
      `;
      return;
    }

    const qid = qState.deck[qState.cursor];
    const item = qState.itemsById.get(qid);
    if (!item) {
      stageEl.innerHTML = '<div class="quiz-placeholder">题目加载异常，请点击「重置测试」重试。</div>';
      return;
    }

    const qNum = qState.cursor + 1;
    const isMM = item.modality === 'multimodal';
    const isMCQ = item.question_type === 'multiple_choice';
    const dimLabel = DIMENSION_LABELS[item.dimension] || item.dimension;
    const diffClass = `badge-diff-${item.difficulty || 'medium'}`;
    const answered = qState.currentAnswered;
    const rec = qState.currentRecord;

    const imgHtml = item.image_path
      ? `<button type="button" class="quiz-image-btn" data-quiz-lightbox-src="${esc(item.image_path)}" data-quiz-lightbox-caption="${esc(item.id)} · ${esc(dimLabel)}">
           <img src="${esc(item.image_path)}" alt="${esc(item.id)} 官方立绘评测图" />
           <span class="quiz-image-hint">点击放大查看原图</span>
         </button>`
      : '';

    let inputHtml = '';
    if (isMCQ) {
      const opts = item.options || {};
      inputHtml = `
        <div class="quiz-options" role="group" aria-label="选择题选项">
          ${['A', 'B', 'C', 'D']
            .filter((k) => opts[k] !== undefined)
            .map((k) => {
              let stateCls = '';
              if (answered) {
                if (k === item.answer) stateCls = 'is-correct';
                else if (rec && rec.prediction === k && !rec.correct) stateCls = 'is-wrong';
              }
              return `
                <button type="button" class="quiz-opt-btn ${stateCls}" data-opt="${k}" ${answered ? 'disabled' : ''}>
                  <span class="quiz-opt-key mono">${k}</span>
                  <span class="quiz-opt-text">${esc(opts[k])}</span>
                </button>
              `;
            })
            .join('')}
        </div>
      `;
    } else {
      const val = answered && rec ? rec.prediction : '';
      const hasGroups = Array.isArray(item.required_answer_groups) && item.required_answer_groups.length > 0;
      const placeholder = hasGroups
        ? `请输入全部 ${item.required_answer_groups.length} 项答案（不限顺序，空格或顿号分隔，支持别名）...`
        : '请输入你的答案（如成员中文名、英文艺名等）...';
      inputHtml = `
        <form class="quiz-qa-form" id="quiz-qa-form">
          <input
            type="text"
            id="quiz-qa-input"
            class="quiz-qa-input"
            placeholder="${esc(placeholder)}"
            autocomplete="off"
            value="${esc(val)}"
            ${answered ? 'disabled' : ''}
          />
          <button type="submit" class="btn btn-primary" ${answered ? 'disabled' : ''}>提交答案</button>
          <button type="button" class="btn btn-outline" id="btn-quiz-skip" ${answered ? 'disabled' : ''}>不知道 / 跳过</button>
        </form>
      `;
    }

    let feedbackHtml = '';
    if (answered && rec) {
      const ansDisplay =
        isMCQ && item.answer_text && item.answer_text !== item.answer
          ? `${item.answer}（${item.answer_text}）`
          : item.answer;
      let aliases = '';
      if (!isMCQ && Array.isArray(item.required_answer_groups) && item.required_answer_groups.length > 0) {
        const groupDesc = item.required_answer_groups
          .map((grp) => `<code>${esc(grp.join(' / '))}</code>`)
          .join(' + ');
        aliases = `<p class="quiz-fb-aliases">匹配规则（不限顺序，需包含全部 ${item.required_answer_groups.length} 项）：${groupDesc}</p>`;
      } else if (!isMCQ && Array.isArray(item.acceptable_answers) && item.acceptable_answers.length > 1) {
        aliases = `<p class="quiz-fb-aliases">可接受别名：${item.acceptable_answers.map((a) => `<code>${esc(a)}</code>`).join(' ')}</p>`;
      }
      const hasMore = qState.cursor + 1 < qState.deck.length;

      feedbackHtml = `
        <div class="quiz-feedback ${rec.correct ? 'is-ok' : 'is-err'}">
          <div class="quiz-fb-head">
            <span class="quiz-fb-verdict">${rec.correct ? '✓ 回答正确' : '✗ 回答错误'}</span>
            <span class="quiz-fb-user mono">你的作答：${esc(rec.prediction || '（未作答 / 跳过）')}</span>
          </div>
          <p class="quiz-fb-ans"><strong>标准答案：</strong><span class="mono">${esc(ansDisplay)}</span></p>
          ${aliases}
          <p class="quiz-fb-exp"><strong>解析：</strong>${esc(item.explanation || '—')}</p>
          <div class="quiz-fb-actions">
            <button type="button" class="btn btn-primary" id="btn-quiz-next">
              ${hasMore ? '下一题 &rarr;' : '查看通关总结'}
            </button>
            <span class="quiz-kbd-hint">快捷键：Enter 进入下一题</span>
          </div>
        </div>
      `;
    } else if (isMCQ) {
      feedbackHtml = `<div class="quiz-idle-hint">点击选项作答，或使用键盘 <code>A</code> / <code>B</code> / <code>C</code> / <code>D</code>（<code>1-4</code>）快速选择</div>`;
    }

    stageEl.innerHTML = `
      <article class="quiz-card">
        <div class="quiz-card-head">
          <div class="quiz-card-title">
            <span class="quiz-qnum mono">第 ${qNum} 题</span>
            <span class="sample-id">${esc(item.id)}</span>
          </div>
          <div class="sample-tags">
            <span class="badge ${isMM ? 'badge-mm' : 'badge-model'}">${isMM ? '多模态' : '纯文本'}</span>
            <span class="badge badge-baseline">${esc(dimLabel)}</span>
            <span class="badge badge-baseline">${isMCQ ? '单选题' : '简答题'}</span>
            <span class="badge ${diffClass}">${esc(item.difficulty)}</span>
          </div>
        </div>

        ${imgHtml}
        <p class="quiz-question">${esc(item.question)}</p>
        ${inputHtml}
        ${feedbackHtml}
      </article>
    `;

    if (!isMCQ && !answered) {
      const inp = document.getElementById('quiz-qa-input');
      if (inp) inp.focus({ preventScroll: true });
    }
  }

  async function ensureBankLoaded() {
    if (qState.bankLoaded) return true;
    qState.loading = true;
    renderStage();
    try {
      const res = await fetch(`data/quiz_bank.json?t=${Date.now()}`, { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const payload = await res.json();
      qState.items = payload.items || [];
      qState.itemsById = new Map(qState.items.map((it) => [it.id, it]));
      qState.bankLoaded = true;
      qState.loading = false;
      return true;
    } catch (err) {
      qState.loading = false;
      const stageEl = document.getElementById('quiz-stage');
      if (stageEl) {
        stageEl.innerHTML = `<div class="quiz-placeholder">加载题库失败：${esc(err.message)}，请刷新页面重试。</div>`;
      }
      return false;
    }
  }

  async function startFreshQuiz() {
    const ok = await ensureBankLoaded();
    if (!ok) return;
    qState.started = true;
    qState.deck = shuffleIds(qState.items.map((it) => it.id));
    qState.cursor = 0;
    qState.records = [];
    qState.currentAnswered = false;
    qState.currentRecord = null;
    qState.showDetail = false;
    resetConfirmCancel();
    saveState();
    renderStatsBar();
    renderStage();
  }

  function submitAnswer(prediction) {
    if (!qState.started || qState.currentAnswered) return;
    if (qState.cursor >= qState.deck.length) return;
    const qid = qState.deck[qState.cursor];
    const item = qState.itemsById.get(qid);
    if (!item) return;

    const cleanPred = String(prediction ?? '').trim();
    const ok = scoreQuizItem(item, cleanPred);
    const rec = { id: qid, prediction: cleanPred, correct: ok };

    qState.records.push(rec);
    qState.currentAnswered = true;
    qState.currentRecord = rec;
    saveState();
    renderStatsBar();
    renderStage();
  }

  function goNextQuestion() {
    if (!qState.started || !qState.currentAnswered) return;
    qState.cursor += 1;
    qState.currentAnswered = false;
    qState.currentRecord = null;
    saveState();
    renderStatsBar();
    renderStage();
  }

  function resetConfirmCancel() {
    qState.awaitingResetConfirm = false;
    if (qState.resetConfirmTimer) {
      clearTimeout(qState.resetConfirmTimer);
      qState.resetConfirmTimer = null;
    }
    const btn = document.getElementById('btn-quiz-reset');
    if (btn) {
      btn.textContent = '重置测试';
      btn.classList.remove('btn-danger-confirm');
    }
  }

  async function handleResetClick() {
    const btn = document.getElementById('btn-quiz-reset');
    // If no progress yet, reset directly without double-click confirmation
    if (qState.records.length === 0) {
      clearSavedState();
      if (qState.started) {
        await startFreshQuiz();
      } else {
        renderStatsBar();
        renderStage();
      }
      return;
    }

    if (!qState.awaitingResetConfirm) {
      qState.awaitingResetConfirm = true;
      if (btn) {
        btn.textContent = '确认重置？';
        btn.classList.add('btn-danger-confirm');
      }
      qState.resetConfirmTimer = setTimeout(resetConfirmCancel, 4000);
      return;
    }

    resetConfirmCancel();
    clearSavedState();
    await startFreshQuiz();
  }

  function bindEvents() {
    const stageEl = document.getElementById('quiz-stage');
    if (stageEl) {
      stageEl.addEventListener('click', (ev) => {
        if (ev.target.closest('#btn-quiz-start') || ev.target.closest('#btn-quiz-restart-done')) {
          startFreshQuiz();
          return;
        }
        const optBtn = ev.target.closest('.quiz-opt-btn[data-opt]');
        if (optBtn && !optBtn.disabled) {
          submitAnswer(optBtn.dataset.opt);
          return;
        }
        if (ev.target.closest('#btn-quiz-skip')) {
          submitAnswer('');
          return;
        }
        if (ev.target.closest('#btn-quiz-next')) {
          goNextQuestion();
          return;
        }
        const imgBtn = ev.target.closest('.quiz-image-btn');
        if (imgBtn && window.VRB?.openLightbox) {
          window.VRB.openLightbox(imgBtn.dataset.quizLightboxSrc, imgBtn.dataset.quizLightboxCaption);
        }
      });

      stageEl.addEventListener('submit', (ev) => {
        if (ev.target.id === 'quiz-qa-form') {
          ev.preventDefault();
          const inp = document.getElementById('quiz-qa-input');
          submitAnswer(inp ? inp.value : '');
        }
      });
    }

    const resetBtn = document.getElementById('btn-quiz-reset');
    if (resetBtn) {
      resetBtn.addEventListener('click', handleResetClick);
    }

    const detailBtn = document.getElementById('btn-quiz-detail');
    if (detailBtn) {
      detailBtn.addEventListener('click', () => {
        if (qState.records.length < MIN_STATS_QUESTIONS) return;
        qState.showDetail = !qState.showDetail;
        renderStatsBar();
      });
    }

    // Keyboard shortcuts when the quiz section is in view and active
    document.addEventListener('keydown', (ev) => {
      if (!qState.started || qState.loading) return;
      const lb = document.getElementById('lightbox');
      if (lb && !lb.hidden) return;
      const activeTag = document.activeElement?.tagName;
      const inInput = activeTag === 'INPUT' || activeTag === 'TEXTAREA' || activeTag === 'SELECT';

      if (qState.currentAnswered) {
        if (ev.key === 'Enter' && !inInput) {
          const section = document.getElementById('human-test');
          const rect = section?.getBoundingClientRect();
          if (rect && rect.top < window.innerHeight && rect.bottom > 0) {
            ev.preventDefault();
            goNextQuestion();
          }
        }
        return;
      }

      if (inInput) return;
      const qid = qState.deck[qState.cursor];
      const item = qState.itemsById.get(qid);
      if (!item || item.question_type !== 'multiple_choice') return;

      const section = document.getElementById('human-test');
      const rect = section?.getBoundingClientRect();
      if (!rect || rect.top >= window.innerHeight || rect.bottom <= 0) return;

      const map = { a: 'A', b: 'B', c: 'C', d: 'D', '1': 'A', '2': 'B', '3': 'C', '4': 'D' };
      const k = map[ev.key.toLowerCase()];
      if (k && item.options && item.options[k] !== undefined) {
        ev.preventDefault();
        submitAnswer(k);
      }
    });

    // Re-render stats bar once leaderboard JSON finishes loading (for equivalent rank line)
    window.addEventListener('vrb:leaderboard-ready', () => {
      renderStatsBar();
    });
  }

  async function initQuiz() {
    bindEvents();
    const saved = loadSavedState();
    if (saved && saved.started && saved.deck.length > 0) {
      const ok = await ensureBankLoaded();
      if (ok) {
        const validDeck = saved.deck.filter((id) => qState.itemsById.has(id));
        if (validDeck.length > 0) {
          qState.started = true;
          qState.deck = validDeck;
          qState.cursor = Math.min(saved.cursor || 0, validDeck.length);
          qState.records = saved.records.filter((r) => qState.itemsById.has(r.id));
          qState.currentAnswered = Boolean(saved.currentAnswered);
          qState.currentRecord = saved.currentRecord || null;
        }
      }
    }
    renderStatsBar();
    renderStage();
  }

  initQuiz();
})();
