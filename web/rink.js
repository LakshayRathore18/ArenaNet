import { drawBoard } from "./board.js";

const canvas = document.getElementById("board");
const keys = new Map([
  ["arrowup", [0, -1]], ["w", [0, -1]], ["arrowdown", [0, 1]], ["s", [0, 1]],
  ["arrowleft", [-1, 0]], ["a", [-1, 0]], ["arrowright", [1, 0]], ["d", [1, 0]],
]);
const tickMs = 1000 / 30;
const sendIntervalMs = 42;
const staleMs = 150;

function blend(from, to, ratio) {
  return { x: from.x + (to.x - from.x) * ratio, y: from.y + (to.y - from.y) * ratio };
}

export function setupRink(sendTarget) {
  let state, seat, previous, receivedAt, animation, lastDraw;
  let pointer, target, preview, pending, sentAt, sentSeq;
  const pressed = new Set();

  function stop(keepPointer = false) {
    cancelAnimationFrame(animation);
    pressed.clear();
    target = preview = state = previous = null;
    if (!keepPointer) pointer = null;
    pending = false;
    sentAt = -Infinity;
  }

  function active() {
    return state?.phase === "RUNNING" && performance.now() - receivedAt < staleMs;
  }

  function flush(now) {
    if (!pending || now - sentAt < sendIntervalMs) return;
    const seq = sendTarget(target);
    if (seq === undefined) return;
    sentAt = now;
    sentSeq = seq;
    pending = false;
  }

  function aim(x, y) {
    x = Math.round(Math.max(62, Math.min(418, x)));
    y = seat === "A" ? Math.max(406, Math.min(658, y)) : Math.max(62, Math.min(314, y));
    y = Math.round(y);
    if (target?.x === x && target?.y === y) return;
    target = { x, y };
    preview ??= state.players[seat];
    pending = true;
    flush(performance.now());
  }

  function point(event) {
    const rect = canvas.getBoundingClientRect();
    const x = (event.clientX - rect.left) * 480 / rect.width;
    const y = (event.clientY - rect.top) * 720 / rect.height;
    if (seat === "A") aim(x, y);
    else aim(480 - x, 720 - y);
  }

  canvas.addEventListener("pointerdown", (event) => {
    if (!event.isPrimary || event.button !== 0 || !active()) return;
    pointer = event.pointerId;
    canvas.setPointerCapture(pointer);
    point(event);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (event.pointerId === pointer && active()) point(event);
  });
  canvas.addEventListener("lostpointercapture", () => { pointer = null; });
  window.addEventListener("blur", () => pressed.clear());

  function nudge(dx, dy, distance) {
    const origin = target ?? state.players[seat];
    const amount = seat === "A" ? distance : -distance;
    aim(origin.x + dx * amount, origin.y + dy * amount);
  }

  document.addEventListener("keydown", (event) => {
    const key = event.key.toLowerCase();
    if (!keys.has(key) || !active() || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.target.matches("input, textarea, select, [contenteditable]")) return;
    event.preventDefault();
    if (event.repeat || pressed.has(key)) return;
    pressed.add(key);
    nudge(...keys.get(key), 22);
  });
  document.addEventListener("keyup", (event) => pressed.delete(event.key.toLowerCase()));

  function draw() {
    const now = performance.now();
    const elapsed = Math.min(40, now - lastDraw);
    lastDraw = now;
    if (!active()) {
      drawBoard(state);
      stop(true);
      return;
    }
    for (const key of pressed) nudge(...keys.get(key), elapsed * .65);
    flush(now);

    // Never build up a queue of old positions when messages arrive in a burst.
    const ratio = Math.min(1, (now - receivedAt) / tickMs);
    const players = { ...state.players };
    const opponent = seat === "A" ? "B" : "A";
    players[opponent] = blend(previous.players[opponent], players[opponent], ratio);
    const puck = blend(previous.puck, state.puck, ratio);
    if (target) {
      const own = players[seat];
      const distance = Math.hypot(target.x - preview.x, target.y - preview.y);
      preview = blend(preview, target, distance ? Math.min(1, elapsed * 1.2 / distance) : 1);
      if (!pending && own.ack >= sentSeq &&
          ((own.x === target.x && own.y === target.y) || now - sentAt > 450)) {
        preview = target = null;
      } else {
        players[seat] = { ...own, ...preview };
      }
    }
    drawBoard({ ...state, puck, players });
    animation = requestAnimationFrame(draw);
  }

  function update(frame, player) {
    seat = player;
    canvas.classList.toggle("away", seat === "B");
    if (frame.phase !== "RUNNING") {
      stop();
      drawBoard(frame);
      return;
    }
    const fresh = active();
    if (!fresh) stop(true);
    receivedAt = performance.now();
    // Snap to centre after goals, and discard interpolation across long gaps.
    previous = fresh && frame.tick - state.tick <= 2 &&
      frame.players.A.score === state.players.A.score && frame.players.B.score === state.players.B.score
      ? state : frame;
    state = frame;
    if (!fresh) {
      lastDraw = receivedAt;
      drawBoard(state);
      animation = requestAnimationFrame(draw);
    }
  }

  return { update, stop };
}
