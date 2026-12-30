const byId = (id) => document.getElementById(id);
const dialog = byId("notice");
const detail = byId("notice-detail");
const action = byId("notice-action");
const rematch = byId("rematch");
const status = byId("rematch-status");

export function dismiss() {
  if (dialog.open) dialog.close();
}

function present(kind, label, title, message, exitRoom = false, canRematch = false) {
  dialog.dataset.kind = kind;
  byId("notice-label").textContent = label;
  byId("notice-title").textContent = title;
  detail.setAttribute("role", kind === "error" ? "alert" : "status");
  detail.textContent = message;
  byId("final-score").hidden = kind !== "win" && kind !== "loss";
  action.textContent = exitRoom ? (canRematch ? "Leave room" : "Back to lobby") : "Got it";
  action.classList.toggle("primary", !canRematch);
  action.onclick = () => {
    dismiss();
    if (exitRoom) byId("leave").click();
  };
  status.textContent = "";
  rematch.hidden = !canRematch;
  if (!dialog.open) dialog.showModal();
  (canRematch && !rematch.disabled ? rematch : action).focus();
}

export function showProblem(title, message, inRoom = false) {
  present("error", "ArenaNet", title, message, inRoom);
}

export function showPause(reconnecting = false) {
  present("pause", "Connection", reconnecting ? "Reconnecting…" : "Opponent disconnected",
    reconnecting ? "Trying to restore your seat." : "Play resumes automatically if they return in time.");
}

export function showResult(frame, seat, connected) {
  const { winner, reason } = frame.outcome;
  if (reason === "sync_timeout") {
    present("error", "Connection", "Start timed out",
      "Keep the game open on both screens and try again.", true, connected);
    return;
  }
  const won = winner === seat;
  const other = seat === "A" ? "B" : "A";
  byId("your-score").textContent = frame.players[seat].score;
  byId("their-score").textContent = frame.players[other].score;
  const title = !winner ? "Round abandoned" : won ? "You won!" : "You lost";
  const message = reason === "forfeit"
    ? won ? "Opponent left. You win by forfeit." : "Your seat expired. You lost by forfeit."
    : reason === "abandoned" ? "Both players disconnected." : "";
  const kind = !winner ? "error" : won ? "win" : "loss";
  present(kind, `Match result · Tick ${frame.tick}`, title, message, true, connected);
}
