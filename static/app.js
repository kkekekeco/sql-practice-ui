const questionSelect = document.getElementById("questionSelect");
const questionTitle = document.getElementById("questionTitle");
const questionPrompt = document.getElementById("questionPrompt");
const questionSchema = document.getElementById("questionSchema");
const hintsSection = document.getElementById("hintsSection");
const questionHints = document.getElementById("questionHints");

const sqlInput = document.getElementById("sqlInput");
const submitBtn = document.getElementById("submitBtn");
const resetBtn = document.getElementById("resetBtn");
const result = document.getElementById("result");

let currentQuestionId = null;

function storageKey(questionId) {
  return `sqlPractice:${questionId}`;
}

function showResult(message) {
  result.classList.remove("hidden");
  result.textContent = message;
}

function clearResult() {
  result.classList.add("hidden");
  result.textContent = "";
}

async function fetchJson(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = "Request failed";
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      detail = await res.text();
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return await res.json();
}

async function loadQuestionList() {
  const items = await fetchJson("/api/questions");
  questionSelect.innerHTML = "";
  for (const q of items) {
    const opt = document.createElement("option");
    opt.value = q.id;
    opt.textContent = `${q.id} — ${q.title}`;
    questionSelect.appendChild(opt);
  }
  if (items.length > 0) {
    await selectQuestion(items[0].id);
  }
}

function renderHints(hints) {
  questionHints.innerHTML = "";
  if (!Array.isArray(hints) || hints.length === 0) {
    hintsSection.classList.add("hidden");
    return;
  }
  hintsSection.classList.remove("hidden");
  for (const h of hints) {
    const li = document.createElement("li");
    li.textContent = String(h);
    questionHints.appendChild(li);
  }
}

async function selectQuestion(questionId) {
  currentQuestionId = questionId;
  clearResult();
  const q = await fetchJson(`/api/questions/${encodeURIComponent(questionId)}`);
  questionTitle.textContent = `${q.id} — ${q.title}`;
  questionPrompt.textContent = q.prompt || "";
  questionSchema.textContent = q.schema || "";
  renderHints(q.hints || []);
  questionSelect.value = q.id;

  const saved = localStorage.getItem(storageKey(questionId));
  sqlInput.value = saved || "";
  sqlInput.focus();
}

async function showAnswer() {
  clearResult();
  if (!currentQuestionId) {
    showResult("No question selected");
    return;
  }
  const sql = sqlInput.value || "";
  localStorage.setItem(storageKey(currentQuestionId), sql);

  try {
    const data = await fetchJson(`/api/questions/${encodeURIComponent(currentQuestionId)}/answer`);
    const sample = String(data.sample_sql || "");
    showResult(`Sample answer:\n${sample}`);
  } catch (err) {
    showResult(String(err.message || err));
  }
}

function resetEditor() {
  clearResult();
  if (!currentQuestionId) return;
  localStorage.removeItem(storageKey(currentQuestionId));
  sqlInput.value = "";
  sqlInput.focus();
}

questionSelect.addEventListener("change", async (e) => {
  const nextId = e.target.value;
  await selectQuestion(nextId);
});

submitBtn.addEventListener("click", showAnswer);
resetBtn.addEventListener("click", resetEditor);

sqlInput.addEventListener("input", () => {
  if (!currentQuestionId) return;
  localStorage.setItem(storageKey(currentQuestionId), sqlInput.value || "");
});

window.addEventListener("load", async () => {
  try {
    await loadQuestionList();
  } catch (err) {
    showResult(String(err.message || err));
  }
});
