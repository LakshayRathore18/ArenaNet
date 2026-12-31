const keys = new Map([
  ["arrowup", [0, -1]], ["w", [0, -1]], ["arrowdown", [0, 1]], ["s", [0, 1]],
  ["arrowleft", [-1, 0]], ["a", [-1, 0]], ["arrowright", [1, 0]], ["d", [1, 0]],
]);
const tickMs = 1000 / 30;
const sendIntervalMs = 42;
const staleMs = 250;
const contactDistance = 30 + 16;
const maxLead = 80;

function blend(from, to, ratio) {
  return { x: from.x + (to.x - from.x) * ratio, y: from.y + (to.y - from.y) * ratio };
}

function toward(from, to, limit) {
  const distance = Math.hypot(to.x - from.x, to.y - from.y);
  return distance <= limit ? to : blend(from, to, limit / distance);
}

function crossesPaddle(from, to) {
  // After a burst, a straight line can cut through a paddle the puck went around.
  // Skip the blend if the puck switched sides by more than a quarter turn.
  return ["A", "B"].some((seat) => {
    const start = from.players[seat];
    const end = to.players[seat];
    return (from.puck.x - start.x) * (to.puck.x - end.x) +
      (from.puck.y - start.y) * (to.puck.y - end.y) < 0;
  });
}

function setupStats(toggle, stats, signal) {
  const sent = new Map();
  let start, frames, delay;

  function reset() {
    sent.clear();
    start = performance.now();
    frames = 0;
    delay = "—";
    stats.textContent = "";
  }

  toggle.addEventListener("change", reset, { signal });
  return {
    reset,
    send(seq, now) {
      if (!toggle.checked) return;
      sent.set(seq, now);
      if (sent.size > 8) sent.delete(sent.keys().next().value);
    },
    ack(seq, now) {
      if (!sent.has(seq)) return;
      delay = Math.round(now - sent.get(seq));
      sent.delete(seq);
    },
    draw(now) {
      if (!toggle.checked) return;
      frames++;
      if (now - start < 500) return;
      const fps = Math.round(frames * 1000 / (now - start));
      stats.textContent = `Input ${delay} ms · ${fps} FPS`;
      frames = 0;
      start = now;
    },
  };
}

export function setupRink({ canvas, toggle, statsOutput, drawBoard, sendTarget }) {
  const listeners = new AbortController();
  const options = { signal: listeners.signal };
  let state, seat, previous, receivedAt, animation, lastDraw, blendMs;
  let pointer, heldPoint, target, preview, pending, sentAt, sentSeq;
  const pressed = new Set();
  const stats = setupStats(toggle, statsOutput, listeners.signal);

  function stop(keepPointer = false) {
    cancelAnimationFrame(animation);
    stats.reset();
    pressed.clear();
    heldPoint = null;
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
    stats.send(seq, now);
    pending = false;
  }

  function aim(x, y) {
    x = Math.round(Math.max(62, Math.min(418, x)));
    y = seat === "A" ? Math.max(406, Math.min(658, y)) : Math.max(62, Math.min(314, y));
    y = Math.round(y);
    if (target?.x === x && target?.y === y) return;
    target = { x, y };
    preview ??= positions(performance.now()).players[seat];
    pending = true;
    flush(performance.now());
  }

  function point(event) {
    if (state?.phase === "COUNTDOWN") {
      heldPoint = { clientX: event.clientX, clientY: event.clientY };
      return;
    }
    if (!active()) return;
    const rect = canvas.getBoundingClientRect();
    const x = (event.clientX - rect.left) * 480 / rect.width;
    const y = (event.clientY - rect.top) * 720 / rect.height;
    if (seat === "A") aim(x, y);
    else aim(480 - x, 720 - y);
  }

  canvas.addEventListener("pointerdown", (event) => {
    if (!event.isPrimary || event.button !== 0 || (!active() && state?.phase !== "COUNTDOWN")) return;
    pointer = event.pointerId;
    canvas.setPointerCapture(pointer);
    point(event);
  }, options);
  canvas.addEventListener("pointermove", (event) => {
    if (event.pointerId === pointer) point(event);
  }, options);
  function releasePointer() {
    pointer = heldPoint = null;
  }
  canvas.addEventListener("lostpointercapture", releasePointer, options);
  window.addEventListener("blur", () => {
    pressed.clear();
    releasePointer();
  }, options);

  function nudge(dx, dy, distance) {
    const origin = target ?? state.players[seat];
    const amount = seat === "A" ? distance : -distance;
    aim(origin.x + dx * amount, origin.y + dy * amount);
  }

  document.addEventListener("keydown", (event) => {
    const key = event.key.toLowerCase();
    if (!keys.has(key) || event.altKey || event.ctrlKey || event.metaKey) return;
    if (!active() && state?.phase !== "COUNTDOWN") return;
    if (event.target.matches("input:not([type=checkbox]), textarea, select, [contenteditable]")) return;
    event.preventDefault();
    if (event.repeat || pressed.has(key)) return;
    pressed.add(key);
    if (active()) nudge(...keys.get(key), 22);
  }, options);
  document.addEventListener("keyup", (event) => pressed.delete(event.key.toLowerCase()), options);

  function positions(now) {
    const ratio = Math.min(1, (now - receivedAt) / blendMs);
    return {
      puck: blend(previous.puck, state.puck, ratio),
      players: {
        A: blend(previous.players.A, state.players.A, ratio),
        B: blend(previous.players.B, state.players.B, ratio),
      },
    };
  }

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

    const { players, puck } = positions(now);
    const own = players[seat];
    const ack = state.players[seat].ack;
    if (target) {
      const acknowledged = !pending && ack >= sentSeq;
      const expired = acknowledged && now - sentAt > 450;
      preview = toward(preview, expired ? own : target, elapsed * 1.2);
      const settled = own.x === target.x && own.y === target.y;
      if (acknowledged && (settled || (expired && preview === own))) {
        preview = target = null;
      } else {
        // A speculative move can use only part of the space left before contact.
        const gap = Math.hypot(own.x - puck.x, own.y - puck.y) - contactDistance;
        const lead = Math.max(0, Math.min(maxLead, gap * .7));
        players[seat] = toward(own, preview, lead);
      }
    }
    players[seat] = { ...players[seat], ack };
    drawBoard({ ...state, puck, players });
    stats.draw(now);
    animation = requestAnimationFrame(draw);
  }

  function update(frame, player) {
    seat = player;
    canvas.classList.toggle("away", seat === "B");
    if (frame.phase !== "RUNNING") {
      if (frame.phase === "COUNTDOWN" && state?.phase === "COUNTDOWN" &&
          frame.match_id === state.match_id) return;
      stop();
      if (frame.phase === "COUNTDOWN") state = frame;
      drawBoard(frame);
      return;
    }
    const fresh = active();
    if (!fresh && state?.phase !== "COUNTDOWN") stop(true);
    const now = performance.now();
    if (fresh && frame.tick - state.tick <= 2 && frame.match_id === state.match_id &&
        frame.players.A.score === state.players.A.score && frame.players.B.score === state.players.B.score) {
      // Continue from the current picture on an early update. Never queue old frames.
      const current = positions(now);
      previous = crossesPaddle(current, frame) ? frame : current;
      blendMs = Math.max(tickMs, Math.min(2 * tickMs, .75 * blendMs + .25 * (now - receivedAt)));
    } else {
      previous = frame;
      blendMs = tickMs;
    }
    receivedAt = now;
    stats.ack(frame.players[seat].ack, now);
    state = frame;
    if (!fresh) {
      // Only a press still held at the starting signal carries into live play.
      if (heldPoint) point(heldPoint);
      heldPoint = null;
      lastDraw = receivedAt;
      drawBoard(state);
      animation = requestAnimationFrame(draw);
    }
  }

  return {
    update,
    stop,
    dispose() {
      stop();
      listeners.abort();
    },
  };
}
