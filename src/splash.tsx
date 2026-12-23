import { DialogButton, ModalRoot, showModal } from "@decky/ui";
import { useEffect, useReducer, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { FaPowerOff } from "react-icons/fa";

/** What Steam tells about the running download. Steam calls these fields differently than @decky/ui does. */
export interface Overview {
  update_state: string; update_appid: number; paused: boolean; remote_client_id?: string;
  overall_percent_complete?: number; overall_estimated_time_remaining_sec?: number;
}

export const PRESSES = 4; // to leave the splash screen
const LAST_BUTTON = 45; // the numbers after it are analog
const NO_BUTTON = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26, 27, 38, 40, 42, 43]; // sticks, pads, triggers halfway

const steam = window as any;

function game(appid: number): { name: string; images: string[] } {
  try {
    const app = steam.appStore.GetAppOverviewByAppID(appid);
    const file = app?.header_filename || "header.jpg";
    return {
      name: app?.display_name || "",
      images: [...(app && steam.appStore.GetCustomLandcapeImageURLs?.(app) || []), `/assets/${appid}/${file}?c=${app?.local_cache_version || 0}`],
    };
  } catch { return { name: "", images: [] }; }
}

function waiting(appid: number): number {
  try { return steam.downloadsStore.QueuedTransfers.filter((t: any) => t.appid !== appid && !t.completed).length; } catch { return 0; }
}

export function timeLeft(seconds?: number): string {
  if (!seconds || seconds < 0) return "";
  const two = (n: number) => String(n).padStart(2, "0");
  const h = Math.floor(seconds / 3600), m = Math.floor(seconds / 60) % 60, s = Math.floor(seconds % 60);
  return `~ ${h ? `${h}:` : ""}${two(m)}:${two(s)} remaining`;
}

/** Counts the buttons and keeps the picture up to date while the splash screen is open. */
export class Splash {
  private pressed = 0;
  private dark = false;
  private down = new Set<string>();
  private changed: () => void = () => {};
  private input: { unregister(): void } | null = null;
  private modal: { Close: () => void } | null = null;

  constructor(private overview: () => Overview | null, private stay: () => void, private leave: () => void) {}

  open() {
    this.close();
    this.input = steam.SteamClient.Input.RegisterForControllerInputMessages((pad: number, button: number, down: boolean) => {
      if (button > LAST_BUTTON || NO_BUTTON.includes(button)) return;
      const key = `${pad}:${button}`;
      if (!down) this.down.delete(key);
      else if (!this.down.has(key)) { this.down.add(key); this.press(); }
    });
    this.modal = showModal(<Screen splash={this} />);
  }

  close() {
    this.input?.unregister();
    this.modal?.Close();
    this.input = this.modal = null;
    this.pressed = 0;
    this.dark = false;
    this.down.clear();
  }

  light(on: boolean) {
    this.dark = !on;
    this.pressed = 0;
    this.changed();
  }

  /** A press while it is dark does nothing: that can happen in a bag. */
  press() {
    if (this.dark || this.pressed >= PRESSES) return;
    this.pressed++;
    if (this.pressed >= PRESSES) this.leave(); else this.stay();
    this.changed();
  }

  watch(changed: () => void) {
    this.changed = changed;
    const timer = window.setInterval(() => { if (!this.dark) changed(); }, 1000);
    return () => { window.clearInterval(timer); this.changed = () => {}; };
  }

  get now() { return { download: this.overview(), left: PRESSES - this.pressed }; }
}

const nothing = () => {};

/** Steam's dialog takes the controller, so nothing behind it gets started. The picture covers the whole screen on top of it. */
function Screen({ splash }: { splash: Splash }) {
  const [page, setPage] = useState<HTMLElement | null>(null);
  const place = useRef<HTMLDivElement>(null);
  useEffect(() => { setPage(place.current?.ownerDocument.body ?? null); }, []);
  return (
    <ModalRoot bDisableBackgroundDismiss bHideCloseIcon onCancel={nothing} onOK={nothing} onEscKeypress={nothing} closeModal={nothing}>
      <div ref={place}><DialogButton onClick={nothing}>Finishing downloads</DialogButton></div>
      {page && createPortal(<Picture splash={splash} />, page)}
    </ModalRoot>
  );
}

function Picture({ splash }: { splash: Splash }) {
  const [, refresh] = useReducer((n: number) => n + 1, 0);
  const [broken, setBroken] = useState<string[]>([]);
  useEffect(() => splash.watch(refresh), []);
  const { download, left } = splash.now;
  const appid = download?.update_appid ?? 0;
  const { name, images } = game(appid);
  const image = images.find((i) => !broken.includes(i));
  const percent = Math.min(100, Math.max(0, download?.overall_percent_complete ?? 0));
  const queue = waiting(appid);
  return (
    <div onPointerDown={(e) => { e.stopPropagation(); splash.press(); }}
      style={{ position: "fixed", inset: 0, zIndex: 100000, background: "#0e141b", color: "#fff", display: "flex", flexDirection: "column" }}>
      <div style={{ padding: "3vh 3.5vw", fontSize: "20px", fontWeight: 500 }}>{new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</div>
      <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: "18px" }}>
        <div style={{ fontSize: "28px", fontWeight: 700 }}>Finishing downloads before sleeping</div>
        <div style={{ display: "flex", alignItems: "center", gap: "26px", width: "75vw" }}>
          {image && <img src={image} onError={() => setBroken((b) => [...b, image])}
            style={{ width: "22%", aspectRatio: "460 / 215", objectFit: "cover", boxShadow: "0 6px 16px rgba(0,0,0,.6)" }} />}
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: "20px", fontSize: "19px", fontWeight: 600 }}>
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{appid ? `Downloading ${name}` : "Downloads are done"}</span>
              <span style={{ color: "#59bff5", fontWeight: 400, whiteSpace: "nowrap" }}>{appid ? timeLeft(download?.overall_estimated_time_remaining_sec) : ""}</span>
            </div>
            <div style={{ height: "9px", borderRadius: "5px", background: "#3d4450", margin: "10px 0", overflow: "hidden" }}>
              <div style={{ height: "100%", width: `${appid ? percent : 100}%`, borderRadius: "5px", background: "#1a9fff" }} />
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "16px", color: "#b8bcbf" }}>
              <span>{queue ? `${queue} ${queue === 1 ? "item" : "items"} remaining in queue` : "Nothing else in the queue"}</span>
              <span>{appid ? `${Math.floor(percent)} %` : ""}</span>
            </div>
          </div>
        </div>
      </div>
      <div style={{ background: "#0a0e13", padding: "16px 3.5vw", display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "18px" }}>
        <span>{left > 0 ? `Press any button ${left} ${left === 1 ? "time" : "times"} to go back` : "Going back"}</span>
        <span style={{ display: "flex", alignItems: "center", gap: "10px", fontWeight: 600 }}><FaPowerOff /> Screen off</span>
      </div>
    </div>
  );
}
