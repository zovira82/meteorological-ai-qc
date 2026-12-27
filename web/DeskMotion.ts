import {flushSync} from "react-dom";
import {reduced} from "./Motion";

export type PreviewImage = {src: string; label: string; eventId: string};

let moving: ViewTransition | undefined;

// Only the named pieces change geometry. The browser captures the two layouts
// once, so charts don't resize for every intermediate frame.
export function reassemble(desk: HTMLElement | null, next: string, commit: () => void) {
  moving?.skipTransition();
  const root = document.documentElement;
  if (!desk || desk.dataset.stage === next || !desk.querySelector(".sky-tabs") || reduced() || !document.startViewTransition) {
    moving = undefined;
    delete root.dataset.assembling;
    commit();
    return;
  }
  root.dataset.assembling = "";
  const current = document.startViewTransition(() => {
    if (moving === current && desk.isConnected) flushSync(commit);
  });
  moving = current;
  // Rapid navigation can cancel a snapshot before the animation starts.
  current.ready.catch(()=>{});
  const cleanup=()=>{
    if (moving === current) {
      moving = undefined;
      delete root.dataset.assembling;
    }
  };
  current.finished.then(cleanup,cleanup);
}
