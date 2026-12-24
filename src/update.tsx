import { Field, PanelSection, PanelSectionRow, Router, ToggleField, useQuickAccessVisible } from "@decky/ui";
import { addEventListener, callable, removeEventListener, toaster } from "@decky/api";
import { FC, useEffect, useState } from "react";
import { problem } from "./log";

type Result = { ok: boolean; error: string | null };
type Update = { version: string; new: string | null; notes: string[]; error: string | null; checked: boolean; failed: string | null; auto: boolean; bad: string | null; busy: boolean };
const getUpdate = callable<[boolean], Update>("get_update");
const setAuto = callable<[boolean], Result>("set_auto_update");
const install = callable<[boolean], Result>("install_update");

let looking = false; // at the menu: an update restarts Decky, so it waits until nobody uses it
const LOOK_EVERY = 10 * 60000;

export function watchUpdates() {
  const news = addEventListener<[string]>("plugin_update", (version) => toaster.toast({ title: "Atlas Control", body: `Version ${version} is available` }));
  const timer = window.setInterval(async () => {
    try {
      if (looking || Router.MainRunningApp) return;
      const update = await getUpdate(false);
      if (!update?.auto || !update.new || update.new === update.bad || update.busy || looking || Router.MainRunningApp) return;
      await install(true);
    } catch (e) { problem("update", e); }
  }, LOOK_EVERY);
  return () => { window.clearInterval(timer); removeEventListener("plugin_update", news); };
}

/** For the whole panel, whichever tab is open. */
export function useMenuOpen() {
  const visible = useQuickAccessVisible();
  useEffect(() => {
    looking = visible;
    return () => { looking = false; };
  }, [visible]);
}

export function Updates({ Press, fail }: { Press: FC<any>; fail: (title: string, result: Result) => void }) {
  const [update, setUpdate] = useState<Update | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const visible = useQuickAccessVisible();
  const refresh = async (look = false) => { try { setUpdate(await getUpdate(look)); } catch (e) { problem("update", e); } };
  useEffect(() => {
    if (visible) refresh();
  }, [visible]);
  if (!update) return null;
  const check = async () => { setBusy("Checking"); await refresh(true); setBusy(null); };
  const start = async () => {
    setBusy("Updating. Decky restarts in a moment");
    try {
      const result = await install(false);
      fail("Update", result);
      if (result.ok) return; // the new version draws this again
    } catch (e) { fail("Update", { ok: false, error: String(e) }); }
    setBusy(null);
    await refresh();
  };
  const state = update.error ? `Could not check: ${update.error}` : update.new ? `Version ${update.new} is available` : update.checked ? "This is the latest version" : "Not checked yet";
  return (
    <PanelSection title="Updates">
      <PanelSectionRow><Field label={`Version ${update.version}`} description={state} /></PanelSectionRow>
      {update.bad && update.bad === update.new && <PanelSectionRow><Field label={`Version ${update.bad} did not start`} description="The version before it was put back. Please tell us with Send feedback." /></PanelSectionRow>}
      {update.new && update.notes.length > 0 && <PanelSectionRow><Field label="What's new" description={<>{update.notes.map((note, i) => <div key={i}>• {note}</div>)}</>} /></PanelSectionRow>}
      <PanelSectionRow>
        <Press layout="below" disabled={!!busy || update.busy} onClick={update.new ? start : check}
          description={update.new ? "Restarts Decky, so close your game first. If the new version does not start, this one comes back." : undefined}>
          {busy ?? (update.new ? `Update to ${update.new}` : "Check for updates")}
        </Press>
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField label="Update automatically" checked={update.auto}
          description="Installs new versions from GitHub when no game is open and this menu is closed. Decky and its other plugins restart."
          onChange={async (v) => { fail("Updates", await setAuto(v)); await refresh(); }} />
      </PanelSectionRow>
    </PanelSection>
  );
}
