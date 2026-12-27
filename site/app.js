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

form.addEventListener('submit', (event) => {
  event.preventDefault();
  let url;
  try {
    url = new URL(document.querySelector('#endpoint').value);
    if (url.protocol !== 'https:' || !url.hostname.endsWith('.ts.net') ||
        url.port || url.username || url.password || url.pathname !== '/' ||
        url.search || url.hash) throw new Error();
  } catch {
    status.textContent = 'Windows 側に表示された https://…ts.net の接続先を入力してください。';
    return;
  }
  const secret = pin.value;
  pin.value = '';
  const connection = new WebSocket('wss://' + url.host + '/desktop');
  socket = connection;
  let message = '接続できませんでした。PC 側のホストと Tailscale を確認してください。';
  connect.disabled = true;
  status.textContent = '接続中…';
  const timer = setTimeout(() => connection.close(), 12000);
  connection.addEventListener('open', () => connection.send(JSON.stringify({ pin: secret })), { once: true });
  connection.addEventListener('message', ({ data }) => {
    if (typeof data === 'string') {
      const result = JSON.parse(data);
      if (result.status !== 'ok') {
        message = {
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
