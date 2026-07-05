const state = {
  funds: [],
  messages: [],
  recent: [],
  busy: false
};

const elements = {
  fundList: document.querySelector("#fundList"),
  messages: document.querySelector("#messages"),
  recentList: document.querySelector("#recentList"),
  form: document.querySelector("#chatForm"),
  input: document.querySelector("#chatInput"),
  sendButton: document.querySelector("#sendButton")
};

const quickPromptTemplates = [
  {
    label: fund => `NAV of ${fund.name}`,
    build: fund => `What is the NAV of ${fund.name}?`
  },
  {
    label: fund => `Risk level for ${fund.name}`,
    build: fund => `What is the risk level for ${fund.name}?`
  },
  {
    label: fund => `Holdings in ${fund.name}`,
    build: fund => `What are the top holdings of ${fund.name}?`
  },
  {
    label: fund => `Benchmark for ${fund.name}`,
    build: fund => `What is the benchmark for ${fund.name}?`
  }
];

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setBusy(isBusy) {
  state.busy = isBusy;
  elements.input.disabled = isBusy;
  elements.sendButton.disabled = isBusy;
  elements.input.placeholder = isBusy ? "Checking tracked fund sources..." : "Ask about NAV, fees, holdings, benchmark, or risk...";
}

function addMessage(message) {
  state.messages.push({
    id: crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()),
    ...message
  });
  renderMessages();
}

function addRecent(prompt) {
  state.recent = [prompt, ...state.recent.filter(item => item !== prompt)].slice(0, 5);
  renderRecent();
}

function responseLabel(type) {
  const labels = {
    answer: "Source grounded",
    refusal: "Safety refusal",
    clarification: "Clarification",
    unsupported: "Unsupported fund",
    unavailable: "Unavailable"
  };
  return labels[type] || "Response";
}

function renderMessages() {
  const staticDate = '<span class="date-pill">Today</span>';
  const html = state.messages.map(message => {
    if (message.role === "user") {
      return `
        <div class="message-row user">
          <div class="bubble"><p>${escapeHtml(message.text)}</p></div>
        </div>
      `;
    }

    if (message.loading) {
      return `
        <div class="message-row assistant">
          <div class="bot-avatar"><span class="material-symbols-outlined" aria-hidden="true">smart_toy</span></div>
          <div class="bubble">
            <span class="typing" aria-label="Loading response"><span></span><span></span><span></span></span>
          </div>
        </div>
      `;
    }

    return `
      <div class="message-row assistant">
        <div class="bot-avatar"><span class="material-symbols-outlined" aria-hidden="true">smart_toy</span></div>
        <div class="bubble">
          <span class="status-label ${escapeHtml(message.type)}">${escapeHtml(responseLabel(message.type))}</span>
          ${renderAnswerText(message.answer)}
          ${renderOptions(message.options || [], message.prompt)}
          ${renderSources(message.sources || [], message)}
        </div>
      </div>
    `;
  }).join("");

  elements.messages.innerHTML = staticDate + html + renderQuickPrompts();
  elements.messages.scrollTop = elements.messages.scrollHeight;
}

function renderAnswerText(answer) {
  return String(answer || "")
    .split(/\n{2,}/)
    .filter(Boolean)
    .map(paragraph => `<p>${escapeHtml(paragraph)}</p>`)
    .join("");
}

function renderSources(sources, message) {
  if (!sources.length && !message.fundName) {
    return "";
  }

  const source = sources[0] || {};
  const rows = [
    ["Fund Name", message.fundName || source.fundName],
    ["Source", source.url ? `<a href="${escapeHtml(source.url)}" target="_blank" rel="noreferrer">Groww source</a>` : "No source returned"],
    ["Fetched", source.fetchedAt]
  ].filter(([, value]) => value);

  if (!rows.length) {
    return "";
  }

  return `
    <div class="source-card">
      <div class="source-card-inner">
        ${rows.map(([label, value]) => `
          <div class="source-row">
            <span>${escapeHtml(label)}</span>
            <span>${String(value).startsWith("<a ") ? value : escapeHtml(value)}</span>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function renderOptions(options, prompt) {
  if (!options.length) {
    return "";
  }

  return `
    <div class="option-card">
      <div class="option-card-inner">
        <div class="option-buttons">
          ${options.map(option => `
            <button
              class="chip"
              type="button"
              data-select-fund="${escapeHtml(option.id)}"
              data-option-name="${escapeHtml(option.name)}"
              data-option-prompt="${escapeHtml(prompt || "")}"
            >
              ${escapeHtml(option.name)}
            </button>
          `).join("")}
        </div>
      </div>
    </div>
  `;
}

function renderQuickPrompts() {
  const prompts = buildQuickPrompts();
  if (!prompts.length || state.busy) {
    return "";
  }
  return `
    <div class="quick-prompts">
      ${prompts.map(prompt => `
        <button class="chip" type="button" data-prompt="${escapeHtml(prompt.text)}">
          ${escapeHtml(prompt.label)}
        </button>
      `).join("")}
    </div>
  `;
}

function buildQuickPrompts() {
  if (!state.funds.length) {
    return [];
  }

  return quickPromptTemplates.map((template, index) => {
    const fund = state.funds[index % state.funds.length];
    return {
      label: template.label(fund),
      text: template.build(fund)
    };
  });
}

function renderFunds() {
  if (!state.funds.length) {
    elements.fundList.innerHTML = '<span class="empty-state">No tracked funds available</span>';
    return;
  }

  elements.fundList.innerHTML = state.funds.map(fund => `
    <div class="fund-item">
      ${escapeHtml(fund.name)}
    </div>
  `).join("");
}

function renderRecent() {
  if (!state.recent.length) {
    elements.recentList.innerHTML = '<span class="empty-state">No searches yet</span>';
    return;
  }
  elements.recentList.innerHTML = state.recent
    .map(item => `<div class="recent-item">${escapeHtml(item)}</div>`)
    .join("");
}

async function loadFunds() {
  try {
    const response = await fetch("/funds");
    if (!response.ok) {
      throw new Error(`Funds request failed with HTTP ${response.status}`);
    }
    const payload = await response.json();
    state.funds = payload.funds || [];
    renderFunds();
    const exampleNames = state.funds.slice(0, 3).map(fund => fund.name).join(", ");
    addMessage({
      role: "assistant",
      type: "answer",
      answer: `Ask factual questions about supported tracked funds${exampleNames ? ` such as ${exampleNames}` : ""}. Include the fund name in your question for the most direct answer.`,
      sources: []
    });
  } catch (error) {
    addMessage({
      role: "assistant",
      type: "unavailable",
      answer: "I could not load the tracked fund registry. Please check that the backend can read the metadata database.",
      sources: []
    });
  }
}

async function submitPrompt(prompt, options = {}) {
  const normalized = String(prompt || "").trim();
  if (!normalized || state.busy) {
    return;
  }

  const selectedFundId = options.selectedFundId || "";
  const displayText = options.displayText || normalized;

  addMessage({ role: "user", text: displayText });
  addRecent(displayText);
  elements.input.value = "";
  setBusy(true);

  const loadingId = "loading";
  state.messages.push({ id: loadingId, role: "assistant", loading: true });
  renderMessages();

  try {
    const payload = { message: normalized };
    if (selectedFundId) {
      payload.selectedFundId = selectedFundId;
    }

    const response = await fetch("/chat", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload)
    });

    if (!response.ok) {
      const errorPayload = await response.json().catch(() => ({}));
      throw new Error(errorPayload.detail || `Chat request failed with HTTP ${response.status}`);
    }

    const answer = await response.json();
    replaceLoading({
      role: "assistant",
      type: answer.type,
      answer: answer.answer,
      sources: answer.sources || [],
      options: answer.options || [],
      prompt: normalized,
      fundName: answer.fundName,
      fundId: answer.fundId
    });
  } catch (error) {
    replaceLoading({
      role: "assistant",
      type: "unavailable",
      answer: "I could not complete that request right now. If this is a factual fund question, make sure Chroma and Groq are configured for live answers.",
      sources: []
    });
  } finally {
    setBusy(false);
    renderFunds();
    elements.input.focus();
  }
}

function replaceLoading(message) {
  const index = state.messages.findIndex(item => item.loading);
  if (index >= 0) {
    state.messages.splice(index, 1, {
      id: crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()),
      ...message
    });
  } else {
    state.messages.push(message);
  }
  renderMessages();
}

elements.form.addEventListener("submit", event => {
  event.preventDefault();
  submitPrompt(elements.input.value);
});

elements.messages.addEventListener("click", event => {
  const promptButton = event.target.closest("[data-prompt]");
  if (promptButton) {
    submitPrompt(promptButton.dataset.prompt);
    return;
  }

  const selectButton = event.target.closest("[data-select-fund]");
  if (selectButton) {
    const prompt = selectButton.dataset.optionPrompt || "";
    const optionName = selectButton.dataset.optionName || "selected fund";
    submitPrompt(prompt, {
      selectedFundId: selectButton.dataset.selectFund,
      displayText: `${prompt} (${optionName})`
    });
  }
});

loadFunds();
