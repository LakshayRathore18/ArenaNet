import { useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { createBoardRenderer, drawPreview } from "./game/board.js";
import { setupRink } from "./game/rink.js";
import { createSession, initialView } from "./session.js";
import { Notice } from "./notice.jsx";
import "./style.css";

function Lobby({ hidden, status, elements, onCreate, onJoin }) {
  const locked = Boolean(status);
  return (
    <div id="lobby" hidden={hidden}>
      <div className="hero">
        <p className="brand"><i aria-hidden="true" />ArenaNet</p>
        <h1>Air<br /><span>Hockey</span></h1>
        <p className="summary">Defend your goal. Drag your paddle or use the arrow keys. First to 5 wins.</p>
        <button id="create" ref={elements.create} type="button" className="primary" disabled={locked}
                onClick={onCreate}>Create room</button>
        <form id="join" ref={elements.join} onSubmit={onJoin}>
          <label htmlFor="code">Have an invite code?</label>
          <div className="field-row">
            <input id="code" name="code" maxLength={8} required autoComplete="off" autoCapitalize="characters"
                   spellCheck={false} placeholder="8 characters" disabled={locked} />
            <button id="join-button" type="submit" disabled={locked}>Join room</button>
          </div>
        </form>
        <p id="admission-status" role="status">{status}</p>
      </div>
      <div className="preview" aria-hidden="true">
        <canvas id="demo" ref={elements.preview} width={480} height={720} />
      </div>
    </div>
  );
}

function Match({ view, elements, onLeave, onCopy, onResult }) {
  return (
    <div id="match" hidden={!view.seat}>
      <section className="info" aria-labelledby="phase">
        <div className="match-header">
          <div>
            <p id="seat" data-seat={view.seat}>{view.seat && `You are player ${view.seat}`}</p>
            <h2 id="phase" ref={elements.phase} tabIndex={-1}>{view.title}</h2>
          </div>
          <button id="leave" type="button" onClick={onLeave}>{view.leaveLabel}</button>
        </div>
        <div className="scores" aria-label="Score">
          <span>Player A</span><strong id="score-a">{view.scoreA}</strong>
          <small>First to 5</small>
          <strong id="score-b">{view.scoreB}</strong><span>Player B</span>
        </div>
        <p id="match-status" role="status">{view.detail}</p>
        <div id="invite-box" hidden={!view.inviteVisible}>
          <label htmlFor="invite">Invite code</label>
          <div className="field-row">
            <input id="invite" ref={elements.invite} value={view.invite} readOnly spellCheck={false} />
            <button id="copy" type="button" onClick={onCopy}>Copy code</button>
          </div>
          <p id="copy-status" role="status">{view.copyStatus}</p>
        </div>
        <button id="view-result" type="button" hidden={!view.resultAvailable} onClick={onResult}>View result</button>
        <p className="hint">Drag on the rink or use arrows / WASD.</p>
        <div className="tick-line">
          <span>Tick <output id="tick" ref={elements.tick} aria-live="off" /></span>
          <label><input id="stats-toggle" ref={elements.toggle} type="checkbox" /> Stats</label>
          <span id="stats" ref={elements.stats} aria-live="off" />
        </div>
      </section>
      <div className="arena">
        <canvas id="board" ref={elements.board} width={480} height={720} role="img"
                aria-label="Air hockey rink. Defend the bottom goal." />
        <div id="countdown" ref={elements.countdown} className="overlay" aria-hidden="true" hidden />
        <div id="goal" className="overlay" role="status" data-kind={view.goalKind} hidden={!view.goalVisible}>
          {view.goal}
        </div>
      </div>
    </div>
  );
}

function App() {
  const [view, setView] = useState(initialView);
  const session = useRef(null);
  const create = useRef(null);
  const join = useRef(null);
  const preview = useRef(null);
  const phase = useRef(null);
  const invite = useRef(null);
  const tick = useRef(null);
  const board = useRef(null);
  const toggle = useRef(null);
  const stats = useRef(null);
  const countdown = useRef(null);

  useLayoutEffect(() => {
    drawPreview(preview.current);
    const drawBoard = createBoardRenderer(board.current);
    const rink = setupRink({
      canvas: board.current, toggle: toggle.current, statsOutput: stats.current, drawBoard,
      sendTarget: (target) => session.current?.sendTarget(target),
    });
    const controller = createSession({ render: setView, rink, drawBoard, countdown: countdown.current, tick: tick.current });
    session.current = controller;
    return () => {
      session.current = null;
      controller.dispose();
      rink.dispose();
    };
  }, []);

  useLayoutEffect(() => {
    if (view.focus?.target === "phase") phase.current.focus();
    if (view.focus?.target === "create") create.current.focus();
  }, [view.focus]);

  const leave = () => {
    join.current.reset();
    session.current.leave();
  };

  return (
    <>
      <main className="shell">
        <Lobby hidden={Boolean(view.seat)} status={view.admissionStatus} elements={{ create, join, preview }}
               onCreate={() => session.current.create()} onJoin={(event) => {
                 event.preventDefault();
                 session.current.join(event.currentTarget.elements.namedItem("code"));
               }} />
        <Match view={view} elements={{ phase, invite, tick, board, toggle, stats, countdown }} onLeave={leave}
               onCopy={() => session.current.copy(invite.current)} onResult={() => session.current.showResult()} />
      </main>
      <Notice notice={view.notice} rematchEnabled={view.rematchEnabled} rematchStatus={view.rematchStatus}
              onDismiss={() => session.current.dismiss()} onLeave={leave} onRematch={() => session.current.rematch()} />
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
