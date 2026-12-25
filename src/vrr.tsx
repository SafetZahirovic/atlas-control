import { Field, PanelSectionRow, ToggleField } from "@decky/ui";
import { callable } from "@decky/api";
import { useEffect, useState } from "react";
import { problem } from "./log";

type Result = { ok: boolean; error: string | null };
interface Seen { capable: boolean | null; screen: string; auto: boolean; held: string[] }
export interface DockVrrState { on: boolean; stage: string; problem: string | null; missing: string | null; range: [number, number] | null }
const look = callable<[], Seen | null>("vrr_screen");
const saveAuto = callable<[boolean], Result>("set_vrr_auto");
const saveHeld = callable<[string[]], Result>("set_vrr_held");

/** Steam's own switch. Its frame rate slider follows this switch and does not ask if the screen can do VRR at all. */
const store = () => (window as any).SystemPerfStore;
const isOn = (): boolean | null => {
  const now = store()?.msgSettingsPerApp;
  return now && typeof store()?.SetVRREnabled === "function" ? !!now.is_vrr_enabled : null;
};
/** Steam keeps the switch for all games together, or apart for a game with its own settings. */
const profile = () => String(store()?.nActiveProfileGameID ?? "");

let seen: Seen | null = null;
let byHand = ""; // the screen and profile where somebody turned it on although the screen can't do it
let tell: (() => void) | null = null;
let queue: Promise<unknown> = Promise.resolve();
const next = <T,>(job: () => Promise<T>): Promise<T> => {
  const result = queue.then(job);
  queue = result.catch(() => undefined);
  return result;
};
const keep = async (held: string[]) => {
  const result = await saveHeld(held);
  if (!result?.ok) throw new Error(result?.error ?? "could not save");
  if (seen) seen.held = held;
};

async function follow(ask: boolean) {
  if (ask || !seen) seen = await look();
  const on = isOn(), here = profile();
  if (seen && seen.capable !== null && on !== null && here) {
    const held = seen.held.includes(here);
    if (seen.auto && !seen.capable) {
      if (on && byHand !== `${seen.screen} ${here}`) {
        if (!held) await keep([...seen.held, here]); // first: it must not stay off if we stop here
        store().SetVRREnabled(false);
      }
    } else if (held) {
      if (!on) store().SetVRREnabled(true);
      await keep(seen.held.filter((p) => p !== here));
    }
  }
  tell?.();
}

/** Runs as long as the plugin. A screen or game that changes is looked at a few times, because Gamescope needs a moment. */
export function watchVrr() {
  let last = "", again = 0, asked = 0;
  const step = () => {
    const now = `${profile()} ${isOn()}`;
    const due = again > 0 && Date.now() - asked > 2000;
    if (now === last && !due) return;
    last = now;
    if (due) { again--; asked = Date.now(); }
    next(() => follow(due)).catch((e) => problem("VRR", e));
  };
  const changed = () => { again = 4; asked = 0; };
  changed();
  const screens = (window as any).SteamClient?.System?.DisplayManager?.RegisterForStateChanges?.(changed);
  const timer = window.setInterval(step, 1000);
  return () => { screens?.unregister?.(); window.clearInterval(timer); };
}

const STAGE: Record<string, string> = {
  build: "Getting ready.",
  unplug: "Unplug the dock from the Atlas now, and wait 5 seconds.",
  plug: "Ready. Plug the dock in.",
  on: "In use for this screen. Turn on VRR above if it is off. If the picture is wrong or goes black, turn VRR off.",
  remove: "Unplug the dock to finish turning it off, or restart.",
};
const setDockVrr = callable<[boolean], Result>("set_dock_vrr");

export function Vrr({ dock, refresh, fail, confirm }: {
  dock?: DockVrrState; refresh: () => Promise<void>; fail: (what: string, r: Result) => void;
  confirm: (title: string, text: string, yes: () => void) => void;
}) {
  const [, draw] = useState(0);
  useEffect(() => {
    tell = () => draw((n) => n + 1);
    next(() => follow(true)).catch((e) => problem("VRR", e));
    return () => { tell = null; };
  }, []);
  const on = isOn(), can = seen?.capable ?? null;
  const change = (value: boolean) => next(async () => {
    const here = profile();
    byHand = value && seen && seen.capable === false ? `${seen.screen} ${here}` : "";
    if (seen?.held.includes(here)) await keep(seen.held.filter((p) => p !== here));
    store().SetVRREnabled(value);
    window.setTimeout(() => draw((n) => n + 1), 500);
  }).catch((e) => problem("VRR", e));
  const auto = async (value: boolean) => {
    fail("VRR", await saveAuto(value));
    byHand = "";
    await next(() => follow(true)).catch((e) => problem("VRR", e));
  };
  const patch = async (value: boolean) => { fail("VRR through a dock", await setDockVrr(value)); await refresh(); };
  const ask = (value: boolean) => value
    ? confirm("Alpha: use it at your own risk?", "This is not finished. It changes Intel's graphics driver while it runs, for the screen on your dock. On the only monitor tried so far, the picture went black every few seconds. In the worst case the Atlas stops, and you lose what you did not save. It is then off after the restart. A restart always removes it. Save your game first.", () => patch(true))
    : patch(false);
  return <>
    <PanelSectionRow>
      <ToggleField label="VRR" checked={!!on} disabled={on === null} onChange={change}
        description={on === null ? "Steam's switch was not found." : can === false ? "This screen has no VRR. Off is right here: then Steam's frame rate slider fits the screen again." : "The same switch as Steam's, but it also works on a screen without VRR."} />
    </PanelSectionRow>
    <PanelSectionRow>
      <ToggleField label="Off on screens without VRR" checked={!!seen?.auto} disabled={!seen} onChange={auto}
        description="Turns VRR off by itself on such a TV or monitor, and on again when you are back on a screen that has it." />
    </PanelSectionRow>
    {dock && <PanelSectionRow>
      <ToggleField label="VRR through a dock (alpha)" checked={dock.on} disabled={!!dock.missing && !dock.on} onChange={ask}
        description={dock.missing ? `Not possible: ${dock.missing}.` : "Not finished, use it at your own risk. For a TV or monitor with VRR on a dock with HDMI, where Linux doesn't offer it. Doesn't work with HDR on."} />
    </PanelSectionRow>}
    {dock && (dock.on || dock.stage === "remove" || dock.problem) && <PanelSectionRow>
      <Field label="Dock" focusable description={dock.problem ? `Not in use: ${dock.problem}` : STAGE[dock.stage] ?? "Looking at the screen."}>
        {dock.on && !dock.problem && dock.range ? `${dock.range[0]}–${dock.range[1]} Hz` : ""}</Field>
    </PanelSectionRow>}
  </>;
}
