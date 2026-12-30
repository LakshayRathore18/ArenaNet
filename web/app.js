import { drawBoard } from "./board.js";
import { setupRink } from "./rink.js";
import { dismiss, showPause, showProblem, showResult } from "./notice.js";

const byId = (id) => document.getElementById(id);

const lobby = byId("lobby");
const match = byId("match");
const create = byId("create");
const join = byId("join");
const code = byId("code");
const joinButton = byId("join-button");
const admissionStatus = byId("admission-status");
const phase = byId("phase");
const seat = byId("seat");
const invite = byId("invite");
const inviteBox = byId("invite-box");
const copyStatus = byId("copy-status");
const matchStatus = byId("match-status");
const leave = byId("leave");
const tick = byId("tick");
const countdown = byId("countdown");
const rink = setupRink(sendTarget);
const scoreA = byId("score-a");
const scoreB = byId("score-b");
const goal = byId("goal");
const viewResult = byId("view-result");
const rematch = byId("rematch");
const rematchStatus = byId("rematch-status");

const phases = {
  WAITING: ["Waiting for player B", "Share the invite code to start."],
  SYNCING: ["Syncing players", "Keep both game screens open."],
  COUNTDOWN: ["Get ready", "Defend the bottom goal."],
  RUNNING: ["Round in progress", "Defend the bottom goal."],
  PAUSED: ["Round paused", "Waiting for the disconnected player to return."],
  FINISHED: ["Round finished", ""],
};

const endReasons = {
  goals: "First to 5",
  forfeit: "Forfeit",
  abandoned: "Both players left",
};

const errors = {
  invalid: "The server rejected the request. Check the code and try again.",
  unavailable: "That room is unavailable. Check the code or ask for a new invite.",
  full: "That room already has two players or the round has ended.",
  busy: "The server is busy. Try again in a moment.",
  rate_limited: "Too many inputs were sent in one second. Start a new round.",
};

const errorTitles = {
  invalid: "Invalid request",
  unavailable: "Room unavailable",
  full: "Room closed",
  busy: "Server busy",
  rate_limited: "Too many moves",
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
let countdownEnd = Infinity;
let pendingReady = null;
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

function lockLobby(locked, status = "Connecting…") {
  create.disabled = locked;
  joinButton.disabled = locked;
  code.disabled = locked;
  admissionStatus.textContent = locked ? status : "";
}

function send(connection, type, fields = {}) {
  connection.send(JSON.stringify({ v: 1, type, ...fields }));
}

function sendTarget(target) {
  if (!ready || snapshot?.phase !== "RUNNING" || socket?.readyState !== WebSocket.OPEN) return;
  if (socket.bufferedAmount > 0) return;
  const seq = nextSequence++;
  send(socket, "paddle", { match_id: snapshot.match_id, seq, ...target });
  return seq;
}

function updateRematch(openResult = false) {
  viewResult.hidden = snapshot?.phase !== "FINISHED";
  rematch.disabled = true;
  if (viewResult.hidden) return;

  const votes = snapshot.rematch_ready ?? [];
  const voted = votes.includes(welcome.seat);
  const bothConnected = snapshot.players.A.connected && snapshot.players.B?.connected;
  rematch.disabled = !ready || voted || !bothConnected;
  if (openResult) showResult(snapshot, welcome.seat, ready);
  if (!ready) rematchStatus.textContent = "This room has closed.";
  else if (!bothConnected) rematchStatus.textContent = "Rematch available if your opponent reconnects.";
  else if (voted) rematchStatus.textContent = "Waiting for the other player to choose Rematch.";
  else rematchStatus.textContent = votes.length ? "The other player is ready for a rematch." : "";
}

function showWelcome(frame) {
  dismiss();
  if (welcome?.match_id !== frame.match_id) drawBoard(null);
  welcome = { match_id: frame.match_id, seat: frame.seat };
  snapshot = null;
  rink.stop();
  updateRematch();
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
  cancelAnimationFrame(countdownTimer);
  countdownTimer = null;
  countdownEnd = Infinity;
  countdown.hidden = true;
}

function showCountdown(frame) {
  const delay = frame.delay_ms?.[welcome.seat] ?? 0;
  // A late packet can shorten our estimate, but must never restart a digit.
  countdownEnd = Math.min(countdownEnd, performance.now() + frame.remaining_ms - delay);
  if (countdownTimer !== null) return;
  countdown.hidden = false;
  const refresh = () => {
    const left = countdownEnd - performance.now();
    const number = left <= 3000 && left > -200;
    const label = number ? String(Math.max(1, Math.ceil(left / 1000))) : "Syncing…";
    if (countdown.textContent !== label) {
      countdown.toggleAttribute("data-elapsed", !number);
      countdown.textContent = label;
    }
    countdownTimer = requestAnimationFrame(refresh);
  };
  refresh();
}

function confirmAfterDraw(frame) {
  if (!frame.ready_rev) return;
  const connection = socket;
  const confirm = () => send(connection, "ready", { match_id: frame.match_id, rev: frame.ready_rev });
  if (pendingReady?.rev === frame.ready_rev) {
    // One live frame followed by silence isn't a working stream.
    if (pendingReady.awaitingUpdate) {
      pendingReady.awaitingUpdate = false;
      confirm();
    }
    return;
  }
  pendingReady = { rev: frame.ready_rev, awaitingUpdate: false };
  // Give the browser a paint opportunity after changing screens or starting play.
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (socket !== connection || connection.readyState !== WebSocket.OPEN ||
        snapshot?.ready_rev !== frame.ready_rev || snapshot.match_id !== frame.match_id) return;
    if (frame.phase === "RUNNING") pendingReady.awaitingUpdate = true;
    else confirm();
  }));
}

function describeOutcome({ winner, reason }) {
  if (reason === "sync_timeout") return "Both screens need to be open. Try a rematch.";
  if (reason === "abandoned") return "Round abandoned.";
  const result = winner ? `Player ${winner} wins` : "Draw";
  return `${result} · ${endReasons[reason]}`;
}

function showSnapshot(frame) {
  if (!welcome || frame.rev <= (snapshot?.rev ?? 0)) return;
  const newRound = frame.match_id !== welcome.match_id;
  if (newRound) {
    if (frame.previous_match_id !== welcome.match_id) return;
    welcome.match_id = frame.match_id;
    nextSequence = frame.players[welcome.seat].ack + 1;
  }
  const phaseChanged = newRound || frame.phase !== snapshot?.phase;
  if (phaseChanged) {
    dismiss();
    viewResult.hidden = true;
    const [title, detail] = phases[frame.phase];
    phase.textContent = title;
    matchStatus.textContent = frame.outcome ? describeOutcome(frame.outcome) : detail;
    inviteBox.hidden = frame.phase !== "WAITING" || welcome.seat !== "A";
    leave.textContent = "Leave room";
    stopCountdown();
    pendingReady = null;
    if (frame.phase === "PAUSED") showPause();
  }
  if (frame.phase === "COUNTDOWN") showCountdown(frame);
  if (frame.players.A.score !== snapshot?.players.A.score ||
      frame.players.B?.score !== snapshot?.players.B?.score || !snapshot) {
    scoreA.textContent = frame.players.A.score;
    scoreB.textContent = frame.players.B?.score ?? 0;
    if (!frame.players.A.score && !frame.players.B?.score) {
      goal.textContent = "Move your paddle";
      goal.dataset.kind = "opening";
    } else if (frame.serve_ticks && snapshot && !newRound) {
      const scorer = frame.players.A.score > snapshot.players.A.score ? "A" : "B";
      goal.textContent = scorer === welcome.seat ? "You scored!" : "They scored!";
      goal.dataset.kind = scorer === welcome.seat ? "win" : "loss";
    } else {
      goal.textContent = "Next serve";
      goal.dataset.kind = "opening";
    }
  }
  goal.hidden = frame.phase !== "RUNNING" || !frame.serve_ticks;
  if (!goal.hidden && goal.dataset.kind === "opening" && !frame.players.A.score && !frame.players.B.score) {
    const label = frame.ready_rev && frame.tick >= 18 ? "Syncing players…" : "Move your paddle";
    if (goal.textContent !== label) goal.textContent = label;
  }
  snapshot = frame;
  if (!ready) {
    ready = true;
    retryIndex = 0;
  }
  if (frame.phase === "FINISHED") updateRematch(phaseChanged);
  tick.value = frame.tick;
  rink.update(frame, welcome.seat);
  confirmAfterDraw(frame);
}

function stopRecovery(message, title = "Room unavailable") {
  saveCredentials(null);
  lockLobby(false);
  if (welcome) {
    leave.textContent = "Back to lobby";
    if (snapshot?.phase !== "FINISHED") phase.textContent = "Connection closed";
  }
  if (message) showProblem(title, message, Boolean(welcome));
  else if (snapshot?.phase === "FINISHED") updateRematch(true);
}

function reconnect() {
  if (retryIndex === retryDelaysMs.length) {
    stopRecovery("Could not reconnect. Start or join a new room.", "Connection lost");
    return;
  }
  lockLobby(true, "Reconnecting…");
  if (welcome) {
    phase.textContent = "Reconnecting";
    if (retryIndex === 0) showPause(true);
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
  if (!resuming) dismiss();

  connection.addEventListener("open", () => {
    if (socket === connection) send(connection, type, { ...fields, game: "hockey" });
  });
  connection.addEventListener("message", (event) => {
    if (socket !== connection) return;
    const frame = JSON.parse(event.data);
    if (frame.v !== 1) return;

    if (frame.type === "welcome") showWelcome(frame);
    if (frame.type === "snapshot") showSnapshot(frame);
    if (frame.type === "error") rejection = frame.reason;
  });
  connection.addEventListener("close", (event) => {
    if (socket !== connection) return;
    socket = null;
    ready = false;
    rink.stop();
    goal.hidden = true;
    updateRematch();
    stopCountdown();
    if (welcome) inviteBox.hidden = true;
    if (event.code === 4001) {
      stopRecovery("Your seat was restored in another connection.", "Seat moved");
    } else if (resuming && (rejection === "unavailable" || rejection === "invalid")) {
      stopRecovery(staleRoom);
    } else if (rejection && rejection !== "busy") {
      stopRecovery(errors[rejection] ?? "The server rejected the request.", errorTitles[rejection]);
    } else if (credentials && event.code === 1000) {
      stopRecovery(snapshot?.phase === "FINISHED" ? "" : staleRoom);
    } else if (credentials) {
      reconnect();
    } else {
      stopRecovery(errors[rejection] ?? "Check your connection and try again.",
        errorTitles[rejection] ?? "Connection failed");
    }
  });
}

create.addEventListener("click", () => enter("create"));
join.addEventListener("submit", (event) => {
  event.preventDefault();
  const inviteCode = code.value.trim().toUpperCase();
  if (!/^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$/.test(inviteCode)) {
    code.focus();
    showProblem("Invalid invite", "Enter the eight-character invite code.");
    return;
  }
  enter("join", { code: inviteCode });
});

viewResult.addEventListener("click", () => updateRematch(true));
rematch.addEventListener("click", () => {
  if (rematch.disabled || socket?.readyState !== WebSocket.OPEN) return;
  rematch.disabled = true;
  rematchStatus.textContent = "Requesting rematch…";
  send(socket, "rematch", { match_id: snapshot.match_id });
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
  dismiss();
  const previous = socket;
  socket = null;
  previous?.close();
  clearTimeout(retryTimer);
  retryTimer = null;
  retryIndex = 0;
  ready = false;
  rink.stop();
  saveCredentials(null);
  welcome = null;
  snapshot = null;
  updateRematch();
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
  lockLobby(false);
  create.focus();
});

if (credentials) reconnect();
