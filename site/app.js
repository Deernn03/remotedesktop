const form = document.querySelector('#connect');
const pin = document.querySelector('#pin');
const status = document.querySelector('#status');
const screen = document.querySelector('#screen');
const session = document.querySelector('#session');
const login = document.querySelector('#login');
const connect = form.querySelector('button');
let socket;
let frameUrl;
let ready = false;
let frameNumber = 0;

const hostInput = document.querySelector('#host');
const registrationInput = document.querySelector('#registration');
const hostField = document.querySelector('#host-field');
const registrationField = document.querySelector('#registration-field');
const hostPattern = /^(?:[a-z0-9-]+\.){2,}ts\.net$/;
const storageKey = 'desklink.remotedesktop.browser';

let saved;
try {
  saved = JSON.parse(localStorage.getItem(storageKey));
} catch {
  // The browser can block persistent storage.
}

const configuredHost = form.dataset.host;
const rememberedHost = hostPattern.test(saved?.host) ? saved.host : '';
hostInput.value = configuredHost || rememberedHost;
hostField.hidden = Boolean(configuredHost || rememberedHost);

function browserKeyFor(host) {
  return saved?.host === host && /^[A-Za-z0-9_-]{43}$/.test(saved.key) ? saved.key : '';
}

function updateRegistration() {
  const registering = !browserKeyFor(hostInput.value.trim().toLowerCase());
  registrationField.hidden = !registering;
  registrationInput.required = registering;
}
hostInput.addEventListener('input', updateRegistration);
updateRegistration();

form.addEventListener('submit', (event) => {
  event.preventDefault();
  const host = hostInput.value.trim().toLowerCase();
  if (!hostPattern.test(host)) {
    status.textContent = 'Windows に表示された「PC の接続先」を入力してください。';
    return;
  }
  const browserKey = browserKeyFor(host);
  const registrationCode = browserKey ? '' : registrationInput.value.trim();
  const secret = pin.value;
  pin.value = '';
  const connection = new WebSocket('wss://' + host + ':8443/desktop');
  socket = connection;
  let message = '接続できませんでした。PC 側のホストと Tailscale を確認してください。';
  connect.disabled = true;
  status.textContent = '接続中…';
  const timer = setTimeout(() => connection.close(), 12000);
  connection.addEventListener('open', () => connection.send(JSON.stringify({ pin: secret, browserKey, registrationCode })), { once: true });
  connection.addEventListener('message', ({ data }) => {
    if (typeof data === 'string') {
      const result = JSON.parse(data);
      if (result.status === 'registration_required' && browserKey) {
        saved = undefined;
        hostField.hidden = Boolean(configuredHost);
        updateRegistration();
      }
      if (result.status !== 'ok') {
        message = {
          registration_required: 'Windows で Start.ps1 -PairBrowser を実行し、新しい登録コードを入力してください。',
          denied: 'PIN が一致しません。',
          locked: '試行回数の上限に達しました。1分後に再試行してください。',
          busy: '別の端末が接続中です。',
          screen: 'Windows の画面を取得できません。ログイン済みのデスクトップでホストを起動してください。',
        }[result.status] || message;
        return;
      }
      clearTimeout(timer);
      message = '切断しました。';
      ready = true;
      login.hidden = true;
      session.hidden = false;
      screen.focus();
      status.textContent = '接続済み';
      if (result.browserKey) {
        saved = { host, key: result.browserKey };
        hostField.hidden = true;
        registrationInput.value = '';
        updateRegistration();
        try {
          localStorage.setItem(storageKey, JSON.stringify(saved));
        } catch {
          status.textContent = '接続済み。ブラウザーの設定により、登録は次回まで保存されません。';
        }
      }
      return;
    }
    if (!ready) return;
    const frame = ++frameNumber;
    const next = URL.createObjectURL(data);
    screen.onload = screen.onerror = () => {
      if (frame === frameNumber) send({ type: 'frame' });
    };
    if (frameUrl) URL.revokeObjectURL(frameUrl);
    frameUrl = next;
    screen.src = next;
  });
  connection.addEventListener('close', () => {
    clearTimeout(timer);
    if (socket !== connection) return;
    ready = false;
    connect.disabled = false;
    session.hidden = true;
    login.hidden = false;
    status.textContent = message;
    screen.removeAttribute('src');
    if (frameUrl) URL.revokeObjectURL(frameUrl);
    frameUrl = undefined;
    if (document.fullscreenElement === session) document.exitFullscreen().catch(() => {});
  });
});

function send(message) {
  if (ready && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function pointer(event, type) {
  if (!screen.naturalWidth) return;
  const bounds = screen.getBoundingClientRect();
  send({
    type, button: event.button,
    x: Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width)),
    y: Math.max(0, Math.min(1, (event.clientY - bounds.top) / bounds.height)),
  });
}
screen.addEventListener('pointerdown', (event) => {
  event.preventDefault();
  screen.focus();
  screen.setPointerCapture(event.pointerId);
  pointer(event, 'down');
});
screen.addEventListener('pointermove', (event) => pointer(event, 'move'));
screen.addEventListener('pointerup', (event) => pointer(event, 'up'));
screen.addEventListener('pointercancel', () => send({ type: 'release' }));
screen.addEventListener('contextmenu', (event) => event.preventDefault());
screen.addEventListener('wheel', (event) => {
  event.preventDefault();
  send({ type: 'wheel', direction: -Math.sign(event.deltaY) });
}, { passive: false });
for (const type of ['keydown', 'keyup']) {
  screen.addEventListener(type, (event) => {
    event.preventDefault();
    if (!event.repeat) send({ type, code: event.code });
  });
}
screen.addEventListener('blur', () => send({ type: 'release' }));
window.addEventListener('blur', () => send({ type: 'release' }));
document.querySelector('#disconnect').onclick = () => socket?.close();
document.querySelector('#fullscreen').onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await session.requestFullscreen();
    screen.focus();
  } catch {
    status.textContent = 'このブラウザーでは全画面表示を開始できません。';
  }
};
