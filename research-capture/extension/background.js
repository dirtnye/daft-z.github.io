const SERVER_URL = "http://127.0.0.1:17389/visits";
const QUEUE_KEY = "visit_queue";
const QUEUE_CAP = 500;

const PRIVACY_BLOCKLIST = [
  "mail.google.com",
  "accounts.google.com",
  "calendar.google.com",
  "outlook.live.com",
  "outlook.office.com",
  "login.microsoftonline.com",
  "appleid.apple.com",
  "github.com/login",
  "github.com/session",
];

function isBlocked(url) {
  try {
    const { hostname, pathname } = new URL(url);
    const full = hostname + pathname;
    return PRIVACY_BLOCKLIST.some((b) => full.startsWith(b));
  } catch {
    return true;
  }
}

// tabId → {url, title, text} waiting for pairing
const pending = {};

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status !== "complete") return;
  if (!tab.url || isBlocked(tab.url)) return;
  pending[tabId] = { url: tab.url, title: tab.title || "", text: null };
});

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg.type !== "PAGE_TEXT") return;
  const tabId = sender.tab?.id;
  if (!tabId || !pending[tabId]) return;
  const entry = pending[tabId];
  entry.text = msg.text;
  delete pending[tabId];
  postVisit({ ...entry, visited_at: new Date().toISOString() });
});

async function postVisit(visit) {
  try {
    const resp = await fetch(SERVER_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(visit),
    });
    if (resp.ok) {
      await flushQueue();
    } else {
      await enqueue(visit);
    }
  } catch {
    await enqueue(visit);
  }
}

async function enqueue(visit) {
  const { visit_queue: q = [] } = await chrome.storage.local.get(QUEUE_KEY);
  if (q.length >= QUEUE_CAP) q.shift();
  q.push(visit);
  await chrome.storage.local.set({ [QUEUE_KEY]: q });
}

async function flushQueue() {
  const { visit_queue: q = [] } = await chrome.storage.local.get(QUEUE_KEY);
  if (q.length === 0) return;
  const remaining = [];
  for (const v of q) {
    try {
      const resp = await fetch(SERVER_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(v),
      });
      if (!resp.ok) remaining.push(v);
    } catch {
      remaining.push(v);
    }
  }
  await chrome.storage.local.set({ [QUEUE_KEY]: remaining });
}
