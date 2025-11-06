const log = (m) => (document.getElementById('log').textContent += m + "\n");

document.getElementById('run').addEventListener('click', async () => {
  const [tab] = await chrome.tabs.query({active:true, currentWindow:true});
  const instruction = document.getElementById('instruction').value.trim();
  if (!instruction) return log("No instruction.");

  log("Sending START to background...");
  await chrome.runtime.sendMessage({
    type: "START_TASK",
    tabId: tab.id,
    instruction
  });
  log("Started.");
});

document.getElementById('replay').addEventListener('click', async () => {
  const [tab] = await chrome.tabs.query({active:true, currentWindow:true});
  const txt = document.getElementById('replay_json').value.trim();
  if (!txt) return log("No plan JSON.");
  let payload;
  try {
    payload = JSON.parse(txt);
  } catch (e) {
    return log("Invalid JSON: " + e);
  }
  log("Sending REPLAY to background...");
  await chrome.runtime.sendMessage({
    type: "START_REPLAY",
    tabId: tab.id,
    plan: payload
  });
  log("Replay sent.");
});
