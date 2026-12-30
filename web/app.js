import { drawBoard } from "./board.js";

const byId = (id) => document.getElementById(id);

const lobby = byId("lobby");
const match = byId("match");
const create = byId("create");
const join = byId("join");
const code = byId("code");
const joinButton = byId("join-button");
const admissionStatus = byId("admission-status");
const admissionError = byId("admission-error");
const matchError = byId("match-error");
const phase = byId("phase");
const seat = byId("seat");
const invite = byId("invite");
const inviteBox = byId("invite-box");
const copyStatus = byId("copy-status");
const matchStatus = byId("match-status");
const leave = byId("leave");
const tick = byId("tick");
const countdown = byId("countdown");

const directions = new Map([
  ["arrowup", "N"], ["w", "N"],
  ["arrowright", "E"], ["d", "E"],
  ["arrowdown", "S"], ["s", "S"],
  ["arrowleft", "W"], ["a", "W"],
]);

const phases = {
  WAITING: ["Waiting for player B", "Share the invite code to start."],
  COUNTDOWN: ["Get ready", "Both players have joined."],
  RUNNING: ["Round in progress", ""],
  PAUSED: ["Round paused", "Waiting for the disconnected player to return."],
  FINISHED: ["Round finished", ""],
};

const endReasons = {
  collision: "Collision",
  limit: "Time limit",
  forfeit: "Forfeit",
  abandoned: "Both players left",
};

const errors = {
  invalid: "The server rejected the request. Check the code and try again.",
  unavailable: "That room is unavailable. Check the code or ask for a new invite.",
  full: "That room already has two players or the round has ended.",
  busy: "The server is busy. Try again in a moment.",
  rate_limited: "Too many turns were sent in one second. Start a new round.",
};

const sessionKey = "arenanet-seat";
const retryDelaysMs = [0, 500, 1000, 2000, 4000];
const staleRoom = "Your previous room is unavailable. Start or join a new room.";
let socket = null;
let welcome = null;
let snapshot = null;
let ready = false;
let nextSequence = 1;
let countdownTimer = null;
let retryTimer = null;
let retryIndex = 0;
let credentials = loadCredentials();

function loadCredentials() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(sessionKey));
    if (typeof saved?.code === "string" && typeof saved.token === "string") {
      return { code: saved.code, token: saved.token };
    }
  } catch {
    // Play still works when browser storage is unavailable.
  }
  return null;
}

function saveCredentials(value) {
  credentials = value;
  try {
    if (value) sessionStorage.setItem(sessionKey, JSON.stringify(value));
    else sessionStorage.removeItem(sessionKey);
  } catch {
    // The current page can still recover using the in-memory credential.
  }
}

function showError(container, message = "") {
  container.textContent = message;
  container.hidden = !message;
}

function lockLobby(locked, status = "Connecting…") {
  create.disabled = locked;
  joinButton.disabled = locked;
  code.disabled = locked;
  admissionStatus.textContent = locked ? status : "";
}

function send(connection, type, fields = {}) {
  connection.send(JSON.stringify({ v: 1, type, ...fields }));
}

function showWelcome(frame) {
  if (welcome?.match_id !== frame.match_id) drawBoard(null);
  welcome = { match_id: frame.match_id, seat: frame.seat };
  snapshot = null;
  nextSequence = frame.ack + 1;
  saveCredentials({ code: frame.code, token: frame.token });
  lobby.hidden = true;
  match.hidden = false;
  seat.textContent = `You are player ${frame.seat}`;
  seat.dataset.seat = frame.seat;
  invite.value = frame.code;
  inviteBox.hidden = frame.seat !== "A";
  phase.textContent = "Connecting";
  phase.focus();
}

function stopCountdown() {
  clearInterval(countdownTimer);
  countdownTimer = null;
  countdown.hidden = true;
}

function showCountdown(remainingMs) {
  const until = performance.now() + remainingMs;
  countdown.hidden = false;
  const refresh = () => {
    const seconds = Math.ceil(Math.max(0, until - performance.now()) / 1000);
    countdown.toggleAttribute("data-elapsed", seconds === 0);
    countdown.textContent = seconds ? String(seconds) : "Waiting for server";
    if (seconds === 0) clearInterval(countdownTimer);
  };
  countdownTimer = setInterval(refresh, 100);
  refresh();
}

function describeOutcome({ winner, reason }) {
  if (reason === "abandoned") return "Round abandoned.";
  const result = winner ? `Player ${winner} wins` : "Draw";
  return `${result} · ${endReasons[reason]}`;
}

function showSnapshot(frame) {
  if (frame.match_id !== welcome?.match_id || frame.rev <= (snapshot?.rev ?? 0)) return;
  if (frame.phase !== snapshot?.phase) {
    const [title, detail] = phases[frame.phase];
    phase.textContent = title;
    matchStatus.textContent = frame.outcome ? describeOutcome(frame.outcome) : detail;
    inviteBox.hidden = frame.phase !== "WAITING" || welcome.seat !== "A";
    leave.textContent = frame.phase === "FINISHED" ? "New game" : "Leave room";
  }
  snapshot = frame;
  if (!ready) {
    ready = true;
    retryIndex = 0;
    showError(matchError);
  }
  tick.value = frame.tick;
  drawBoard(frame);
  stopCountdown();
  if (frame.phase === "COUNTDOWN") showCountdown(frame.remaining_ms);
}

function stopRecovery(message) {
  saveCredentials(null);
  lockLobby(false);
  if (welcome) {
    leave.textContent = "New game";
    if (snapshot?.phase !== "FINISHED") phase.textContent = "Connection closed";
  }
  showError(welcome ? matchError : admissionError, message);
}

function reconnect() {
  if (retryIndex === retryDelaysMs.length) {
    stopRecovery("Could not reconnect. Start or join a new room.");
    return;
  }
  lockLobby(true, "Reconnecting…");
  if (welcome) {
    phase.textContent = "Reconnecting";
    showError(matchError, "Connection lost. Trying to restore your seat.");
  }
  retryTimer = setTimeout(() => {
    retryTimer = null;
    if (credentials) enter("resume", credentials);
  }, retryDelaysMs[retryIndex++]);
}

function enter(type, fields) {
  if (socket) return;

  const url = new URL("/ws", location.href);
  url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const connection = new WebSocket(url);
  socket = connection;
  ready = false;
  const resuming = type === "resume";
  let rejection;
  lockLobby(true, resuming ? "Reconnecting…" : "Connecting…");
  if (!resuming) showError(admissionError);

  connection.addEventListener("open", () => {
    if (socket === connection) send(connection, type, fields);
  });
  connection.addEventListener("message", (event) => {
    if (socket !== connection) return;
    const frame = JSON.parse(event.data);
    if (frame.v !== 1) return;

    if (frame.type === "welcome") showWelcome(frame);
    if (frame.type === "snapshot") showSnapshot(frame);
    if (frame.type === "error") {
      rejection = frame.reason;
      if (!resuming || ready) {
        showError(welcome ? matchError : admissionError, errors[rejection] ?? "The server rejected the request.");
      }
    }
  });
  connection.addEventListener("close", (event) => {
    if (socket !== connection) return;
    socket = null;
    ready = false;
    stopCountdown();
    if (welcome) inviteBox.hidden = true;
    if (event.code === 4001) {
      stopRecovery("Your seat was restored in another connection.");
    } else if (resuming && (rejection === "unavailable" || rejection === "invalid")) {
      stopRecovery(staleRoom);
    } else if (rejection && rejection !== "busy") {
      stopRecovery(errors[rejection] ?? "The server rejected the request.");
    } else if (credentials && event.code === 1000) {
      stopRecovery(snapshot?.phase === "FINISHED" ? "" : staleRoom);
    } else if (credentials) {
      reconnect();
    } else {
      stopRecovery(errors[rejection] ?? "Could not connect. Open the game from the server address and try again.");
    }
  });
}

create.addEventListener("click", () => enter("create"));
join.addEventListener("submit", (event) => {
  event.preventDefault();
  const inviteCode = code.value.trim().toUpperCase();
  if (!/^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$/.test(inviteCode)) {
    showError(admissionError, "Enter the eight-character invite code.");
    code.focus();
    return;
  }
  enter("join", { code: inviteCode });
});

document.addEventListener("keydown", (event) => {
  const direction = directions.get(event.key.toLowerCase());
  const editing = event.target instanceof HTMLElement &&
    (event.target.matches("input, textarea, select") || event.target.isContentEditable);
  const active = snapshot?.phase === "COUNTDOWN" || snapshot?.phase === "RUNNING";
  if (!direction || !socket || !active || editing || event.altKey || event.ctrlKey || event.metaKey) {
    return;
  }
  event.preventDefault();
  if (event.repeat || !ready || snapshot?.phase !== "RUNNING" || socket.readyState !== WebSocket.OPEN) return;
  send(socket, "turn", { seq: nextSequence++, dir: direction });
});

byId("copy").addEventListener("click", async () => {
  const active = socket;
  try {
    await navigator.clipboard.writeText(invite.value);
    if (socket === active && !inviteBox.hidden) copyStatus.textContent = "Code copied.";
  } catch {
    if (socket !== active || inviteBox.hidden) return;
    invite.focus();
    invite.select();
    copyStatus.textContent = "Code selected. Use your keyboard or browser menu to copy.";
  }
});

leave.addEventListener("click", () => {
  const previous = socket;
  socket = null;
  previous?.close();
  clearTimeout(retryTimer);
  retryTimer = null;
  retryIndex = 0;
  ready = false;
  saveCredentials(null);
  welcome = null;
  snapshot = null;
  nextSequence = 1;
  stopCountdown();
  drawBoard(null);
  tick.value = 0;
  matchStatus.textContent = "";
  match.hidden = true;
  lobby.hidden = false;
  invite.value = "";
  code.value = "";
  copyStatus.textContent = "";
  leave.textContent = "Leave room";
  showError(matchError);
  showError(admissionError);
  lockLobby(false);
  create.focus();
});

if (credentials) reconnect();
