// ---------- small UI helpers ----------
function toast(msg, ms = 1200) {
  const t = document.createElement('div');
  Object.assign(t.style, {
    position: 'fixed', left: '16px', bottom: '16px', right: '', top: '',
    background: 'rgba(0,0,0,.8)', color: '#fff',
    padding: '8px 10px', borderRadius: '8px',
    fontSize: '12px', zIndex: 2147483647
  });
  t.textContent = msg; document.body.appendChild(t);
  setTimeout(() => t.remove(), ms);
}

function highlight(selector, ms = 600) {
  const node = document.querySelector(selector);
  if (!node) return;
  const r = node.getBoundingClientRect();
  const box = document.createElement('div');
  Object.assign(box.style, {
    position: 'fixed', left: r.left + 'px', top: r.top + 'px',
    width: r.width + 'px', height: r.height + 'px',
    outline: '3px solid #4CAF50', outlineOffset: '2px',
    zIndex: 2147483647, pointerEvents: 'none'
  });
  document.body.appendChild(box); setTimeout(() => box.remove(), ms);
}

function isInteractable(node) {
  if (!node) return false;
  const style = window.getComputedStyle(node);
  if (style.visibility === 'hidden' || style.display === 'none' || node.disabled) return false;
  const r = node.getBoundingClientRect();
  return r.width > 2 && r.height > 2;
}
let _revealCSSInjected = false;
function ensureDestroyVisibleIfNeeded(selector) {
  // Only inject when we're about to click a .destroy button on TodoMVC
  if (_revealCSSInjected) return;
  if (!/button\.destroy/.test(selector)) return;

  const style = document.createElement('style');
  style.id = 'ui-agent-reveal-destroy';
  // In TodoMVC, .destroy is display:none until li:hover. Force it visible.
  style.textContent = `
    .todo-list li .destroy { 
      display: block !important; 
      visibility: visible !important; 
      opacity: 1 !important; 
    }
  `;
  document.head.appendChild(style);
  _revealCSSInjected = true;
}

async function hoverBySelector(selector) {
  const node = document.querySelector(selector);
  if (!isInteractable(node)) return false;
  const r = node.getBoundingClientRect();
  const opts = { bubbles: true, clientX: r.left + 4, clientY: r.top + 4 };
  node.dispatchEvent(new MouseEvent('mouseover', opts));
  node.dispatchEvent(new MouseEvent('mouseenter', opts));
  highlight(selector);
  return true;
}
async function waitMs(ms = 200) { await new Promise(r => setTimeout(r, ms)); return true; }

// ---------- DOM dump ----------
function cssPath(el) {
  if (!(el instanceof Element)) return '';
  const path = [];
  while (el && el.nodeType === Node.ELEMENT_NODE) {
    let selector = el.nodeName.toLowerCase();
    if (el.id) {
      selector += '#' + el.id;
      path.unshift(selector);
      break;
    } else {
      let sib = el, nth = 1;
      while ((sib = sib.previousElementSibling)) {
        if (sib.nodeName.toLowerCase() === selector) nth++;
      }
      selector += `:nth-of-type(${nth})`;
    }
    path.unshift(selector);
    el = el.parentElement;
  }
  return path.join(' > ');
}

function dumpDOM() {
  const nodes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
  let el, id = 0;
  while (el = walker.nextNode()) {
    const rect = el.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) continue;
    const role = el.getAttribute('role') || '';
    const aria = el.getAttribute('aria-label') || '';
    const text = (el.innerText || '').trim().slice(0, 200);
    const className = (el.className || '').toString();
    const placeholder = el.getAttribute('placeholder') || '';
    nodes.push({
      id: `n${id++}`,
      tag: el.tagName.toLowerCase(),
      role, ariaLabel: aria, className, placeholder, text,
      bbox: [rect.left, rect.top, rect.width, rect.height],
      selector: cssPath(el)
    });
  }
  return nodes;
}

// ---------- actuation primitives (with retries & safety) ----------
async function scrollIntoViewBySelector(selector) {
  const node = document.querySelector(selector);
  if (!isInteractable(node)) return false;
  node.scrollIntoView({ behavior: 'instant', block: 'center' });
  return true;
}

async function clickBySelector(selector) {
  // If we're trying to click the hidden delete button, reveal it first.
  ensureDestroyVisibleIfNeeded(selector);

  // Query after any CSS injection
  let node = document.querySelector(selector);

  // If selector points to a child (like ... > button.destroy) and it's still
  // not interactable, retry from the LI container (scroll/center), then requery.
  if (!isInteractable(node)) {
    const li = node ? node.closest('li') : document.querySelector('li');
    if (li) {
      li.scrollIntoView({ behavior: 'instant', block: 'center' });
      await new Promise(r => setTimeout(r, 50));
      node = document.querySelector(selector);
    }
  }

  if (!isInteractable(node)) return false;

  highlight(selector);
  node.click();
  return true;
}

async function typeBySelector(selector, text) {
  const node = document.querySelector(selector);
  if (!isInteractable(node)) return false;
  highlight(selector); node.focus(); node.value = '';
  node.dispatchEvent(new Event('input', { bubbles: true }));
  for (const ch of text) {
    node.value += ch;
    node.dispatchEvent(new Event('input', { bubbles: true }));
    await new Promise(r => setTimeout(r, 5));
  }
  const opts = { bubbles: true, cancelable: true, key: 'Enter', code: 'Enter', keyCode: 13, which: 13 };
  node.dispatchEvent(new KeyboardEvent('keydown', opts));
  node.dispatchEvent(new KeyboardEvent('keypress', opts));
  node.dispatchEvent(new KeyboardEvent('keyup', opts));
  return true;
}

async function doStep(step, retries = 2) {
  const jitter = () => new Promise(r => setTimeout(r, 100 + Math.random() * 120));
  for (let i = 0; i <= retries; i++) {
    try {
      let ok = false;
      if (step.type === 'SCROLL') ok = await scrollIntoViewBySelector(step.selector);
      else if (step.type === 'CLICK') ok = await clickBySelector(step.selector);
      else if (step.type === 'TYPE') ok = await typeBySelector(step.selector, step.text || '');
      else if (step.type === 'HOVER') ok = await hoverBySelector(step.selector);
      else if (step.type === 'WAIT') ok = await waitMs(step.ms || 200);
      else if (step.type === 'ASSERT') ok = !!document.querySelector(step.selector);
      if (ok) return true;
      await jitter();
    } catch (e) {
      // Swallow and retry; slight backoff
      await jitter();
    }
  }
  return false;
}

// ---------- message handler ----------
chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  (async () => {
    if (msg.type === 'OBSERVE') {
      const nodes = dumpDOM();
      sendResponse({ 
        nodes, 
        url: location.href,
        viewport: [window.innerWidth, window.innerHeight],
        userAgent: navigator.userAgent
      });
      return;
    }
    if (msg.type === 'EXECUTE_PLAN') {
      const results = [];
      for (const step of msg.plan || []) {
        toast(`${step.type} ${step.selector}`);
        const t0 = performance.now();
        let ok = false, err = null;
        try {
          const r = await doStep(step, step.type === 'CLICK' ? 3 : 2);
          ok = !!r;
        } catch (e) {
          ok = false; err = String(e && e.message ? e.message : e);
        }
        const ms = Math.round(performance.now() - t0);
        results.push({ step, ok, ms, error: err });
        if (!ok) { toast(`Failed: ${step.type}`); break; }
        await new Promise(r => setTimeout(r, 120));
      }
      sendResponse({ results });
    }
  })();
  return true;
});
