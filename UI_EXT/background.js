async function observe(tabId) {
  return await chrome.tabs.sendMessage(tabId, { type: 'OBSERVE' });
}

async function execute(tabId, plan) {
  return await chrome.tabs.sendMessage(tabId, { type: 'EXECUTE_PLAN', plan });
}

async function captureScreenshot() {
  return await chrome.tabs.captureVisibleTab({ format: 'png' }); // dataURL
}

async function postJSON(url, payload) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) throw new Error(`${url} HTTP ${res.status}`);
  return res.json();
}

async function planWithServer(payload) {
  try {
    return await postJSON('http://127.0.0.1:8000/plan', payload);
  } catch {
    return await postJSON('http://localhost:8000/plan', payload);
  }
}

async function sendTrace(trace) {
  try {
    await postJSON('http://127.0.0.1:8000/trace', trace);
  } catch {
    await postJSON('http://localhost:8000/trace', trace);
  }
}

async function replayWithServer(payload) {
  try {
    return await postJSON('http://127.0.0.1:8000/replay', payload);
  } catch {
    return await postJSON('http://localhost:8000/replay', payload);
  }
}

chrome.runtime.onMessage.addListener(async (msg) => {
  if (msg.type !== 'START_TASK') return;
  const tabId = msg.tabId;
  let trace = { instruction: msg.instruction, runs: [] };

  try {
    // ---- cycle 1
    const obs1 = await observe(tabId);
    const screen1 = await captureScreenshot();
    const plan1 = await planWithServer({ instruction: msg.instruction, url: obs1.url, nodes: obs1.nodes });
    const exec1 = await execute(tabId, plan1.plan);

    // ---- cycle 2 (replan once)
    const obs2 = await observe(tabId);
    const screen2 = await captureScreenshot();
    const plan2 = await planWithServer({ instruction: msg.instruction, url: obs2.url, nodes: obs2.nodes });
    let exec2 = { results: [] };
    if ((plan2.plan || []).length > 0) {
      exec2 = await execute(tabId, plan2.plan);
    }

    trace.runs.push({ obs: { ...obs1, screenshot: screen1 }, plan: plan1, exec: exec1 });
    trace.runs.push({ obs: { ...obs2, screenshot: screen2 }, plan: plan2, exec: exec2 });
    // env metadata captured from first observation
    trace.env = { viewport: obs1.viewport, userAgent: obs1.userAgent, urlAtPlan: obs1.url };
  } catch (e) {
    console.error('Phase0 loop error:', e);
    trace.error = String(e);
  } finally {
    sendTrace({ ...trace, ts: Date.now() }).catch(() => { });
  }
});

chrome.runtime.onMessage.addListener(async (msg) => {
  if (msg.type !== 'START_REPLAY') return;
  const tabId = msg.tabId;
  let trace = { instruction: msg.instruction || 'REPLAY', runs: [] };
  try {
    const obs = await observe(tabId);
    const screen = await captureScreenshot();
    const planPayload = Array.isArray(msg.plan) ? { plan: msg.plan, rationale: 'replay' } : msg.plan;
    // round-trip through server /replay (optional but keeps shapes consistent)
    const plan = await replayWithServer(planPayload);
    const exec = await execute(tabId, plan.plan);
    trace.runs.push({ obs: { ...obs, screenshot: screen }, plan, exec });
    trace.env = { viewport: obs.viewport, userAgent: obs.userAgent, urlAtPlan: obs.url };
  } catch (e) {
    console.error('Replay error:', e);
    trace.error = String(e);
  } finally {
    sendTrace({ ...trace, ts: Date.now() }).catch(() => { });
  }
});
