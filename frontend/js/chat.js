const token = localStorage.getItem("askmydocs_token");
if (!token) {
  window.location.replace("/");
}

const fileInput = document.querySelector("#document-file");
const uploadStatus = document.querySelector("#upload-status");
const documentList = document.querySelector("#document-list");
const messageList = document.querySelector("#message-list");
const welcomeState = document.querySelector("#welcome-state");
const chatForm = document.querySelector("#chat-form");
const questionInput = document.querySelector("#question");
const sendButton = document.querySelector("#send-button");
const conversationPane = document.querySelector("#conversation");

document.querySelector("#user-email").textContent = localStorage.getItem("askmydocs_email") || "Your account";
document.querySelector("#user-avatar").textContent = (localStorage.getItem("askmydocs_email") || "U").slice(0, 1).toUpperCase();

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, ...(options.headers || {}) },
  });
  if (response.status === 401) {
    localStorage.removeItem("askmydocs_token");
    localStorage.removeItem("askmydocs_email");
    window.location.replace("/");
    throw new Error("Please sign in again.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.detail || "The request could not be completed.");
  }
  return response;
}

function renderDocuments(documents) {
  documentList.replaceChildren();
  document.querySelector("#document-count").textContent = String(documents.length);
  for (const item of documents) {
    const row = document.createElement("li");
    row.className = "document-item";
    const icon = document.createElement("span");
    icon.className = "file-icon";
    icon.textContent = item.filename.split(".").pop().slice(0, 3).toUpperCase();
    const name = document.createElement("span");
    name.className = "document-name";
    name.title = item.filename;
    name.textContent = item.filename;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "delete-document";
    remove.setAttribute("aria-label", `Delete ${item.filename}`);
    remove.textContent = "×";
    remove.addEventListener("click", async () => {
      try {
        await api(`/documents/${item.id}`, { method: "DELETE" });
        await loadDocuments();
      } catch (error) {
        uploadStatus.textContent = error.message;
      }
    });
    row.append(icon, name, remove);
    documentList.append(row);
  }
}

async function loadDocuments() {
  try {
    const response = await api("/documents");
    renderDocuments(await response.json());
  } catch (error) {
    uploadStatus.textContent = error.message;
  }
}

document.querySelector("#choose-file").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", async () => {
  const file = fileInput.files[0];
  if (!file) return;
  uploadStatus.textContent = `Adding ${file.name}…`;
  const body = new FormData();
  body.append("file", file);
  try {
    await api("/documents", { method: "POST", body });
    uploadStatus.textContent = "Document added and ready to search.";
    await loadDocuments();
  } catch (error) {
    uploadStatus.textContent = error.message;
  } finally {
    fileInput.value = "";
  }
});

function addUserMessage(text) {
  const wrapper = document.createElement("div");
  wrapper.className = "message message-user";
  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.textContent = text;
  wrapper.append(bubble);
  messageList.append(wrapper);
  return wrapper;
}

function addAssistantMessage() {
  const wrapper = document.createElement("div");
  wrapper.className = "message message-assistant";
  const mark = document.createElement("span");
  mark.className = "assistant-mark";
  mark.textContent = "✳";
  const content = document.createElement("div");
  content.className = "answer-content";
  const typing = document.createElement("div");
  typing.className = "typing-indicator";
  typing.innerHTML = "<span></span><span></span><span></span>";
  content.append(typing);
  wrapper.append(mark, content);
  messageList.append(wrapper);
  return content;
}

function renderCitations(container, citations) {
  if (!citations.length) return;
  const list = document.createElement("div");
  list.className = "citation-list";
  citations.forEach((citation, index) => {
    const card = document.createElement("article");
    card.className = "citation-card";
    const source = document.createElement("div");
    source.className = "citation-source";
    const number = document.createElement("span");
    number.className = "citation-number";
    number.textContent = String(index + 1);
    const label = document.createElement("span");
    label.textContent = citation.page_number
      ? `${citation.filename} · page ${citation.page_number}`
      : `${citation.filename} · chunk ${citation.chunk_index + 1}`;
    source.append(number, label);
    const excerpt = document.createElement("p");
    excerpt.textContent = citation.text;
    card.append(source, excerpt);
    list.append(card);
  });
  container.append(list);
}

async function readSse(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      const frame = buffer.slice(0, boundary).replace(/\r/g, "");
      buffer = buffer.slice(boundary + 2);
      const event = frame.match(/^event:\s*(.+)$/m)?.[1];
      const data = frame.match(/^data:\s*(.+)$/m)?.[1];
      if (event && data) onEvent(event, JSON.parse(data));
      boundary = buffer.indexOf("\n\n");
    }
    if (done) break;
  }
}

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question || sendButton.disabled) return;
  welcomeState.hidden = true;
  addUserMessage(question);
  const answer = addAssistantMessage();
  let answerText = "";
  questionInput.value = "";
  sendButton.disabled = true;
  try {
    const response = await api("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    await readSse(response, (eventName, data) => {
      if (eventName === "token") {
        if (answer.querySelector(".typing-indicator")) answer.replaceChildren();
        answerText += data.text;
        answer.textContent = answerText;
      } else if (eventName === "citations") {
        renderCitations(answer, data);
      } else if (eventName === "error") {
        throw new Error(data.detail);
      }
    });
  } catch (error) {
    answer.textContent = error.message || "The answer could not be generated.";
  } finally {
    sendButton.disabled = false;
    questionInput.focus();
    conversationPane.scrollTop = conversationPane.scrollHeight;
  }
});

for (const suggestion of document.querySelectorAll(".suggestion")) {
  suggestion.addEventListener("click", () => {
    questionInput.value = suggestion.textContent;
    questionInput.focus();
  });
}

document.querySelector("#sign-out").addEventListener("click", () => {
  localStorage.removeItem("askmydocs_token");
  localStorage.removeItem("askmydocs_email");
  window.location.assign("/");
});

questionInput.addEventListener("input", () => {
  questionInput.style.height = "auto";
  questionInput.style.height = `${Math.min(questionInput.scrollHeight, 140)}px`;
});

loadDocuments();
