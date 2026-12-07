// ---- CONFIG ----
const API_ROOT = "http://127.0.0.1:8001/api/v1";   // change if you host elsewhere
const TOKEN_KEY = "api_token";

// ---- UI ELEMENTS ----
const methodEl   = document.getElementById('method');
const urlEl      = document.getElementById('url');
const headersEl  = document.getElementById('headers');
const bodyEl     = document.getElementById('body');
const sendBtn    = document.getElementById('send-btn');
const responseEl = document.getElementById('response');
const endpointList = document.getElementById('endpoint-list');

// ---- Token handling ----
function getToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}
function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

// ---- Populate endpoint list (fetch OpenAPI JSON) ----
async function loadEndpoints() {
  try {
    const resp = await fetch(`${API_ROOT}/docs/json`);
    if (!resp.ok) throw new Error('Failed to fetch OpenAPI spec');
    const spec = await resp.json();
    const paths = spec.paths || {};
    const items = [];
    for (const [path, methods] of Object.entries(paths)) {
      for (const [verb, details] of Object.entries(methods)) {
        if (typeof details !== 'object') continue;
        items.push(`${verb.toUpperCase()} ${path}`);
      }
    }
    items.sort();
    endpointList.innerHTML = items.map(i => `<li>${i}</li>`).join('');
    // auto-fill method & url when clicked
    const lis = endpointList.querySelectorAll('li');
    lis.forEach(li => {
      li.style.cursor = 'pointer';
      li.style.padding = '0.5rem';
      li.onmouseover = () => li.classList.add('bg-gray-600');
      li.onmouseout = () => li.classList.remove('bg-gray-600');
      li.onclick = () => {
        const [verb, ...rest] = i.split(' ');
        const path = rest.join(' ');
        methodEl.value = verb;
        urlEl.value = path;
      };
    });
  } catch (e) {
    console.error(e);
    endpointList.innerHTML = '<li class="text-red-500">Failed to load API spec</li>';
  }
}

// ---- Send request ----
async function sendRequest() {
  const method = methodEl.value.toUpperCase();
  const url = urlEl.value.trim();
  if (!url) { alert('Enter a URL'); return; }

  const headersRaw = headersEl.value.trim();
  let headers = {};
  try { headers = JSON.parse(headersRaw); } catch (_) { /* ignore */ }

  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const bodyRaw = bodyEl.value.trim();
  const bodyObj = bodyRaw ? (() => {
    try { return JSON.parse(bodyRaw); }
    catch { return bodyRaw; }   // treat as raw text if not JSON
  })() : undefined;

  try {
    const response = await fetch(`${API_ROOT}${url}`, {
      method,
      headers: headers,
      body: bodyObj,
    });

    const status = response.status;
    const respHeaders = [...response.headers.entries()];
    let respBody = await response.text();

    // Try to parse JSON
    let jsonBody = null;
    try { jsonBody = JSON.parse(respBody); } catch (_) {}

    responseEl.innerHTML = `
      <div class="mt-2 p-2 bg-gray-100 dark:bg-gray-800 rounded">
        <strong>Status:</strong> ${status}<br/>
        <strong>Headers:</strong><pre class="mt-1">${respHeaders.map(([k,v]) => `${k}: ${v}`).join('\n')}</pre><br/>
        <strong>Body:</strong><pre class="mt-1">${JSON.stringify(jsonBody ?? respBody, null, 2)}</pre>
      </div>
    `;
  } catch (err) {
    responseEl.innerHTML = `<div class="mt-2 p-2 bg-red-100 dark:bg-red-900 rounded">Error: ${err.message}</div>`;
  }
}

// ---- Event listeners ----
sendBtn.addEventListener('click', sendRequest);
window.addEventListener('load', () => {
  loadEndpoints();
  // auto-load token if present
  const saved = getToken();
  if (saved) setToken(saved);
});