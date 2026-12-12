(() => {
  const form = document.getElementById('chat-form');
  const input = document.getElementById('question');
  const sendButton = document.getElementById('send-button');
  const messages = document.getElementById('messages');
  const variant = document.getElementById('variant');
  const conversationToggle = document.getElementById('conversation-toggle');
  const clearButton = document.getElementById('clear-chat');
  const charCount = document.getElementById('char-count');
  const chatTab = document.getElementById('chat-tab');
  const benchmarkTab = document.getElementById('benchmark-tab');
  const chatPanel = document.getElementById('chat-panel');
  const benchmarkPanel = document.getElementById('benchmark-panel');
  let pending = false;
  let recentExchanges = [];
  let contextGeneration = 0;

  const variantNames = {
    baseline: 'Baseline',
    v1: 'Optimized V1 · live',
    v2: 'Optimized V2 · live',
  };
  const variantNotes = {
    baseline: 'Sends the full knowledge base with each question. Changing versions resets context.',
    v1: 'Uses the current retrieval and routing implementation. Changing versions resets context.',
    v2: 'Adds a completeness instruction and live-only promotional vocabulary matching for retrieval. This post-evaluation enhancement is not in the recorded V2 benchmark. Changing versions resets context.',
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
    document.getElementById('diag-context-mode').textContent = data.conversation_enabled ? 'Enabled' : 'Disabled';
    document.getElementById('diag-context-applied').textContent = data.context_applied ? 'Yes' : 'No';
    document.getElementById('diag-context-topic').textContent = data.context_topic || 'None';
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
      errorBox.hidden = true;
      benchmarkPanel.dataset.loaded = 'true';
    } catch (error) {
      errorBox.textContent = error.message || 'Recorded evaluation data is temporarily unavailable.';
      errorBox.hidden = false;
    }
  }

  function resetContext() {
    recentExchanges = [];
    contextGeneration += 1;
  }

  function setPending(value) {
    pending = value;
    sendButton.disabled = value;
    clearButton.disabled = value;
    variant.disabled = value;
    conversationToggle.disabled = value || variant.value === 'baseline';
  }

  function syncConversationModeNote() {
    const note = document.getElementById('context-mode-note');
    if (variant.value === 'baseline') {
      note.textContent = 'Unavailable for Baseline. Each question is processed independently.';
      conversationToggle.disabled = true;
      return;
    }
    conversationToggle.disabled = pending;
    note.textContent = conversationToggle.checked
      ? 'Enabled. For a clear follow-up, up to two relevant recent question-and-answer exchanges may help resolve references. They are untrusted context; facts must come from retrieved knowledge-base entries.'
      : 'Disabled. Each question is processed independently. Re-enabling starts with empty context.';
  }

  function resetDiagnostics() {
    document.getElementById('diagnostics').hidden = true;
    document.getElementById('empty-diagnostic').hidden = false;
    document.getElementById('scope-note').hidden = true;
    document.getElementById('empty-diagnostic').textContent = 'Send a question to see its response details.';
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (pending) return;
    const question = input.value.trim();
    if (!question || question.length > 500) return;
    setPending(true);
    const requestContextEnabled = variant.value !== 'baseline' && conversationToggle.checked;
    const requestHistory = requestContextEnabled ? recentExchanges.slice(-2) : [];
    const generationAtStart = contextGeneration;
    addMessage(question, 'user');
    input.value = '';
    charCount.textContent = '0 / 500';
    const loading = addMessage('Brewing a reply…', 'assistant', { typing: true });
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question,
          variant: variant.value,
          conversation_enabled: requestContextEnabled,
          history: requestHistory,
        }),
      });
      const data = await response.json();
      loading.remove();
      if (!response.ok) {
        addMessage(data.error || 'Sorry, something went wrong. Please try again.', 'assistant', { error: true });
      } else {
        addMessage(data.answer, 'assistant');
        showDiagnostics(data);
        if (requestContextEnabled && generationAtStart === contextGeneration) {
          recentExchanges.push({ question, answer: data.answer.slice(0, 1000), topic: data.exchange_topic });
          recentExchanges = recentExchanges.slice(-2);
        }
      }
    } catch (_) {
      loading.remove();
      addMessage('Sorry, I couldn’t reach Brew Buddy just now. Please check your connection and try again.', 'assistant', { error: true });
    } finally {
      setPending(false);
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
  clearButton.addEventListener('click', () => {
    if (pending) return;
    resetContext();
    input.value = '';
    charCount.textContent = '0 / 500';
    resetDiagnostics();
    messages.replaceChildren();
    addMessage('Hi there! I’m Brew Buddy. Whether you’re brewing your first batch or checking on an order, I’m happy to help. What’s on your mind?', 'assistant');
  });
  variant.addEventListener('change', () => {
    resetContext();
    document.getElementById('variant-note').textContent = variantNotes[variant.value];
    syncConversationModeNote();
  });
  conversationToggle.addEventListener('change', () => {
    if (!conversationToggle.checked) resetContext();
    syncConversationModeNote();
  });
  chatTab.addEventListener('click', () => setActiveTab('chat'));
  benchmarkTab.addEventListener('click', () => setActiveTab('benchmark'));
  syncConversationModeNote();
})();
