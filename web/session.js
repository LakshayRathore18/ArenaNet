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
  invalid: ["Invalid request", "The server rejected the request. Check the code and try again."],
  unavailable: ["Room unavailable", "That room is unavailable. Check the code or ask for a new invite."],
  full: ["Room closed", "That room already has two players or the round has ended."],
  busy: ["Server busy", "The server is busy. Try again in a moment."],
  rate_limited: ["Too many moves", "Too many inputs were sent in one second. Start a new round."],
};

const sessionKey = "arenanet-seat";
const retryDelaysMs = [0, 500, 1000, 2000, 4000];
const staleRoom = "Your previous room is unavailable. Start or join a new room.";

export const initialView = {
  admissionStatus: "",
  seat: null,
  title: "Connecting",
  detail: "",
  invite: "",
  inviteVisible: false,
  copyStatus: "",
  leaveLabel: "Leave room",
  scoreA: 0,
  scoreB: 0,
  goal: "",
  goalKind: "opening",
  goalVisible: false,
  resultAvailable: false,
  rematchEnabled: false,
  rematchStatus: "",
  notice: null,
  focus: null,
};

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

function send(connection, type, fields = {}) {
  connection.send(JSON.stringify({ v: 1, type, ...fields }));
}

function describeOutcome({ winner, reason }) {
  if (reason === "sync_timeout") return "Both screens need to be open. Try a rematch.";
  if (reason === "abandoned") return "Round abandoned.";
  const result = winner ? `Player ${winner} wins` : "Draw";
  return `${result} · ${endReasons[reason]}`;
}

function pauseNotice(reconnecting = false) {
  return {
    kind: "pause",
    label: "Connection",
    title: reconnecting ? "Reconnecting…" : "Opponent disconnected",
    message: reconnecting ? "Trying to restore your seat." : "Play resumes automatically if they return in time.",
  };
}

function resultNotice(frame, seat, connected) {
  const { winner, reason } = frame.outcome;
  if (reason === "sync_timeout") {
    return {
      kind: "error", label: "Connection", title: "Start timed out",
      message: "Keep the game open on both screens and try again.", exitRoom: true, canRematch: connected,
    };
  }
  const won = winner === seat;
  const other = seat === "A" ? "B" : "A";
  return {
    kind: !winner ? "error" : won ? "win" : "loss",
    label: `Match result · Tick ${frame.tick}`,
    title: !winner ? "Round abandoned" : won ? "You won!" : "You lost",
    message: reason === "forfeit"
      ? won ? "Opponent left. You win by forfeit." : "Your seat expired. You lost by forfeit."
      : reason === "abandoned" ? "Both players disconnected." : "",
    scores: winner ? [frame.players[seat].score, frame.players[other].score] : null,
    exitRoom: true,
    canRematch: connected,
  };
}

export function createSession({ render, rink, drawBoard, countdown, tick }) {
  let view = initialView;
  let socket = null;
  let welcome = null;
  let snapshot = null;
  let ready = false;
  let nextSequence = 1;
  let countdownTimer = null;
  let countdownEnd = Infinity;
  let readyFrame = null;
  let pendingReady = null;
  let retryTimer = null;
  let retryIndex = 0;
  let credentials = loadCredentials();
  tick.value = 0;

  function updateView(changes) {
    if (!Object.keys(changes).some((key) => changes[key] !== view[key])) return;
    view = { ...view, ...changes };
    render(view);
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

  function sendTarget(target) {
    if (!ready || snapshot?.phase !== "RUNNING" || socket?.readyState !== WebSocket.OPEN) return;
    if (socket.bufferedAmount > 0) return;
    const seq = nextSequence++;
    send(socket, "paddle", { match_id: snapshot.match_id, seq, ...target });
    return seq;
  }

  function updateRematch(openResult = false) {
    if (snapshot?.phase !== "FINISHED") {
      updateView({ resultAvailable: false, rematchEnabled: false, rematchStatus: "" });
      return;
    }
    const votes = snapshot.rematch_ready ?? [];
    const voted = votes.includes(welcome.seat);
    const bothConnected = snapshot.players.A.connected && snapshot.players.B?.connected;
    let rematchStatus = "";
    if (!ready) rematchStatus = "This room has closed.";
    else if (!bothConnected) rematchStatus = "Rematch available if your opponent reconnects.";
    else if (voted) rematchStatus = "Waiting for the other player to choose Rematch.";
    else if (votes.length) rematchStatus = "The other player is ready for a rematch.";
    updateView({
      resultAvailable: true, rematchEnabled: Boolean(ready && !voted && bothConnected), rematchStatus,
      ...(openResult && { notice: resultNotice(snapshot, welcome.seat, ready) }),
    });
  }

  function showWelcome(frame) {
    if (welcome?.match_id !== frame.match_id) drawBoard(null);
    welcome = { match_id: frame.match_id, seat: frame.seat };
    snapshot = null;
    rink.stop();
    updateRematch();
    nextSequence = frame.ack + 1;
    saveCredentials({ code: frame.code, token: frame.token });
    updateView({
      notice: null, seat: frame.seat, invite: frame.code, inviteVisible: frame.seat === "A",
      title: "Connecting", focus: { target: "phase" },
    });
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

  function clearReadiness() {
    cancelAnimationFrame(readyFrame);
    readyFrame = pendingReady = null;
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
    clearReadiness();
    pendingReady = { rev: frame.ready_rev, awaitingUpdate: false };
    // Wait for a paint opportunity after changing screens or starting play.
    readyFrame = requestAnimationFrame(() => {
      readyFrame = requestAnimationFrame(() => {
        readyFrame = null;
        if (socket !== connection || connection.readyState !== WebSocket.OPEN ||
            snapshot?.ready_rev !== frame.ready_rev || snapshot.match_id !== frame.match_id) return;
        if (frame.phase === "RUNNING") pendingReady.awaitingUpdate = true;
        else confirm();
      });
    });
  }

  function updateScore(frame, newRound) {
    const scoreA = frame.players.A.score;
    const scoreB = frame.players.B?.score ?? 0;
    let { goal, goalKind } = view;
    if (scoreA !== snapshot?.players.A.score || frame.players.B?.score !== snapshot?.players.B?.score) {
      if (!scoreA && !scoreB) {
        goal = "Move your paddle";
        goalKind = "opening";
      } else if (frame.serve_ticks && snapshot && !newRound) {
        const scorer = scoreA > snapshot.players.A.score ? "A" : "B";
        goal = scorer === welcome.seat ? "You scored!" : "They scored!";
        goalKind = scorer === welcome.seat ? "win" : "loss";
      } else {
        goal = "Next serve";
        goalKind = "opening";
      }
    }
    const goalVisible = frame.phase === "RUNNING" && Boolean(frame.serve_ticks);
    if (goalVisible && goalKind === "opening" && !scoreA && !scoreB) {
      goal = frame.ready_rev && frame.tick >= 18 ? "Syncing players…" : "Move your paddle";
    }
    updateView({ scoreA, scoreB, goal, goalKind, goalVisible });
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
      const [title, detail] = phases[frame.phase];
      updateView({
        title, detail: frame.outcome ? describeOutcome(frame.outcome) : detail,
        inviteVisible: frame.phase === "WAITING" && welcome.seat === "A", leaveLabel: "Leave room",
        resultAvailable: false, notice: frame.phase === "PAUSED" ? pauseNotice() : null,
      });
      stopCountdown();
      clearReadiness();
    }
    if (frame.phase === "COUNTDOWN") showCountdown(frame);
    updateScore(frame, newRound);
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

  function showProblem(title, message) {
    updateView({ notice: { kind: "error", label: "ArenaNet", title, message, exitRoom: Boolean(welcome) } });
  }

  function stopRecovery(message, title = "Room unavailable") {
    saveCredentials(null);
    updateView({ admissionStatus: "" });
    if (welcome) {
      updateView({ leaveLabel: "Back to lobby" });
      if (snapshot?.phase !== "FINISHED") updateView({ title: "Connection closed" });
    }
    if (message) showProblem(title, message);
    else if (snapshot?.phase === "FINISHED") updateRematch(true);
  }

  function reconnect() {
    if (retryIndex === retryDelaysMs.length) {
      stopRecovery("Could not reconnect. Start or join a new room.", "Connection lost");
      return;
    }
    updateView({ admissionStatus: "Reconnecting…" });
    if (welcome) {
      updateView({ title: "Reconnecting", ...(retryIndex === 0 && { notice: pauseNotice(true) }) });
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
    updateView(resuming ? { admissionStatus: "Reconnecting…" } : { admissionStatus: "Connecting…", notice: null });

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
      stopCountdown();
      clearReadiness();
      updateView({ goalVisible: false, inviteVisible: false });
      updateRematch();
      const [title, message] = errors[rejection] ?? ["Connection failed", "Check your connection and try again."];
      if (event.code === 4001) {
        stopRecovery("Your seat was restored in another connection.", "Seat moved");
      } else if (resuming && (rejection === "unavailable" || rejection === "invalid")) {
        stopRecovery(staleRoom);
      } else if (rejection && rejection !== "busy") {
        stopRecovery(errors[rejection]?.[1] ?? "The server rejected the request.", errors[rejection]?.[0]);
      } else if (credentials && event.code === 1000) {
        stopRecovery(snapshot?.phase === "FINISHED" ? "" : staleRoom);
      } else if (credentials) {
        reconnect();
      } else {
        stopRecovery(message, title);
      }
    });
  }

  function closeConnection() {
    const previous = socket;
    socket = null;
    previous?.close();
    clearTimeout(retryTimer);
    retryTimer = null;
    stopCountdown();
    clearReadiness();
    rink.stop();
  }

  if (credentials) reconnect();

  return {
    sendTarget,
    create: () => enter("create"),
    join(codeInput) {
      const code = codeInput.value.trim().toUpperCase();
      if (!/^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$/.test(code)) {
        codeInput.focus();
        showProblem("Invalid invite", "Enter the eight-character invite code.");
        return;
      }
      enter("join", { code });
    },
    dismiss: () => updateView({ notice: null }),
    showResult: () => updateRematch(true),
    rematch() {
      if (!view.rematchEnabled || socket?.readyState !== WebSocket.OPEN) return;
      updateView({ rematchEnabled: false, rematchStatus: "Requesting rematch…" });
      send(socket, "rematch", { match_id: snapshot.match_id });
    },
    async copy(inviteInput) {
      const active = socket;
      try {
        await navigator.clipboard.writeText(inviteInput.value);
        if (socket === active && view.inviteVisible) updateView({ copyStatus: "Code copied." });
      } catch {
        if (socket !== active || !view.inviteVisible) return;
        inviteInput.focus();
        inviteInput.select();
        updateView({ copyStatus: "Code selected. Use your keyboard or browser menu to copy." });
      }
    },
    leave() {
      closeConnection();
      retryIndex = 0;
      ready = false;
      saveCredentials(null);
      welcome = snapshot = null;
      nextSequence = 1;
      drawBoard(null);
      tick.value = 0;
      updateView({ ...initialView, focus: { target: "create" } });
    },
    dispose: closeConnection,
  };
}
