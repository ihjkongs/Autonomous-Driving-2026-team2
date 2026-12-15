'use strict';
const panel = document.getElementById('panel');
const token = document.querySelector('meta[name="survey-token"]').content;
const client = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
const arrows = new Set(['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight']);
const held = new Set();
let nonce = null, seq = 0, action = 'none';
const focused = () => document.visibilityState === 'visible' && document.hasFocus() && panel.contains(document.activeElement);

function paintKeys() {
  for (const key of document.querySelectorAll('[data-code]')) {
    key.classList.toggle('pressed', held.has(key.dataset.code));
  }
}
function stop() { held.clear(); action = 'stop'; paintKeys(); }
function emergencyRelease() {
  stop(); nonce = null;
  fetch('/stop', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Survey-Token': token},
    body: JSON.stringify({client}), keepalive: true}).catch(() => {});
}
function auto() { panel.focus(); action = 'auto'; }
document.getElementById('auto').addEventListener('click', auto);
document.getElementById('stop').addEventListener('click', () => {panel.focus(); stop();});
panel.addEventListener('keydown', event => {
  if (arrows.has(event.code) || ['KeyL', 'KeyS', 'Space'].includes(event.code)) event.preventDefault();
  // Held state is independent for all four keys. OS repeat cannot re-arm after
  // focus/network loss: the operator must release and press a fresh key.
  if (event.repeat || !focused()) return;
  if (arrows.has(event.code)) {held.add(event.code); paintKeys();}
  else if (event.code === 'KeyL') action = 'auto';
  else if (event.code === 'KeyS' || event.code === 'Space') stop();
});
window.addEventListener('keyup', event => {held.delete(event.code); paintKeys();});
panel.addEventListener('focusout', event => {if (!panel.contains(event.relatedTarget)) emergencyRelease();});
window.addEventListener('blur', emergencyRelease);
window.addEventListener('pagehide', emergencyRelease);
document.addEventListener('visibilitychange', () => {if (document.hidden) emergencyRelease();});

async function request(path, body) {
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), 250);
  try {
    const response = await fetch(path, {method: 'POST', cache: 'no-store', signal: abort.signal,
      headers: {'Content-Type': 'application/json', 'X-Survey-Token': token}, body: JSON.stringify(body)});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    return data;
  } finally {clearTimeout(timer);}
}
async function poll() {
  try {
    let data;
    if (nonce === null) {
      held.clear(); action = 'none'; paintKeys();
      data = await request('/session', {client});
    } else {
      const sendAction = action; action = 'none';
      data = await request('/input', {client, nonce, seq: ++seq, keys: [...held],
        action: sendAction, focused: focused()});
    }
    nonce = data.nonce;
    const names = {stop: '정지', manual: '수동 조종', auto_wait: '자율주행 전환 중', auto: 'Model5 자율주행'};
    document.getElementById('mode').textContent = names[data.mode] || data.mode;
    document.getElementById('reason').textContent = data.reason;
    document.getElementById('speed').textContent = `${data.command_speed_mps.toFixed(2)} m/s`;
    document.getElementById('steer').textContent = `${(data.steering_rad * 180 / Math.PI).toFixed(1)}°`;
    document.getElementById('auto').disabled = !data.autonomy_enabled;
    document.getElementById('auto').textContent = data.autonomy_enabled ? 'L · Model5 자율주행' : '수동 전용 · L 사용 안 함';
    document.getElementById('limits').textContent = `수동 전진 ${data.settings.forward_speed.toFixed(2)}m/s · 후진 ${data.settings.reverse_speed.toFixed(2)}m/s · ${data.autonomy_enabled ? '자율주행 상한 1.50m/s' : '수동 지도 수집'}`;
  } catch (error) {
    nonce = null; held.clear(); action = 'none'; paintKeys();
    document.getElementById('mode').textContent = '정지 · 연결 확인';
    document.getElementById('reason').textContent = `${error.message} — 연결 후 키를 놓았다가 다시 누르세요.`;
    document.getElementById('speed').textContent = '0.00 m/s (정지 요청)';
  } finally {setTimeout(poll, 50);}
}
poll();
