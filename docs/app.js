(() => {
  const state = {
    data: null,
    samples: [],
    view: 'overall',
    sortKey: 'overall',
    sortDir: 'desc',
    search: '',
    showBaseline: true,
    compareBaseline: true,
    selectedModelId: null,
    sampleFilter: 'all',
  };

  const VIEW_DEFAULT_SORT = {
    overall: 'overall',
    text: 'text',
    multimodal: 'multimodal',
    breadth: 'recall',
  };

  const DIFF_LABELS = {
    easy: '简单 Easy',
    medium: '中等 Medium',
    hard: '困难 Hard',
  };

  const SUBSPLIT_LABELS = {
    text_mcq: '纯文本单选 (427)',
    text_qa: '纯文本简答 (101)',
    multimodal_mcq: '多模态单选 (201)',
    multimodal_qa: '多模态简答 (34)',
  };

  const fmtPct = (v) => (typeof v === 'number' ? `${(v * 100).toFixed(2)}%` : '—');
  const fmtInt = (v) => (typeof v === 'number' ? v.toLocaleString('en-US') : '—');

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function isTextOnly(entry) {
    return entry.eval_scope === 'text_only' || !entry.breakdown?.modality?.multimodal;
  }

  function getMetricValue(entry, key) {
    switch (key) {
      case 'rank':
        if (state.view === 'text') return entry.rank_text ?? 999999;
        return entry.rank ?? (entry.type === 'model' ? 500000 : 999999);
      case 'name':
        return entry.name.toLowerCase();
      case 'overall':
        // In Overall view, keep full-suite (763) models above text-only (528) models so partial evaluation does not distort full ranking
        if (isTextOnly(entry)) return (entry.overall?.accuracy ?? 0) - 2;
        return entry.overall?.accuracy ?? -3;
      case 'text':
        return entry.breakdown?.modality?.text?.accuracy ?? -1;
      case 'multimodal':
        return entry.breakdown?.modality?.multimodal?.accuracy ?? -1;
      case 'mcq':
        return entry.breakdown?.question_type?.multiple_choice?.accuracy ?? -1;
      case 'qa':
        return entry.breakdown?.question_type?.short_answer?.accuracy ?? -1;
      case 'recall':
        return entry.breadth_metrics?.member_recall_rate ?? -1;
      case 'mastery':
        return entry.breadth_metrics?.member_mastery_rate ?? -1;
      case 'eval_date':
        return entry.eval_date || '';
      default:
        return 0;
    }
  }

  function getFilteredEntries() {
    if (!state.data) return [];
    const q = state.search.trim().toLowerCase();
    const list = state.data.entries.filter((e) => {
      if (!state.showBaseline && e.type === 'baseline') return false;
      if (q) {
        const hay = `${e.name} ${e.model_id} ${e.organization}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      const va = getMetricValue(a, state.sortKey);
      const vb = getMetricValue(b, state.sortKey);
      let cmp = 0;
      if (typeof va === 'string' && typeof vb === 'string') {
        cmp = va.localeCompare(vb);
      } else {
        cmp = va - vb;
      }
      if (cmp === 0) {
        cmp = (a.breadth_metrics?.member_recall_rate ?? 0) - (b.breadth_metrics?.member_recall_rate ?? 0);
      }
      return state.sortDir === 'asc' ? cmp : -cmp;
    });
    return list;
  }

  function getBaselineEntry() {
    if (!state.data) return null;
    return state.data.entries.find((e) => e.type === 'baseline') || null;
  }

  function getSelectedEntry() {
    if (!state.data || !state.data.entries.length) return null;
    return (
      state.data.entries.find((e) => e.id === state.selectedModelId) ||
      state.data.entries.find((e) => e.type === 'model') ||
      state.data.entries[0]
    );
  }

  function renderHeaderSpecs() {
    const b = state.data.benchmark;
    document.getElementById('nav-version').textContent = b.version;
    document.getElementById('stat-total-questions').textContent = fmtInt(b.total_questions);
    document.getElementById('stat-modality-split').textContent = `${fmtInt(b.modalities.text)} 纯文本 · ${fmtInt(b.modalities.multimodal)} 多模态`;
    document.getElementById('stat-total-members').innerHTML = `${fmtInt(b.total_members)} <span class="spec-unit">(100%)</span>`;
    document.getElementById('stat-cutoff').textContent = b.data_cutoff;
    const modelCount = state.data.entries.filter((e) => e.type === 'model').length;
    document.getElementById('lb-updated').textContent = `收录模型 ${modelCount} · 数据版本 ${b.version} · 更新 ${b.data_cutoff}`;
  }

  function renderTable() {
    const tbody = document.getElementById('leaderboard-tbody');
    const entries = getFilteredEntries();

    document.querySelectorAll('#leaderboard-table thead th[data-sort]').forEach((th) => {
      const key = th.dataset.sort;
      th.classList.remove('is-sorted-asc', 'is-sorted-desc');
      const ind = th.querySelector('.sort-ind');
      if (key === state.sortKey) {
        th.classList.add(state.sortDir === 'asc' ? 'is-sorted-asc' : 'is-sorted-desc');
        if (ind) ind.textContent = state.sortDir === 'asc' ? '▲' : '▼';
      } else if (ind) {
        ind.textContent = '';
      }
    });

    if (!entries.length) {
      tbody.innerHTML = '<tr><td colspan="10" class="loading-cell">没有匹配的模型条目</td></tr>';
      return;
    }

    const activeViewCol = VIEW_DEFAULT_SORT[state.view];

    // Compute dynamic visible rank for active view
    let dynamicRank = 0;

    tbody.innerHTML = entries
      .map((e) => {
        const isBaseline = e.type === 'baseline';
        const textOnly = isTextOnly(e);
        const isSelected = e.id === state.selectedModelId;
        const rowClass = [
          isBaseline ? 'is-baseline' : '',
          isSelected ? 'is-selected' : '',
        ]
          .filter(Boolean)
          .join(' ');

        let rankHtml = '<span class="rank-badge rank-baseline" title="参考基线">—</span>';
        if (!isBaseline) {
          const ineligible = (state.view === 'overall' || state.view === 'multimodal') && textOnly;
          if (ineligible) {
            rankHtml = '<span class="rank-badge rank-textonly" title="纯文本模型（仅评测 528 文本题，切换至「纯文本」标签查看完整排名）">T</span>';
          } else {
            dynamicRank += 1;
            const rankCls = dynamicRank === 1 ? 'rank-1' : dynamicRank === 2 ? 'rank-2' : dynamicRank === 3 ? 'rank-3' : '';
            rankHtml = `<span class="rank-badge ${rankCls}">${dynamicRank}</span>`;
          }
        }

        const typeBadge = isBaseline
          ? '<span class="badge badge-baseline">Baseline</span>'
          : textOnly
          ? '<span class="badge badge-textonly">Text-only</span>'
          : '<span class="badge badge-model">Model</span>';

        const modBadges = (e.modalities || [])
          .map((m) =>
            m === 'vision'
              ? '<span class="badge badge-mm">Vision</span>'
              : '<span class="badge badge-baseline">Text</span>'
          )
          .join('');

        const ov = e.overall;
        const txt = e.breakdown.modality.text;
        const mm = e.breakdown.modality.multimodal || null;
        const mcq = e.breakdown.question_type.multiple_choice;
        const qa = e.breakdown.question_type.short_answer;
        const br = e.breadth_metrics;

        const overallCell = textOnly
          ? `<div class="score-primary">
               <span class="score-val" style="color:var(--ink-2)">${fmtPct(ov.accuracy)}</span>
               <span class="score-sub">仅文本 ${ov.correct}/${ov.total}</span>
             </div>`
          : `<div class="score-primary">
               <span class="score-val ${!isBaseline ? 'is-accent' : ''}">${fmtPct(ov.accuracy)}</span>
               <div class="micro-bar"><div class="micro-bar-fill" style="width:${(ov.accuracy * 100).toFixed(1)}%"></div></div>
               <span class="score-sub">${ov.correct}/${ov.total}</span>
             </div>`;

        const mmCell = mm
          ? `<div class="score-primary">
               <span class="score-val ${!isBaseline ? 'is-mm' : ''}">${fmtPct(mm.accuracy)}</span>
               <span class="score-sub">${mm.correct}/${mm.total}</span>
             </div>`
          : `<div class="score-primary">
               <span class="score-val" style="color:var(--ink-3);font-weight:500;">N/A</span>
               <span class="score-sub">纯文本模型</span>
             </div>`;

        return `
          <tr class="${rowClass}" data-model-id="${esc(e.id)}">
            <td class="col-rank">${rankHtml}</td>
            <td class="col-model">
              <div class="model-cell">
                <div class="model-name-row">
                  <span class="model-name">${esc(e.name)}</span>
                  ${typeBadge}
                  ${modBadges}
                </div>
                <div class="model-meta-row">
                  <span>${esc(e.organization)}</span>
                  <span>·</span>
                  <span class="model-id-text">${esc(e.model_id)}</span>
                </div>
              </div>
            </td>
            <td class="col-num ${activeViewCol === 'overall' ? 'col-highlight' : ''}">
              ${overallCell}
            </td>
            <td class="col-num ${activeViewCol === 'text' ? 'col-highlight' : ''}">
              <div class="score-primary">
                <span class="score-val">${fmtPct(txt.accuracy)}</span>
                <span class="score-sub">${txt.correct}/${txt.total}</span>
              </div>
            </td>
            <td class="col-num ${activeViewCol === 'multimodal' ? 'col-highlight' : ''}">
              ${mmCell}
            </td>
            <td class="col-num">
              <div class="score-primary">
                <span class="score-val">${fmtPct(mcq.accuracy)}</span>
                <span class="score-sub">${mcq.correct}/${mcq.total}</span>
              </div>
            </td>
            <td class="col-num">
              <div class="score-primary">
                <span class="score-val">${fmtPct(qa.accuracy)}</span>
                <span class="score-sub">${qa.correct}/${qa.total}</span>
              </div>
            </td>
            <td class="col-num ${activeViewCol === 'recall' ? 'col-highlight' : ''}">
              <div class="score-primary">
                <span class="score-val ${!isBaseline ? 'is-breadth' : ''}">${fmtPct(br.member_recall_rate)}</span>
                <span class="score-sub">${br.members_with_at_least_1_correct}/${br.total_members_tested} 人</span>
              </div>
            </td>
            <td class="col-num">
              <div class="score-primary">
                <span class="score-val">${fmtPct(br.member_mastery_rate)}</span>
                <span class="score-sub">${br.members_with_100pct_accuracy}/${br.total_members_tested} 人</span>
              </div>
            </td>
            <td class="col-date mono" style="font-size:13px;color:var(--ink-2);">${esc(e.eval_date)}</td>
          </tr>
        `;
      })
      .join('');
  }

  function populateModelSelect() {
    const sel = document.getElementById('analysis-model-select');
    sel.innerHTML = state.data.entries
      .map((e) => `<option value="${esc(e.id)}">${esc(e.name)}${isTextOnly(e) ? ' (Text-only)' : ''}</option>`)
      .join('');
    sel.value = state.selectedModelId;
  }

  function renderAnalysis() {
    const entry = getSelectedEntry();
    if (!entry) return;
    const baseline = getBaselineEntry();
    const textOnly = isTextOnly(entry);
    const showBase = state.compareBaseline && baseline && baseline.id !== entry.id;

    document.getElementById('baseline-tick-legend').style.display = showBase ? 'inline-flex' : 'none';

    const rm = entry.run_metadata || {};
    const baseRefAcc = textOnly
      ? baseline?.breakdown?.modality?.text?.accuracy
      : baseline?.overall?.accuracy;
    const deltaHtml =
      showBase && typeof baseRefAcc === 'number'
        ? `<span>相对随机基线 <strong style="color:var(--accent-text)">+${((entry.overall.accuracy - baseRefAcc) * 100).toFixed(2)} pp</strong></span>`
        : '';
    const tokensHtml =
      rm.total_prompt_tokens > 0
        ? `<span>Token 消耗 <strong>${fmtInt(rm.total_prompt_tokens)} in / ${fmtInt(rm.total_completion_tokens)} out</strong></span>`
        : '';
    const speedHtml =
      rm.elapsed_seconds > 0
        ? `<span>耗时 <strong>${rm.elapsed_seconds}s</strong> (${rm.api_errors} errors)</span>`
        : '';

    document.getElementById('analysis-meta-bar').innerHTML = `
      <div class="summary-left">
        <span class="summary-title">${esc(entry.name)}</span>
        <span class="model-id-text" style="color:var(--ink-3)">${esc(entry.model_id)}</span>
        <span class="badge ${entry.type === 'baseline' ? 'badge-baseline' : textOnly ? 'badge-textonly' : 'badge-model'}">${esc(entry.runner || entry.organization)}</span>
      </div>
      <div class="summary-stats">
        <span>${textOnly ? '纯文本' : '综合'} <strong>${fmtPct(entry.overall.accuracy)}</strong> (${entry.overall.correct}/${entry.overall.total})</span>
        ${deltaHtml}
        ${tokensHtml}
        ${speedHtml}
      </div>
    `;

    const dimMeta = state.data.benchmark.dimensions;
    const dimBreakdown = entry.breakdown.dimension || {};
    const baseDims = baseline?.breakdown?.dimension || {};

    const textDims = Object.keys(dimMeta)
      .filter((k) => dimMeta[k].modality === 'text')
      .sort((a, b) => (dimBreakdown[b]?.accuracy ?? 0) - (dimBreakdown[a]?.accuracy ?? 0));
    const mmDims = Object.keys(dimMeta)
      .filter((k) => dimMeta[k].modality === 'multimodal')
      .sort((a, b) => (dimBreakdown[b]?.accuracy ?? -1) - (dimBreakdown[a]?.accuracy ?? -1));

    const renderGroup = (title, keys, isMM) => {
      const rows = keys
        .map((k) => {
          const stat = dimBreakdown[k];
          if (!stat) {
            return `
              <div class="dim-row">
                <div class="dim-name" title="${esc(dimMeta[k].label_en)}">${esc(dimMeta[k].label_zh)}</div>
                <div class="dim-bar-track"><div class="dim-bar-fill" style="width:0%"></div></div>
                <div class="dim-val" style="color:var(--ink-3)">N/A<span>未测</span></div>
              </div>
            `;
          }
          const bStat = baseDims[k];
          const pct = Math.min(100, Math.max(0, stat.accuracy * 100));
          const tick =
            showBase && bStat
              ? `<div class="dim-bar-baseline" style="left:${(bStat.accuracy * 100).toFixed(1)}%" title="随机基线: ${fmtPct(bStat.accuracy)}"></div>`
              : '';
          return `
            <div class="dim-row">
              <div class="dim-name" title="${esc(dimMeta[k].label_en)}">${esc(dimMeta[k].label_zh)}</div>
              <div class="dim-bar-track">
                <div class="dim-bar-fill ${isMM ? 'is-mm' : 'is-text'}" style="width:${pct.toFixed(1)}%"></div>
                ${tick}
              </div>
              <div class="dim-val">${fmtPct(stat.accuracy)}<span>${stat.correct}/${stat.total}</span></div>
            </div>
          `;
        })
        .join('');
      return `<div class="dim-group-label">${title}</div>${rows}`;
    };

    document.getElementById('dimension-bars').innerHTML =
      renderGroup('纯文本知识维度 (7 项)', textDims, false) +
      renderGroup(textOnly ? '多模态视觉维度 (3 项 · 纯文本模型未测)' : '多模态视觉维度 (3 项)', mmDims, true);

    renderDebutYearChart(entry, showBase ? baseline : null);

    const modType = entry.extended?.modality_x_type || {};
    const diff = entry.breakdown.difficulty || {};
    const branch = entry.breakdown.target_branch || {};
    const status = entry.breakdown.target_status || {};

    const cardHtml = (title, rows) => `
      <div class="subsplit-card">
        <h4>${esc(title)}</h4>
        ${rows
          .map(
            ([label, stat]) => `
          <div class="mini-stat-row">
            <span class="mini-stat-label">${esc(label)}</span>
            <span class="mini-stat-val">${stat ? fmtPct(stat.accuracy) : 'N/A'}${stat ? `<span class="mini-stat-count">${stat.correct}/${stat.total}</span>` : ''}</span>
          </div>
        `
          )
          .join('')}
      </div>
    `;

    const modTypeRows = ['text_mcq', 'text_qa', 'multimodal_mcq', 'multimodal_qa'].map((k) => [
      SUBSPLIT_LABELS[k] || k,
      modType[k] || null,
    ]);

    const diffRows = ['easy', 'medium', 'hard']
      .filter((k) => diff[k])
      .map((k) => [DIFF_LABELS[k] || k, diff[k]]);

    const branchRows = ['VirtuaReal Project', 'VirtuaReal Link', 'VirtuaReal Star']
      .filter((k) => branch[k])
      .map((k) => [k.replace('VirtuaReal ', 'VR '), branch[k]]);

    const statusRows = ['活动中', '已毕业', '停止活动', '已退出', '已解约']
      .filter((k) => status[k])
      .map((k) => [k, status[k]]);

    document.getElementById('subsplit-cards').innerHTML =
      cardHtml('模态 × 题型细分', modTypeRows) +
      cardHtml('难度分层表现', diffRows) +
      cardHtml('企划分支表现', branchRows) +
      cardHtml('成员活动状态表现', statusRows);
  }

  function renderDebutYearChart(entry, baseline) {
    const container = document.getElementById('debut-year-chart');
    const yearMap = entry.extended?.debut_year || {};
    const baseYearMap = baseline?.extended?.debut_year || {};
    const years = Object.keys(yearMap).sort();

    if (!years.length) {
      container.innerHTML = '<p class="panel-footnote">暂无年代细分数据</p>';
      return;
    }

    const W = 540;
    const H = 265;
    const padL = 42;
    const padR = 16;
    const padT = 24;
    const padB = 46;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const maxAcc = Math.max(
      0.6,
      ...years.map((y) => yearMap[y].accuracy),
      ...years.map((y) => baseYearMap[y]?.accuracy ?? 0)
    );
    const yCeil = Math.min(1.0, Math.ceil((maxAcc + 0.05) * 5) / 5);

    const slotW = plotW / years.length;
    const barW = Math.min(34, slotW * 0.56);

    const gridTicks = [];
    for (let t = 0; t <= yCeil + 0.001; t += 0.2) {
      const yPos = padT + plotH * (1 - t / yCeil);
      gridTicks.push(`
        <line x1="${padL}" y1="${yPos.toFixed(1)}" x2="${W - padR}" y2="${yPos.toFixed(1)}" stroke="#e5e3dc" stroke-width="1" />
        <text x="${padL - 8}" y="${(yPos + 4).toFixed(1)}" text-anchor="end" fill="#72727c" font-size="11" font-family="JetBrains Mono, monospace">${Math.round(t * 100)}%</text>
      `);
    }

    const bars = years.map((yr, idx) => {
      const st = yearMap[yr];
      const cx = padL + slotW * idx + slotW / 2;
      const barH = Math.max(2, (st.accuracy / yCeil) * plotH);
      const yTop = padT + plotH - barH;
      const fill = entry.type === 'baseline' ? '#a1a1aa' : '#1e4fd6';

      return `
        <g>
          <rect x="${(cx - barW / 2).toFixed(1)}" y="${yTop.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="4" fill="${fill}" opacity="0.9">
            <title>${yr} 年出道成员：${fmtPct(st.accuracy)} (${st.correct}/${st.total})</title>
          </rect>
          <text x="${cx.toFixed(1)}" y="${(yTop - 6).toFixed(1)}" text-anchor="middle" fill="#141416" font-size="11" font-weight="600" font-family="JetBrains Mono, monospace">${(st.accuracy * 100).toFixed(1)}%</text>
          <text x="${cx.toFixed(1)}" y="${H - 24}" text-anchor="middle" fill="#141416" font-size="12" font-weight="600" font-family="JetBrains Mono, monospace">${yr}</text>
          <text x="${cx.toFixed(1)}" y="${H - 9}" text-anchor="middle" fill="#72727c" font-size="10.5" font-family="JetBrains Mono, monospace">n=${st.total}</text>
        </g>
      `;
    });

    let baselineLine = '';
    if (baseline) {
      const pts = years
        .map((yr, idx) => {
          const b = baseYearMap[yr];
          if (!b) return null;
          const cx = padL + slotW * idx + slotW / 2;
          const cy = padT + plotH * (1 - b.accuracy / yCeil);
          return `${cx.toFixed(1)},${cy.toFixed(1)}`;
        })
        .filter(Boolean);
      if (pts.length > 1) {
        const dots = pts
          .map((p) => {
            const [x, y] = p.split(',');
            return `<circle cx="${x}" cy="${y}" r="3" fill="#ffffff" stroke="#52525b" stroke-width="1.8" />`;
          })
          .join('');
        baselineLine = `
          <polyline points="${pts.join(' ')}" fill="none" stroke="#52525b" stroke-width="1.8" stroke-dasharray="4 3" />
          ${dots}
        `;
      }
    }

    container.innerHTML = `
      <svg class="year-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="按成员出道年份的准确率柱状图">
        ${gridTicks.join('')}
        ${bars.join('')}
        ${baselineLine}
      </svg>
    `;
  }

  function renderSamples() {
    const grid = document.getElementById('samples-grid');
    const filtered = state.samples.filter((s) => {
      if (state.sampleFilter === 'all') return true;
      if (state.sampleFilter === 'multimodal') return s.modality === 'multimodal';
      if (state.sampleFilter === 'text_mcq') return s.modality === 'text' && s.question_type === 'multiple_choice';
      if (state.sampleFilter === 'short_answer') return s.question_type === 'short_answer';
      return true;
    });

    grid.innerHTML = filtered
      .map((s) => {
        const isMM = s.modality === 'multimodal';
        const diffClass = `badge-diff-${s.difficulty || 'medium'}`;
        const qtypeLabel = s.question_type === 'multiple_choice' ? '单选题' : '简答题';

        const imgHtml = s.image_path
          ? `<button type="button" class="sample-image-btn" data-lightbox-src="${esc(s.image_path)}" data-lightbox-caption="${esc(s.id)} · ${esc(s.dimension_zh)}">
               <img src="${esc(s.image_path)}" alt="${esc(s.id)} 官方立绘评测图" loading="lazy" />
             </button>`
          : '';

        const optsHtml = s.options
          ? `<ul class="sample-options">
               ${['A', 'B', 'C', 'D']
                 .filter((k) => s.options[k] !== undefined)
                 .map(
                   (k) =>
                     `<li class="sample-option" data-opt-key="${k}"><strong>${k}.</strong>${esc(s.options[k])}</li>`
                 )
                 .join('')}
             </ul>`
          : '';

        let predsHtml = '';
        if (Array.isArray(s.model_predictions) && s.model_predictions.length) {
          const itemsHtml = s.model_predictions
            .map(
              (mp) => `
              <div class="sample-pred-row">
                <span class="sample-pred-model">${esc(mp.model_name)}</span>
                <span class="sample-pred-val mono">${esc(mp.prediction || '(空)')}</span>
                <span class="pred-status ${mp.correct ? 'is-ok' : 'is-err'}">${mp.correct ? '✓' : '✗'}</span>
              </div>
            `
            )
            .join('');
          predsHtml = `<div class="sample-preds-list"><div class="sample-preds-title">各模型实测作答：</div>${itemsHtml}</div>`;
        } else if (s.reference_prediction !== undefined && s.reference_prediction !== null) {
          predsHtml = `<p>
            <strong>${esc(s.reference_model_name)} 作答：</strong>
            <span class="mono">${esc(s.reference_prediction || '(空)')}</span>
            <span class="pred-status ${s.reference_correct ? 'is-ok' : 'is-err'}">${s.reference_correct ? '正确 ✓' : '错误 ✗'}</span>
          </p>`;
        }

        const answerDisplay =
          s.question_type === 'multiple_choice' && s.answer_text && s.answer_text !== s.answer
            ? `${s.answer}（${s.answer_text}）`
            : s.answer;

        return `
          <article class="sample-card" data-correct-answer="${esc(s.answer)}">
            <div class="sample-head">
              <span class="sample-id">${esc(s.id)}</span>
              <div class="sample-tags">
                <span class="badge ${isMM ? 'badge-mm' : 'badge-model'}">${isMM ? '多模态' : '纯文本'}</span>
                <span class="badge badge-baseline">${esc(s.dimension_zh)}</span>
                <span class="badge badge-baseline">${qtypeLabel}</span>
                <span class="badge ${diffClass}">${esc(s.difficulty)}</span>
              </div>
            </div>
            ${imgHtml}
            <p class="sample-q">${esc(s.question)}</p>
            ${optsHtml}
            <div class="sample-actions">
              <button type="button" class="reveal-toggle" aria-expanded="false">查看标准答案与模型作答</button>
              <span class="score-sub">${esc(s.target_branch || '')}</span>
            </div>
            <div class="sample-answer-box" hidden>
              <p><strong>标准答案：</strong><span class="mono">${esc(answerDisplay)}</span></p>
              <p><strong>解析：</strong>${esc(s.explanation || '—')}</p>
              ${predsHtml}
            </div>
          </article>
        `;
      })
      .join('');
  }

  function exportCSV() {
    const entries = getFilteredEntries();
    const header = [
      'Rank_Overall',
      'Rank_Text',
      'Name',
      'Model_ID',
      'Organization',
      'Type',
      'Scope',
      'Overall_Acc',
      'Text_Acc',
      'Multimodal_Acc',
      'MCQ_Acc',
      'ShortAnswer_Acc',
      'Member_Recall',
      'Member_Mastery',
      'Eval_Date',
    ];
    const rows = entries.map((e) => {
      const mm = e.breakdown.modality.multimodal;
      return [
        e.rank ?? '',
        e.rank_text ?? '',
        `"${e.name.replace(/"/g, '""')}"`,
        e.model_id,
        e.organization,
        e.type,
        e.eval_scope || 'full',
        (e.overall.accuracy * 100).toFixed(2),
        (e.breakdown.modality.text.accuracy * 100).toFixed(2),
        mm ? (mm.accuracy * 100).toFixed(2) : 'N/A',
        (e.breakdown.question_type.multiple_choice.accuracy * 100).toFixed(2),
        (e.breakdown.question_type.short_answer.accuracy * 100).toFixed(2),
        (e.breadth_metrics.member_recall_rate * 100).toFixed(2),
        (e.breadth_metrics.member_mastery_rate * 100).toFixed(2),
        e.eval_date,
      ];
    });
    const csv = [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `virtuareal_bench_leaderboard_${state.data.benchmark.version}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function openLightbox(src, caption) {
    const lb = document.getElementById('lightbox');
    document.getElementById('lightbox-img').src = src;
    document.getElementById('lightbox-img').alt = caption || '';
    document.getElementById('lightbox-caption').textContent = caption || '';
    lb.hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeLightbox() {
    const lb = document.getElementById('lightbox');
    lb.hidden = true;
    document.getElementById('lightbox-img').src = '';
    document.body.style.overflow = '';
  }

  function bindEvents() {
    document.querySelectorAll('.view-tabs .tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.view-tabs .tab-btn').forEach((b) => {
          b.classList.remove('is-active');
          b.setAttribute('aria-selected', 'false');
        });
        btn.classList.add('is-active');
        btn.setAttribute('aria-selected', 'true');
        state.view = btn.dataset.view;
        state.sortKey = VIEW_DEFAULT_SORT[state.view] || 'overall';
        state.sortDir = 'desc';
        renderTable();
      });
    });

    document.querySelectorAll('#leaderboard-table thead th[data-sort]').forEach((th) => {
      th.addEventListener('click', () => {
        const key = th.dataset.sort;
        if (state.sortKey === key) {
          state.sortDir = state.sortDir === 'desc' ? 'asc' : 'desc';
        } else {
          state.sortKey = key;
          state.sortDir = key === 'rank' || key === 'name' ? 'asc' : 'desc';
        }
        renderTable();
      });
    });

    document.getElementById('leaderboard-tbody').addEventListener('click', (ev) => {
      const tr = ev.target.closest('tr[data-model-id]');
      if (!tr) return;
      state.selectedModelId = tr.dataset.modelId;
      document.getElementById('analysis-model-select').value = state.selectedModelId;
      renderTable();
      renderAnalysis();
    });

    document.getElementById('model-search').addEventListener('input', (ev) => {
      state.search = ev.target.value;
      renderTable();
    });

    document.getElementById('toggle-baseline').addEventListener('change', (ev) => {
      state.showBaseline = ev.target.checked;
      renderTable();
    });

    document.getElementById('analysis-model-select').addEventListener('change', (ev) => {
      state.selectedModelId = ev.target.value;
      renderTable();
      renderAnalysis();
    });

    document.getElementById('toggle-compare-baseline').addEventListener('change', (ev) => {
      state.compareBaseline = ev.target.checked;
      renderAnalysis();
    });

    document.getElementById('btn-export-csv').addEventListener('click', exportCSV);

    document.getElementById('sample-filters').addEventListener('click', (ev) => {
      const btn = ev.target.closest('.filter-pill');
      if (!btn) return;
      document.querySelectorAll('.filter-pill').forEach((b) => b.classList.remove('is-active'));
      btn.classList.add('is-active');
      state.sampleFilter = btn.dataset.filter;
      renderSamples();
    });

    document.getElementById('samples-grid').addEventListener('click', (ev) => {
      const revealBtn = ev.target.closest('.reveal-toggle');
      if (revealBtn) {
        const card = revealBtn.closest('.sample-card');
        const box = card.querySelector('.sample-answer-box');
        const isHidden = box.hidden;
        box.hidden = !isHidden;
        revealBtn.setAttribute('aria-expanded', String(isHidden));
        revealBtn.textContent = isHidden ? '隐藏答案与模型作答' : '查看标准答案与模型作答';
        const correctKey = card.dataset.correctAnswer;
        card.querySelectorAll('.sample-option').forEach((li) => {
          li.classList.toggle('is-correct-reveal', isHidden && li.dataset.optKey === correctKey);
        });
        return;
      }

      const imgBtn = ev.target.closest('.sample-image-btn');
      if (imgBtn) {
        openLightbox(imgBtn.dataset.lightboxSrc, imgBtn.dataset.lightboxCaption);
      }
    });

    document.getElementById('lightbox-backdrop').addEventListener('click', closeLightbox);
    document.getElementById('lightbox-close').addEventListener('click', closeLightbox);
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && !document.getElementById('lightbox').hidden) {
        closeLightbox();
      }
    });

    document.querySelectorAll('[data-copy-target]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const target = document.getElementById(btn.dataset.copyTarget);
        if (!target) return;
        try {
          await navigator.clipboard.writeText(target.textContent);
          const orig = btn.textContent;
          btn.textContent = '已复制 ✓';
          setTimeout(() => {
            btn.textContent = orig;
          }, 1600);
        } catch {
          const range = document.createRange();
          range.selectNodeContents(target);
          const sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        }
      });
    });
  }

  async function init() {
    bindEvents();
    try {
      const bust = Date.now();
      const [lbRes, samplesRes] = await Promise.all([
        fetch(`data/leaderboard.json?t=${bust}`, { cache: 'no-cache' }),
        fetch(`data/samples.json?t=${bust}`, { cache: 'no-cache' }),
      ]);
      if (!lbRes.ok) throw new Error(`HTTP ${lbRes.status}`);
      state.data = await lbRes.json();
      if (samplesRes.ok) {
        const sp = await samplesRes.json();
        state.samples = sp.samples || [];
      }

      const firstModel = state.data.entries.find((e) => e.type === 'model') || state.data.entries[0];
      state.selectedModelId = firstModel ? firstModel.id : null;

      renderHeaderSpecs();
      populateModelSelect();
      renderTable();
      renderAnalysis();
      renderSamples();
      window.dispatchEvent(new CustomEvent('vrb:leaderboard-ready'));
    } catch (err) {
      document.getElementById('leaderboard-tbody').innerHTML =
        `<tr><td colspan="10" class="loading-cell">加载排行榜数据失败：${esc(err.message)}</td></tr>`;
    }
  }

  window.VRB = {
    openLightbox,
    getLeaderboardData: () => state.data,
  };

  init();
})();
