(() => {
  const form = document.getElementById('chat-form');
  const input = document.getElementById('question');
  const sendButton = document.getElementById('send-button');
  const messages = document.getElementById('messages');
  const variant = document.getElementById('variant');
  const charCount = document.getElementById('char-count');
  const chatTab = document.getElementById('chat-tab');
  const benchmarkTab = document.getElementById('benchmark-tab');
  const chatPanel = document.getElementById('chat-panel');
  const benchmarkPanel = document.getElementById('benchmark-panel');
  let pending = false;

  const variantNames = {
    baseline: 'Baseline',
    v1: 'Optimized V1 · live',
    v2: 'Optimized V2 · live',
  };
  const variantNotes = {
    baseline: 'Sends the full knowledge base with each question.',
    v1: 'Uses the current retrieval and routing implementation.',
    v2: 'Adds a completeness instruction to retrieval and routing.',
  };

  function scrollLatest() {
    messages.scrollTop = messages.scrollHeight;
  }

  function addMessage(text, role, options = {}) {
    const article = document.createElement('article');
    article.className = `message ${role}-message${options.error ? ' error-message' : ''}${options.typing ? ' typing' : ''}`;
    if (role === 'assistant') {
      const avatar = document.createElement('div');
      avatar.className = 'message-avatar';
      avatar.setAttribute('aria-hidden', 'true');
      avatar.textContent = 'b.';
      article.appendChild(avatar);
    }
    const wrap = document.createElement('div');
    wrap.className = 'bubble-wrap';
    const speaker = document.createElement('p');
    speaker.className = 'speaker';
    speaker.textContent = role === 'user' ? 'You' : 'Brew Buddy';
    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    bubble.textContent = text;
    wrap.append(speaker, bubble);
    article.appendChild(wrap);
    messages.appendChild(article);
    scrollLatest();
    return article;
  }

  function showDiagnostics(data) {
    document.getElementById('empty-diagnostic').hidden = true;
    const panel = document.getElementById('diagnostics');
    panel.hidden = false;
    document.getElementById('diag-variant').textContent = variantNames[data.variant];
    document.getElementById('diag-source').textContent = data.source === 'local' ? 'Local response' : 'Gemini';
    document.getElementById('diag-tokens').textContent = `${data.input_tokens} / ${data.output_tokens} / ${data.total_tokens}`;
    document.getElementById('diag-latency').textContent = `${Number(data.latency_s).toFixed(3)} s`;
    document.getElementById('diag-cost').textContent = `₹${Number(data.estimated_cost_inr).toFixed(6)}`;
    const entries = document.getElementById('diag-entries');
    entries.replaceChildren();
    if (data.baseline_scope) {
      entries.textContent = 'Full knowledge base';
    } else if (data.entries.length) {
      data.entries.forEach((entry) => {
        const chip = document.createElement('span');
        chip.className = 'entry-chip';
        chip.textContent = `${entry.id} · ${entry.topic}`;
        entries.appendChild(chip);
      });
    } else {
      entries.textContent = 'None';
    }
    document.getElementById('scope-note').hidden = !data.baseline_scope;
  }

  function setActiveTab(selected) {
    const chatSelected = selected === 'chat';
    chatTab.classList.toggle('active', chatSelected);
    benchmarkTab.classList.toggle('active', !chatSelected);
    chatTab.setAttribute('aria-selected', String(chatSelected));
    benchmarkTab.setAttribute('aria-selected', String(!chatSelected));
    chatPanel.hidden = !chatSelected;
    benchmarkPanel.hidden = chatSelected;
    if (!chatSelected && !benchmarkPanel.dataset.loaded) loadBenchmark();
  }

  function metricRow(label, values) {
    const row = document.createElement('tr');
    const name = document.createElement('td');
    name.textContent = label;
    row.appendChild(name);
    ['baseline', 'v1', 'v2'].forEach((key) => {
      const cell = document.createElement('td');
      cell.textContent = values[key];
      row.appendChild(cell);
    });
    return row;
  }

  function fillBenchmark(targetId, series) {
    const body = document.getElementById(targetId);
    const accuracy = (item) => `${item.good}/${item.graded} (${item.accuracy.toFixed(1)}%)`;
    body.replaceChildren(
      metricRow('Rubric accuracy', Object.fromEntries(Object.entries(series).map(([k, v]) => [k, accuracy(v)]))),
      metricRow('Average total tokens', Object.fromEntries(Object.entries(series).map(([k, v]) => [k, v.avg_total_tokens.toFixed(2)]))),
      metricRow('Average latency', Object.fromEntries(Object.entries(series).map(([k, v]) => [k, `${v.avg_latency_s.toFixed(3)} s`]))),
      metricRow('Estimated INR / 1,000 questions', Object.fromEntries(Object.entries(series).map(([k, v]) => [k, `₹${v.cost_inr_per_1000.toFixed(4)}`]))),
    );
  }

  async function loadBenchmark() {
    const errorBox = document.getElementById('benchmark-error');
    try {
      const response = await fetch('/api/benchmark');
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Benchmark data is unavailable.');
      fillBenchmark('original-metrics', data.original);
      fillBenchmark('heldout-metrics', data.heldout);
      const baseline = data.original.baseline;
      const v2 = data.original.v2;
      const reduction = (before, after) => `${((before - after) / before * 100).toFixed(1)}%`;
      document.getElementById('improvement-tokens').textContent = reduction(baseline.avg_total_tokens, v2.avg_total_tokens);
      document.getElementById('improvement-cost').textContent = reduction(baseline.cost_inr_per_1000, v2.cost_inr_per_1000);
      document.getElementById('improvement-latency').textContent = reduction(baseline.avg_latency_s, v2.avg_latency_s);
      benchmarkPanel.dataset.loaded = 'true';
    } catch (error) {
      errorBox.textContent = error.message || 'Recorded evaluation data is temporarily unavailable.';
      errorBox.hidden = false;
    }
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (pending) return;
    const question = input.value.trim();
    if (!question || question.length > 500) return;
    pending = true;
    sendButton.disabled = true;
    addMessage(question, 'user');
    input.value = '';
    charCount.textContent = '0 / 500';
    const loading = addMessage('Brewing a reply…', 'assistant', { typing: true });
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, variant: variant.value }),
      });
      const data = await response.json();
      loading.remove();
      if (!response.ok) {
        addMessage(data.error || 'Sorry, something went wrong. Please try again.', 'assistant', { error: true });
      } else {
        addMessage(data.answer, 'assistant');
        showDiagnostics(data);
      }
    } catch (_) {
      loading.remove();
      addMessage('Sorry, I couldn’t reach Brew Buddy just now. Please check your connection and try again.', 'assistant', { error: true });
    } finally {
      pending = false;
      sendButton.disabled = false;
      input.focus();
      scrollLatest();
    }
  });

  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (!pending) form.requestSubmit();
    }
  });
  input.addEventListener('input', () => {
    charCount.textContent = `${input.value.length} / 500`;
  });
  document.getElementById('suggestions').addEventListener('click', (event) => {
    const button = event.target.closest('.suggestion');
    if (!button) return;
    input.value = button.textContent;
    input.dispatchEvent(new Event('input'));
    input.focus();
  });
  document.getElementById('clear-chat').addEventListener('click', () => {
    if (pending) return;
    messages.replaceChildren();
    addMessage('Hi there! I’m Brew Buddy. Whether you’re brewing your first batch or checking on an order, I’m happy to help. What’s on your mind?', 'assistant');
  });
  variant.addEventListener('change', () => {
    document.getElementById('variant-note').textContent = variantNotes[variant.value];
  });
  chatTab.addEventListener('click', () => setActiveTab('chat'));
  benchmarkTab.addEventListener('click', () => setActiveTab('benchmark'));
})();
