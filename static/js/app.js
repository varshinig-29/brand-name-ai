const form = document.querySelector("#generator-form");
const generateButton = document.querySelector("#generate-button");
const resultsGrid = document.querySelector("#results-grid");
const resultsEmpty = document.querySelector("#results-empty");
const resultTotal = document.querySelector("#result-total");
const notice = document.querySelector("#notice");
const modeBadge = document.querySelector("#mode-badge");
const savedList = document.querySelector("#saved-list");
const savedEmpty = document.querySelector("#saved-empty");
const savedCount = document.querySelector("#saved-count");
const savedHeadingCount = document.querySelector("#saved-heading-count");
const toast = document.querySelector("#toast");

let savedNames = [];
let toastTimer;

function showNotice(message, type = "error") {
  notice.textContent = message;
  notice.classList.toggle("success", type === "success");
  notice.hidden = false;
}

function clearNotice() {
  notice.hidden = true;
  notice.textContent = "";
  notice.classList.remove("success");
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("show"), 2600);
}

async function requestJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    });
  } catch (_error) {
    throw new Error("Could not connect to the app server. Make sure Flask is running and try again.");
  }

  let data;
  try {
    data = await response.json();
  } catch (_error) {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

function makeIconButton(label, symbol, className, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `icon-button ${className || ""}`.trim();
  button.setAttribute("aria-label", label);
  button.title = label;
  button.textContent = symbol;
  button.addEventListener("click", onClick);
  return button;
}

async function copyName(name) {
  try {
    await navigator.clipboard.writeText(name);
    showToast(`Copied “${name}”`);
  } catch (_error) {
    showToast("Clipboard access is unavailable in this browser.");
  }
}

function createResultCard(item, index) {
  const card = document.createElement("article");
  card.className = "result-card";

  const top = document.createElement("div");
  top.className = "result-top";
  const number = document.createElement("span");
  number.className = "result-index";
  number.textContent = `IDEA ${String(index + 1).padStart(2, "0")}`;
  const actions = document.createElement("div");
  actions.className = "result-actions";
  actions.append(
    makeIconButton(`Copy ${item.name}`, "⧉", "", () => copyName(item.name)),
    makeIconButton(`Save ${item.name}`, "♡", "", () => saveName(item)),
  );
  top.append(number, actions);

  const name = document.createElement("h4");
  name.className = "result-name";
  name.textContent = item.name;
  const meaning = document.createElement("p");
  meaning.className = "result-meaning";
  meaning.textContent = item.meaning;
  const description = document.createElement("p");
  description.className = "result-detail";
  description.append(makeLabel("The feel: "), document.createTextNode(item.description));
  const fit = document.createElement("p");
  fit.className = "result-detail";
  fit.append(makeLabel("Why it fits: "), document.createTextNode(item.fit));

  card.append(top, name, meaning, description, fit);
  return card;
}

function makeLabel(text) {
  const label = document.createElement("strong");
  label.textContent = text;
  return label;
}

async function refreshSavedNames() {
  try {
    const data = await requestJson("/api/favorites");
    savedNames = data.favorites;
    renderSavedNames();
  } catch (_error) {
    savedNames = [];
    renderSavedNames();
    showNotice("Could not load saved names from the database. Refresh the page or restart the app.");
  }
}

function renderSavedNames() {
  savedList.replaceChildren();
  const count = savedNames.length;
  savedCount.textContent = String(count);
  savedHeadingCount.textContent = `(${count})`;
  savedEmpty.hidden = count > 0;

  savedNames.forEach((item) => {
    const card = document.createElement("article");
    card.className = "saved-card";
    const copy = document.createElement("div");
    const name = document.createElement("h3");
    name.textContent = item.name;
    const meaning = document.createElement("p");
    meaning.textContent = item.meaning;
    const category = document.createElement("span");
    category.className = "saved-category";
    category.textContent = item.category;
    copy.append(name, meaning, category);

    const actions = document.createElement("div");
    actions.className = "saved-card-actions";
    actions.append(
      makeIconButton(`Copy ${item.name}`, "⧉", "", () => copyName(item.name)),
      makeIconButton(`Delete ${item.name}`, "×", "", () => deleteName(item.id)),
    );
    card.append(copy, actions);
    savedList.append(card);
  });
}

async function saveName(item) {
  const category = document.querySelector("#category").value;
  try {
    await requestJson("/api/favorites", {
      method: "POST",
      body: JSON.stringify({ ...item, category }),
    });
    await refreshSavedNames();
    showToast(`Saved “${item.name}”`);
  } catch (error) {
    showToast(error.message);
  }
}

async function deleteName(id) {
  try {
    await requestJson(`/api/favorites/${id}`, { method: "DELETE" });
    await refreshSavedNames();
    showToast("Removed from saved names");
  } catch (error) {
    showToast(error.message);
  }
}

async function showMode() {
  try {
    const data = await requestJson("/api/status");
    modeBadge.replaceChildren();
    const dot = document.createElement("span");
    dot.className = "mode-dot";
    const aiLabel = data.ai_configured ? "AI mode" : "Demo mode · API key not set";
    const storageLabel = data.favorites_storage || "SQLite";
    modeBadge.append(dot, document.createTextNode(`${aiLabel} · Favorites: ${storageLabel}`));
    modeBadge.classList.toggle("ai-mode", data.ai_configured);
  } catch (_error) {
    modeBadge.textContent = "Server unavailable";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearNotice();
  if (!form.reportValidity()) return;

  const formData = new FormData(form);
  const payload = Object.fromEntries(formData.entries());
  generateButton.disabled = true;
  generateButton.replaceChildren();
  const spinner = document.createElement("span");
  spinner.className = "spinner";
  generateButton.append(spinner, document.createTextNode("Finding your ideas…"));

  try {
    const data = await requestJson("/api/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    resultsGrid.replaceChildren(...data.names.map(createResultCard));
    resultsEmpty.hidden = data.names.length > 0;
    resultTotal.textContent = `${data.names.length} ${data.names.length === 1 ? "idea" : "ideas"}`;
    if (data.mode === "Demo") {
      showNotice("Demo mode is active because AI_API_KEY is not set. Add a key to your .env file for live AI-generated ideas.", "success");
    }
  } catch (error) {
    showNotice(error.message);
  } finally {
    generateButton.disabled = false;
    generateButton.replaceChildren();
    const sparkle = document.createElement("span");
    sparkle.className = "button-sparkle";
    sparkle.textContent = "✦";
    const arrow = document.createElement("span");
    arrow.className = "button-arrow";
    arrow.textContent = "↗";
    generateButton.append(sparkle, document.createTextNode("Generate name ideas"), arrow);
  }
});

showMode();
refreshSavedNames();
