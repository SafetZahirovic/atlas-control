import { Field, PanelSection, PanelSectionRow, SliderField } from "@decky/ui";
import { callable } from "@decky/api";
import { FC, useEffect, useRef, useState } from "react";
import { problem } from "./log";

type Values = { brightness: number; contrast: number; vibrancy: number; warmth: number };
export type PictureState = { values: Values; own: Values | null; is_own: boolean; filter: string | null; error: string | null };
const setPicture = callable<[Values, boolean], { ok: boolean; error: string | null }>("set_picture");
const setColourFilter = callable<[string | null], void>("set_colour_filter");

const PRESETS: { data: string; label: string; values: Values }[] = [
  { data: "standard", label: "Standard", values: { brightness: 0, contrast: 0, vibrancy: 0, warmth: 0 } },
  { data: "vivid", label: "Vivid", values: { brightness: 0, contrast: 15, vibrancy: 40, warmth: 0 } },
  { data: "dark", label: "Dark games", values: { brightness: 30, contrast: 0, vibrancy: 10, warmth: 0 } },
  { data: "evening", label: "Evening", values: { brightness: 0, contrast: -10, vibrancy: 0, warmth: 30 } },
];
const CHOICES = [...PRESETS, { data: "own", label: "Your own" }];
const SLIDERS: { key: keyof Values; label: string; top: number; description: string }[] = [
  { key: "brightness", label: "Brightness", top: 50, description: "Makes dark areas easier to see. Steam's own slider sets the backlight." },
  { key: "contrast", label: "Contrast", top: 50, description: "More difference between dark and light. The overall brightness stays about the same." },
  { key: "vibrancy", label: "Vibrancy", top: 100, description: "Stronger colours, down to grey" },
  { key: "warmth", label: "Warmth", top: 50, description: "Cooler to the left, warmer to the right" },
];
const same = (a: Values, b: Values) => SLIDERS.every(({ key }) => a[key] === b[key]);

/** Steam's Color Filter uses the same table in Gamescope, so ours stays away while it is on. */
export function watchColourFilter() {
  let told: string | null | undefined;
  let telling = false;
  const look = async () => {
    if (telling) return;
    const settings = (window as any).settingsStore?.m_ClientSettings;
    const value = settings?.accessibility_color_filter_name;
    const now = typeof value === "string" ? value : null;
    if (now === told) return;
    telling = true;
    try {
      if (told && now === "") await new Promise((r) => window.setTimeout(r, 1500)); // Steam takes its own away first
      await setColourFilter(now);
      told = now;
    } catch (e) { problem("colour filter", e); } finally { telling = false; }
  };
  look();
  const timer = window.setInterval(look, 3000);
  return () => window.clearInterval(timer);
}

export function Picture({ state, Press, Steps, fail }: {
  state: PictureState; Press: FC<any>; Steps: FC<any>; fail: (title: string, result: { ok: boolean; error: string | null }) => void;
}) {
  const [draft, setDraft] = useState<{ values: Values; own: boolean } | null>(null);
  const timer = useRef<number>();
  const latest = useRef(0);
  useEffect(() => { if (draft && same(draft.values, state.values) && draft.own === state.is_own) setDraft(null); }, [state.values]);
  const values = draft?.values ?? state.values;
  const preset = PRESETS.find((p) => same(p.values, values));
  const own = (draft?.own ?? state.is_own) || !preset;
  const change = (next: Values, byHand: boolean) => {
    setDraft({ values: next, own: byHand });
    window.clearTimeout(timer.current);
    const mine = ++latest.current;
    timer.current = window.setTimeout(async () => {
      try {
        const result = await setPicture(next, byHand);
        fail("Picture", result);
        if (!result.ok && mine === latest.current) setDraft(null);
      } catch (e) { problem("picture", e); if (mine === latest.current) setDraft(null); }
    }, 200);
  };
  if (state.filter !== "") return (
    <PanelSection title="Picture">
      <PanelSectionRow>
        <Field label="Not available" description={state.filter ? "Steam's Color Filter is on, and both use the same part of the system. Turn it off in Steam's Accessibility settings to use this." : "Could not read whether Steam's Color Filter is on, so the picture is left alone."} />
      </PanelSectionRow>
    </PanelSection>
  );
  return (
    <PanelSection title="Picture">
      <PanelSectionRow>
        <Steps label="Picture" description="Everything except Standard lowers the frame rate in games: about 14 % in our test. HDR games are not changed, and screenshots don't show it." selectedOption={own ? "own" : preset?.data} rgOptions={CHOICES}
          onChange={(o: { data: string }) => { const p = PRESETS.find((x) => x.data === o.data); if (p) change(p.values, false); else change(state.own ?? values, true); }} />
      </PanelSectionRow>
      {own && <>
        {SLIDERS.map(({ key, label, top, description }) => (
          <PanelSectionRow key={key}>
            <SliderField label={label} description={description} value={values[key]} min={-top} max={top} step={5} showValue onChange={(v) => change({ ...values, [key]: v }, true)} />
          </PanelSectionRow>
        ))}
        <PanelSectionRow><Press layout="below" onClick={() => change(PRESETS[0].values, true)}>Set all to 0</Press></PanelSectionRow>
      </>}
      {state.error && <PanelSectionRow><Field label="The picture was not changed" description={state.error} /></PanelSectionRow>}
    </PanelSection>
  );
}
