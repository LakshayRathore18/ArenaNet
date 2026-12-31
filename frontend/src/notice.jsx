import { useLayoutEffect, useRef } from "react";

export function Notice({ notice, rematchEnabled, rematchStatus, onDismiss, onLeave, onRematch }) {
  const dialog = useRef(null);
  useLayoutEffect(() => {
    const element = dialog.current;
    if (!notice) {
      if (element.open) element.close();
      return;
    }
    if (!element.open) element.showModal();
    const action = element.querySelector("#rematch:not([hidden]):enabled") ?? element.querySelector("#notice-action");
    action.focus();
  }, [notice]);

  const action = notice?.exitRoom ? (notice.canRematch ? "Leave room" : "Back to lobby") : "Got it";
  return (
    <dialog id="notice" ref={dialog} data-kind={notice?.kind} aria-labelledby="notice-title"
            aria-describedby="notice-detail" onCancel={(event) => { event.preventDefault(); onDismiss(); }}>
      <div className="notice-content">
        <div className="emblem" aria-hidden="true">
          <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="3"
               strokeLinecap="round" strokeLinejoin="round">
            <g id="cup"><path d="M13 7h22v11a11 11 0 0 1-22 0zM13 11H6v3q0 10 9 10m20-13h7v3q0 10-9 10M24 29v8m-9 5h18l-3-5H18z" />
              <path fill="currentColor" stroke="none" d="m24 11 2 4 4 .5-3 3 .7 4-3.7-2-3.7 2 .7-4-3-3 4-.5z" /></g>
            <g id="puck"><ellipse cx="24" cy="21" rx="17" ry="8" transform="rotate(-18 24 21)" />
              <path d="m8 26 3 9c4 10 36-1 32-11l-3-9M6 14l9-4M5 8l4-2" /></g>
            <path id="signal" d="M6 18a27 27 0 0 1 36 0M12 25a18 18 0 0 1 24 0M18 32a9 9 0 0 1 12 0M24 39v-1" />
            <g id="warning"><path d="M24 16v10m0 6v1" /><circle cx="24" cy="24" r="18" /></g>
          </svg>
        </div>
        <p id="notice-label">{notice?.label}</p>
        <h2 id="notice-title">{notice?.title}</h2>
        <div id="final-score" hidden={!notice?.scores}>
          <span>You</span><strong id="your-score">{notice?.scores?.[0]}</strong><i>–</i>
          <strong id="their-score">{notice?.scores?.[1]}</strong><span>Rival</span>
        </div>
        <p id="notice-detail" role={notice?.kind === "error" ? "alert" : "status"}>{notice?.message}</p>
        <p id="rematch-status" role="status">{notice?.exitRoom && rematchStatus}</p>
        <div className="notice-actions">
          <button id="notice-action" type="button" className={notice?.canRematch ? undefined : "primary"}
                  onClick={notice?.exitRoom ? onLeave : onDismiss}>{action}</button>
          <button id="rematch" type="button" className="primary" hidden={!notice?.canRematch}
                  disabled={!rematchEnabled} onClick={onRematch}>Rematch</button>
        </div>
      </div>
    </dialog>
  );
}
