function extractText() {
  let text = document.body ? document.body.innerText : "";
  // Collapse runs of blank lines
  text = text.replace(/\n{3,}/g, "\n\n").trim();
  return text.slice(0, 8000);
}

function sendText() {
  const text = extractText();
  if (text.length < 50) return; // skip nearly-empty pages
  chrome.runtime.sendMessage({ type: "PAGE_TEXT", text });
}

sendText();

// Re-fire on SPA title changes (covers soft-navigation)
let lastTitle = document.title;
new MutationObserver(() => {
  if (document.title !== lastTitle) {
    lastTitle = document.title;
    sendText();
  }
}).observe(document.querySelector("head") || document.documentElement, {
  subtree: true,
  childList: true,
  characterData: true,
});
