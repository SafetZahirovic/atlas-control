import { ButtonItem, ColorPickerModal, ConfirmModal, DialogButton, DropdownItem, Field, Focusable, GamepadButton, Menu, MenuItem, PanelSection, PanelSectionRow, Router, SliderField, ToggleField, showContextMenu, showModal, staticClasses, useQuickAccessVisible } from "@decky/ui";
import { addEventListener, callable, definePlugin, removeEventListener, toaster } from "@decky/api";
import { Fragment, ReactNode, useEffect, useRef, useState } from "react";
import { note, problem } from "./log";
import { FaChevronDown, FaChevronUp, FaFan, FaGamepad, FaLightbulb, FaCog, FaTachometerAlt, FaTv } from "react-icons/fa";
import { addBadge, refreshBadge } from "./badge";
import { CollectionSwitch, watchCollection } from "./collection";
import { Feedback } from "./feedback";
import { Picture, PictureState, watchColourFilter } from "./picture";
import { Updates, useMenuOpen, watchUpdates } from "./update";
import { multiplier, switchOverrides } from "./launch";
import { Overview, Splash } from "./splash";
import { DockVrrState, Vrr, watchVrr } from "./vrr";

interface Lights {
  enabled: boolean; effect: string; left: string; right: string; logo: string; second: string; brightness: number; logo_brightness: number; speed: number;
}
interface Result { ok: boolean; error: string | null; note?: string | null; }
interface Curve { points: number[]; temps: number[]; least: number[]; start: number[]; missing: string | null; now: { temp: number; percent: number; slowing?: boolean } | null; problem: string | null; still?: number | null }
interface ProfileState { game: number | null; on: boolean; own: string[] }
interface LastSleep { slept: boolean | null; minutes: number | null; deep: number | null; used: number | null; hibernated?: boolean; direct?: boolean; plugged: boolean; blame: string | null }
interface ClockState { on: boolean; error: string | null; problem: string | null; fixed: number | null; sleep: LastSleep | null }
interface State {
  lights_problem?: string | null;
  supported: boolean; mode?: string | null; fans?: (number | null)[]; temp?: number | null;
  pad?: PadState; limit?: number | null; boost?: number | null; charging?: boolean; watts?: number | null; gpu?: { clock: number | null; top: number | null; busy: number | null; held: string | null } | null; custom?: { watts: number; boost: number; speed: string }; steam_tdp?: boolean; fan?: string; curve?: Curve; keep?: boolean; follow?: boolean; lights?: Lights; rumble?: number; soft?: number; overlay?: boolean; screen_off?: boolean; dock?: DockState; dock_vrr?: DockVrrState; hibernate?: HibernateState; cpu_boost?: { choice: string; error: string | null }; gpu_min?: { choice: number; error: string | null }; away?: { quiet: boolean; freeze: boolean; now: boolean; problem: string | null }; badge?: boolean; picture?: PictureState; wake?: { on: boolean; error: string | null }; quiet_sleep?: QuietSleep; clock?: ClockState; profile?: ProfileState; vrr?: { on: boolean; running: boolean; low: number | null; high: number | null; busy: boolean } | null; charge?: number | null; error?: string | null;
}
const getState = callable<[], State>("get_state");
const setMode = callable<[string], Result>("set_mode");
const setLights = callable<[Lights], Result>("set_lights");
const setRumble = callable<[number, number], Result>("set_rumble");
const testRumble = callable<[boolean], Result>("test_rumble");
interface ButtonState { map: Record<string, string>; left: number | null; error: string | null }
const getButtons = callable<[], ButtonState>("get_buttons");
const tryButtons = callable<[Record<string, string>], Result>("try_buttons");
const finishButtons = callable<[boolean], Result>("finish_buttons");
const setCharge = callable<[number], Result>("set_charge");
const setCustom = callable<[number, number, string], Result>("set_custom");
const setFans = callable<[string], Result>("set_fans");
const setCurve = callable<[number[]], Result>("set_curve");
const removeSteamTdp = callable<[], Result>("remove_steam_tdp");
const setOverlay = callable<[boolean], Result>("set_overlay");
type Check = { system: string; file: string | null; checks: { name: string; ok: boolean; note: string }[] };
const checkSystem = callable<[], Check>("check_system");
const setVrr = callable<[boolean], Result>("set_vrr");
const setWake = callable<[boolean], Result>("set_wake");
type QuietSleep = Record<"light" | "volume" | "usbc", { on: boolean; missing: string | null; problem: string | null }>;
const setQuietSleep = callable<[string, boolean], Result>("set_quiet_sleep");
const QUIET_SLEEP: { name: keyof QuietSleep; label: string; text: string }[] = [
  { name: "light", label: "Power light off", text: "The light at the power button goes off during sleep, as in Windows." },
  { name: "volume", label: "Volume buttons don't wake", text: "Only the power button wakes the Atlas." },
  { name: "usbc", label: "Deeper sleep", text: "Turns off a USB-C driver that keeps disturbing sleep. Charging and monitors worked without it. If a dock or adapter doesn't, turn this off." },
];
interface PadState { off: boolean; left: number | null; problem: string | null }
const setPad = callable<[boolean], Result>("set_pad");
const keepPadOff = callable<[], Result>("keep_pad_off");
const setProfile = callable<[number, boolean, boolean], Result>("set_profile");
interface HibernateState { minutes: number; missing: string | null; busy: boolean; ready: boolean; problem: string | null; failed?: string | null; size: number }
const setHibernate = callable<[number], Result>("set_hibernate");
const hibernateNow = callable<[], Result>("hibernate_now");
const AT_ONCE = -1;
const HIBERNATE = [{ data: 0, label: "Off" }, { data: AT_ONCE, label: "Immediately" }, { data: 30, label: "30 min" }, { data: 60, label: "1 hour" }, { data: 120, label: "2 hours" }, { data: 240, label: "4 hours" }, { data: 480, label: "8 hours" }];
const setClock = callable<[boolean], Result>("set_clock");
const setBadge = callable<[boolean], Result>("set_badge");
const setHomeQuiet = callable<[boolean], Result>("set_home_quiet");
const setCpuBoost = callable<[string], Result>("set_cpu_boost");
const CPU_BOOSTS = [{ data: "off", label: "Off" }, { data: "capped", label: "Capped" }, { data: "on", label: "On" }];
const CPU_BOOST_TEXT: Record<string, string> = {
  off: "Coolest. The processor stays at 1.5 to 1.9 GHz in every mode, and many games run slower.",
  capped: "Cooler. The fastest cores stop at 3.1 GHz in every mode. Games that need a lot of the processor can run slower.",
  on: "Normal. Up to 4.7 GHz for short moments, which can cause heat peaks.",
};
const setGpuMin = callable<[number], Result>("set_gpu_min");
const GPU_CLOCKS = [{ data: 0, label: "Automatic" }, ...[1200, 1400, 1600, 1800, 2000, 2200].map((mhz) => ({ data: mhz, label: `${mhz} MHz` }))];
interface DockState { games: boolean; lines: number; mode: string | null; skip: number[]; docked: boolean; last: { app: number; ok: boolean | null; note: string } | null; error: string | null; anticheat: string; game: { app: number; guard: string | null } | null }
const setDock = callable<[Partial<DockState>], Result>("set_dock");
const DOCK_LINES = [{ data: 1080, label: "1080p" }, { data: 1440, label: "1440p" }, { data: 2160, label: "4K" }, { data: 0, label: "Native" }];
const GUARDED = [{ data: "off", label: "Left alone" }, { data: "screen", label: "Screen only" }, { data: "all", label: "On, at your own risk" }];
const GUARDED_TEXT: Record<string, string> = {
  off: "They keep the resolution they started with. Restart the game after docking to get the right one.",
  screen: "Changes only the screen around the game. Nothing runs inside it. You may have to choose the resolution in the game, and it does not work in every game.",
  all: "Works as in other games, with a small program next to the game. Anti-cheat could react to that.",
};
const setHomeFreeze = callable<[boolean], Result>("set_home_freeze");
const setScreenOff = callable<[boolean], Result>("set_screen_off");
const screenOffNews = callable<[boolean], void>("screen_off_news");
const screenOffStay = callable<[], void>("screen_off_stay");
const screenOffStop = callable<[], void>("screen_off_stop");
const setKeep = callable<[boolean], void>("set_keep");
const stopFollow = callable<[], boolean>("stop_follow");

const FANS = [{ data: "auto", label: "Automatic" }, { data: "quiet", label: "Quiet" }, { data: "balance", label: "Balance (fastest)" }];
const OWN = { data: "curve", label: "Your own curve" };
const SPEEDS = [{ data: "low", label: "Low (slow in games)" }, { data: "balanced", label: "Balanced" }, { data: "high", label: "High" }];
const MODES = [
  { data: "ultra", label: "Ultra quiet (12 W)" }, { data: "quiet", label: "Quiet (15 W)" }, { data: "balanced", label: "Balanced (20 W)" },
  { data: "performance", label: "Performance (25 W)" }, { data: "turbo", label: "Turbo (30 W)" }, { data: "custom", label: "Custom" },
];
const show = (v: number | null | undefined, unit: string) => (v == null ? "–" : `${v} ${unit}`);

interface Xess {
  installed: boolean; version: string | null; latest: string | null; update: boolean; checked: number;
  step: string | null; error: string | null; driver: string | null; reboot: boolean;
}
const getXess = callable<[], Xess | null>("get_xess");
const xessAction = callable<[string], boolean>("xess_action");

interface Reply<T> { ok: boolean; error: string | null; result: T | null }
interface Game { appid: number; name: string; shortcut?: boolean }
interface GameInfo extends Game {
  folders: string[]; upscalers: string[]; anticheat: boolean; dll: string; dlls: string[];
  installed: { folder: string; version: string; dll: string; upscaler: string; live: string | null; fsr: boolean; nightly?: boolean } | null;
  clawdeck: boolean; has_xess: boolean; fsr_problem: string | null;
}
const optiGames = callable<[], Reply<Game[]>>("opti_games");
const optiInspect = callable<[number], Reply<GameInfo>>("opti_inspect");
const optiInstall = callable<[number, string, string, string, boolean], Reply<{ new: string[]; old: string[]; fg: number }>>("opti_install");
const optiRemove = callable<[number], Reply<{ old: string[]; fg: number }>>("opti_remove");
interface Settings {
  appid: number; name: string; upscaler: string; sharpness: number; ratio: number; fps: boolean;
  fg: number; fg_source: string; fg_found: string[]; hud: boolean; driver: boolean; spoof: boolean;
  patcher: { on: boolean; can: boolean; known: boolean };
  keys: { menu: number; framegen: number; fps: number; fps_style: number };
}
const optiSettings = callable<[number], Reply<Settings>>("opti_settings");
const optiSave = callable<[number, number, number, boolean, number, string, boolean, boolean], Reply<Settings>>("opti_save");
const optiPatcher = callable<[number, boolean], Reply<Settings>>("opti_patcher");
interface Running {
  problem: string | null;
  values: { fg: number; ready: number; max: number; sharp: number; ratio: number; fps: number; api: number; upscaler: string; index: number; switching: number } | null;
}
const optiLive = callable<[number, Record<string, number>], Reply<Running>>("opti_live");
const optiSwitch = callable<[number, string, boolean], Reply<unknown>>("opti_switch");
const pressKey = callable<[number], Reply<null>>("press_key");
const optiStep = callable<[], string | null>("opti_step");

const fail = (what: string, r: Result) => { if (!r.ok) note(`${what}: ${r.error}`); if (!r.ok) toaster.toast({ title: "Atlas Control", body: `${what}: ${r.error}` }); };

type Option = { data: any; label: string };

// While the menu is closed or covered, nothing needs to be read again.
let shown = true;

// Steam moves away from a button that becomes disabled, so this one only looks that way.
function Press({ disabled, onClick, children, ...rest }: any) {
  return (
    <ButtonItem {...rest} onClick={(e: MouseEvent) => { if (!disabled) onClick?.(e); }}>
      <span style={{ opacity: disabled ? 0.4 : 1, display: "block", width: "100%" }}>{children}</span>
    </ButtonItem>
  );
}

const opened: Record<string, boolean> = {};

/** Details that stay out of the way until the row is pressed. */
function Accordion({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  const [open, setOpen] = useState(!!opened[id]);
  return (
    <>
      <PanelSectionRow>
        <Press layout="below" onClick={() => { opened[id] = !open; setOpen(!open); }}>
          <span style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%" }}>
            <span>{label}</span>{open ? <FaChevronUp /> : <FaChevronDown />}
          </span>
        </Press>
      </PanelSectionRow>
      {open && children}
    </>
  );
}

// For a few choices: a slider stays in the panel, a menu would cover it. "rest" waits until the slider stops.
function Steps({ label, description, selectedOption, rgOptions, onChange, disabled, rest }: {
  label: string; description?: string; selectedOption: any; rgOptions: Option[]; onChange: (o: Option) => void; disabled?: boolean; rest?: boolean;
}) {
  const [pick, setPick] = useState<number | null>(null);
  const timer = useRef<number>();
  const at = pick ?? rgOptions.findIndex((o) => o.data === selectedOption);
  const change = (i: number) => {
    if (!rest) { onChange(rgOptions[i]); return; }
    setPick(i);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => { try { await onChange(rgOptions[i]); } finally { setPick(null); } }, 600);
  };
  return (
    <SliderField label={`${label}: ${rgOptions[at]?.label ?? "Not chosen"}`} description={description} value={Math.max(at, 0)} min={0} max={rgOptions.length - 1} step={1}
      notchCount={rgOptions.length} notchTicksVisible disabled={disabled} onChange={change} />
  );
}

// Steam's own dropdown keeps a copy of the value and can go on showing an old one. This always shows what it is given.
function Choice({ label, description, selectedOption, rgOptions, onChange, disabled, strDefaultLabel }: {
  label: string; description?: string; selectedOption: any; rgOptions: Option[]; onChange: (o: Option) => void; disabled?: boolean; strDefaultLabel?: string;
}) {
  const open = (e: MouseEvent) => showContextMenu(
    <Menu label={label}>
      {rgOptions.map((o) => (
        <MenuItem key={String(o.data)} selected={o.data === selectedOption} onClick={() => { if (o.data !== selectedOption) onChange(o); }}>{o.label}</MenuItem>
      ))}
    </Menu>, e.currentTarget ?? undefined);
  return (
    <Press layout="below" label={label} description={description} disabled={disabled} onClick={open}>
      {rgOptions.find((o) => o.data === selectedOption)?.label ?? strDefaultLabel ?? "Choose"}
    </Press>
  );
}

function hexToHsl(hex: string) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min, l = (max + min) / 2;
  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  const h = d === 0 ? 0 : max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return { h: Math.round(h * 60), s: Math.round(s * 100), l: Math.round(l * 100) };
}
function hslToHex(text: string) {
  const [h, s, l] = (text.match(/[\d.]+/g) ?? []).map(Number);
  const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
  const part = (n: number) => {
    const k = (n + h / 30) % 12;
    return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, "0");
  };
  return `#${part(0)}${part(8)}${part(4)}`;
}

function ColorButton({ label, value, onPick }: { label: string; value: string; onPick: (hex: string) => void }) {
  const open = () => {
    const { h, s, l } = hexToHsl(value);
    const modal = showModal(<ColorPickerModal title={label} defaultH={h} defaultS={s} defaultL={l}
      onConfirm={(text: string) => onPick(hslToHex(text))} closeModal={() => modal.Close()} />);
  };
  return (
    <PanelSectionRow>
      <Press layout="below" onClick={open}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          {label}<div style={{ width: 28, height: 18, borderRadius: 4, background: value, border: "1px solid #888" }} />
        </div>
      </Press>
    </PanelSectionRow>
  );
}

const EFFECTS: { data: string; label: string; about?: string }[] = [
  { data: "solid", label: "Solid" }, { data: "breathing", label: "Breathing" },
  { data: "flash", label: "Flash", about: "Blinks on and off." },
  { data: "cycle", label: "Colour cycle", about: "Both rings go through all colours together." },
  { data: "wave", label: "Wave", about: "Colours move from the left ring to the right one." },
  { data: "rainbow", label: "Rainbow", about: "All colours turn around each ring." },
  { data: "two", label: "Two colours", about: "Fades between two colours of your own." },
  { data: "chase", label: "Chase", about: "One light runs around each ring." },
  { data: "heartbeat", label: "Heartbeat", about: "Two quick beats and a pause." },
  { data: "fire", label: "Fire", about: "Flickers like flames." },
  { data: "screen", label: "Ambilight", about: "The rings follow the screen. Each of the four lights in a ring shows the colours of its own part of the screen. The left ring has the left half. Uses a little more power than the other effects." },
  { data: "off", label: "Lights off" },
];
const COLOURFUL = ["cycle", "wave", "rainbow", "fire", "screen"]; // these bring their own colours
const STEADY_BACK = ["flash", "two", "chase", "fire", "screen"];

function Lighting({ saved, problem, onSave }: { saved: Lights; problem?: string | null; onSave: (l: Lights) => void }) {
  const [lights, setLocal] = useState(saved);
  const latest = useRef(saved);
  const timer = useRef<number>();
  const change = (part: Partial<Lights>) => {
    latest.current = { ...latest.current, ...part };
    setLocal(latest.current);
    onSave(latest.current);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => fail("Lighting", await setLights(latest.current)), 400);
  };
  const own = COLOURFUL.includes(lights.effect);
  return (
    <PanelSection title="Lighting">
      <PanelSectionRow>
        <ToggleField label="Custom lighting" description="Off brings back the original joystick lighting" checked={lights.enabled}
          onChange={(enabled) => change({ enabled })} />
      </PanelSectionRow>
      {lights.enabled && <>
        <PanelSectionRow>
          <DropdownItem label="Effect" description={EFFECTS.find((e) => e.data === lights.effect)?.about} selectedOption={lights.effect}
            rgOptions={EFFECTS.map(({ data, label }) => ({ data, label }))} onChange={(o: { data: string }) => change({ effect: o.data })} />
        </PanelSectionRow>
        {lights.effect === "screen" && problem && <PanelSectionRow><div style={{ fontSize: 12, color: "#ffc82c" }}>Not following now: {problem}.</div></PanelSectionRow>}
        {lights.effect !== "off" && <>
          {!own && <ColorButton label={lights.left === lights.right ? "Rings" : "Rings (now two colours)"} value={lights.left} onPick={(left) => change({ left, right: left })} />}
          {lights.effect === "two" && <ColorButton label="Second colour" value={lights.second} onPick={(second) => change({ second })} />}
          <PanelSectionRow>
            <SliderField label="Rings brightness" value={lights.brightness} min={0} max={100} step={5} showValue onChange={(brightness) => change({ brightness })} />
          </PanelSectionRow>
          <ColorButton label="Back" value={lights.logo} onPick={(logo) => change({ logo })} />
          <PanelSectionRow>
            <SliderField label="Back brightness" value={lights.logo_brightness} min={0} max={100} step={5} showValue onChange={(logo_brightness) => change({ logo_brightness })} />
          </PanelSectionRow>
          {STEADY_BACK.includes(lights.effect) && <PanelSectionRow><div style={{ fontSize: 12, opacity: 0.7 }}>The light on the back stays steady with this effect.</div></PanelSectionRow>}
          {own && !STEADY_BACK.includes(lights.effect) && <PanelSectionRow><div style={{ fontSize: 12, opacity: 0.7 }}>The light on the back joins in if it can, and otherwise stays steady in its own colour.</div></PanelSectionRow>}
          {!own && <Accordion id="lights" label="Each ring by itself">
            <ColorButton label="Left ring" value={lights.left} onPick={(left) => change({ left })} />
            <ColorButton label="Right ring" value={lights.right} onPick={(right) => change({ right })} />
          </Accordion>}
          {lights.effect !== "solid" && lights.effect !== "screen" && (
            <PanelSectionRow>
              <SliderField label="Speed" value={lights.speed} min={0} max={20} step={1} showValue onChange={(speed) => change({ speed })} />
            </PanelSectionRow>
          )}
        </>}
      </>}
    </PanelSection>
  );
}

// Fine steps at the low end, where the motors are already strong.
const SOFT = ["Off", "A little", "Medium", "A lot", "Most"];
const STRENGTHS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 30, 40, 50, 60, 70, 80, 90, 100];
const nearest = (v: number) => STRENGTHS.reduce((best, s, i) => (Math.abs(s - v) < Math.abs(STRENGTHS[best] - v) ? i : best), 0);

// InputPlumber's names; its North and West are the X and Y buttons.
const BUTTONS: Record<string, string> = {
  Guide: "Guide (hold)", QuickAccess: "Predator button (tap)", QuickAccess2: "Predator button (hold)", Select: "View / Select", SelectHold: "View / Select (hold)", Start: "Menu / Start", StartHold: "Menu / Start (hold)",
  South: "A", East: "B", North: "X", West: "Y", LeftBumper: "LB", RightBumper: "RB", LeftStick: "Left stick press", RightStick: "Right stick press",
  RightPaddle1: "M1 (back)", LeftPaddle1: "M2 (back)", DPadUp: "D-pad up", DPadDown: "D-pad down", DPadLeft: "D-pad left", DPadRight: "D-pad right",
};
const { QuickAccess2: _1, SelectHold: _2, StartHold: _3, ...PLAIN } = BUTTONS;
const ACTIONS: Record<string, string> = {
  ...PLAIN, Guide: "Steam menu (Guide)", QuickAccess: "Quick access menu (…)", RightPaddle1: "M1", LeftPaddle1: "M2", Screenshot: "Screenshot", Keyboard: "On-screen keyboard", None: "Nothing",
};
const usual = (b: string) => (b === "QuickAccess2" ? "Screenshot" : b.endsWith("Hold") ? "None" : b);
let lastButton = "Guide";

function BuiltIn({ pad, refresh }: { pad: PadState; refresh: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const run = async (job: () => Promise<Result>) => {
    setBusy(true);
    try { fail("Built-in controller", await job()); await refresh(); } finally { setBusy(false); }
  };
  return (
    <PanelSection title="Controller">
      <PanelSectionRow>
        <ToggleField label="Built-in controller" checked={!pad.off} disabled={busy} onChange={(on) => { run(() => setPad(on)); }}
          description={pad.off ? "Off for Steam and games, as if it was unplugged. It comes back when your other controller disconnects, and after a restart."
            : "Turn it off to play with another controller. The touch screen, volume and power buttons keep working."} />
      </PanelSectionRow>
      {pad.left !== null && <>
        <PanelSectionRow><Field label="Keep it off?" focusable description="No other controller is connected, so only the touch screen works. Without an answer it comes back by itself.">{pad.left} s</Field></PanelSectionRow>
        <PanelSectionRow><Press layout="below" disabled={busy} onClick={() => run(keepPadOff)}>Keep it off</Press></PanelSectionRow>
      </>}
      {pad.problem && <PanelSectionRow><Field label="Problem" focusable description={pad.problem} /></PanelSectionRow>}
    </PanelSection>
  );
}

function Buttons() {
  const [state, setState] = useState<ButtonState | null>(null);
  const [button, setButton] = useState(lastButton);
  const [both, setBoth] = useState(false);
  const [busy, setBusy] = useState(false);
  const active = useRef(true);
  const asked = useRef(0);
  const read = async () => {
    const mine = ++asked.current;
    const s = await getButtons();
    if (active.current && mine === asked.current) setState(s);
  };
  const trying = state?.left != null;
  useEffect(() => {
    active.current = true;
    read();
    return () => { active.current = false; };
  }, []);
  useEffect(() => {
    if (!trying) return;
    const id = window.setInterval(read, 1000);
    return () => window.clearInterval(id);
  }, [trying]);
  if (!state) return null;
  const run = async (job: () => Promise<Result>) => {
    setBusy(true);
    try { fail("Buttons", await job()); await read(); } finally { if (active.current) setBusy(false); }
  };
  const now = (b: string) => state.map[b] ?? usual(b);
  const assign = (target: string) => {
    const map = { ...state.map, [button]: target };
    if (both && button in ACTIONS && target in BUTTONS && target !== button) map[target] = button;
    run(() => tryButtons(map));
  };
  const changed = Object.keys(BUTTONS).filter((b) => now(b) !== usual(b));
  const missing = ["Guide", "QuickAccess", "South", "East"].filter((t) => !Object.keys(BUTTONS).some((b) => now(b) === t));
  return (
    <PanelSection title="Buttons">
      {trying && <>
        <PanelSectionRow><Field label="Keep these buttons?" description="Try them now. Without an answer they go back by themselves.">{state.left} s</Field></PanelSectionRow>
        <PanelSectionRow><Press layout="below" disabled={busy} onClick={() => run(() => finishButtons(true))}>Keep</Press></PanelSectionRow>
        <PanelSectionRow><Press layout="below" disabled={busy} onClick={() => run(() => finishButtons(false))}>Go back</Press></PanelSectionRow>
      </>}
      <PanelSectionRow>
        <Choice label="Button" selectedOption={button} rgOptions={Object.entries(BUTTONS).map(([data, label]) => ({ data, label }))}
          onChange={(o) => { lastButton = o.data; setButton(o.data); }} />
      </PanelSectionRow>
      <PanelSectionRow>
        <Choice label="Works as" selectedOption={now(button)} disabled={busy} onChange={(o) => assign(o.data)}
          rgOptions={Object.entries(ACTIONS).map(([data, label]) => ({ data, label: data === usual(button) ? `${label} (normal)` : label }))} />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField label="Swap the two" description="Also gives the other button this one's job" checked={both && button in ACTIONS} disabled={!(button in ACTIONS)} onChange={setBoth} />
      </PanelSectionRow>
      {(state.map.SelectHold || state.map.StartHold) && (
        <PanelSectionRow><Field label="About hold" description="Hold for half a second. A short press now works when you let go, and games can't see that button being held." /></PanelSectionRow>
      )}
      {changed.map((b) => <PanelSectionRow key={b}><Field label={BUTTONS[b]}>{ACTIONS[now(b)]}</Field></PanelSectionRow>)}
      {missing.length > 0 && <PanelSectionRow><Field label="Careful" description={`No button works as: ${missing.map((t) => ACTIONS[t]).join(", ")}`} /></PanelSectionRow>}
      {changed.length > 0 && <PanelSectionRow><Press layout="below" disabled={busy} onClick={() => run(() => tryButtons({}))}>All buttons back to normal</Press></PanelSectionRow>}
      {state.error && <PanelSectionRow><Field label="Error" description={state.error} /></PanelSectionRow>}
    </PanelSection>
  );
}

function Vibration({ saved, savedSoft, onSave }: { saved: number; savedSoft: number; onSave: (rumble: number, soft: number) => void }) {
  const [value, setValue] = useState(saved);
  const [soft, setSoft] = useState(savedSoft);
  const [busy, setBusy] = useState(false);
  const timer = useRef<number>();
  const change = (v: number, s: number) => {
    setValue(v);
    setSoft(s);
    onSave(v, s);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => fail("Vibration", await setRumble(v, s)), 300);
  };
  const test = async (real: boolean) => {
    setBusy(true);
    try { fail("Vibration test", await testRumble(real)); } finally { setBusy(false); }
  };
  return (
    <PanelSection title="Vibration">
      <PanelSectionRow>
        <SliderField label={value === 0 ? "Strength: off" : `Strength: ${value} %`} description="Set in the controller itself. 50 % is the factory setting." value={nearest(value)} min={0} max={STRENGTHS.length - 1} step={1}
          onChange={(i) => change(STRENGTHS[i], soft)} />
      </PanelSectionRow>
      <PanelSectionRow>
        <SliderField label={`Softer: ${SOFT[soft]}`} description="If the lowest strength is still too much, this runs the motors in short bursts." value={soft} min={0} max={SOFT.length - 1} step={1}
          disabled={value === 0} onChange={(s) => change(value, s)} />
      </PanelSectionRow>
      <PanelSectionRow>
        <Press layout="below" disabled={busy} description="Left, right, then both" onClick={() => test(true)}>Test the motors</Press>
      </PanelSectionRow>
      <PanelSectionRow>
        <Press layout="below" disabled={busy} description="The same test, the way games send it" onClick={() => test(false)}>Test as a game</Press>
      </PanelSectionRow>
    </PanelSection>
  );
}

function Range({ vrr, refresh }: { vrr: { on: boolean; running: boolean; low: number | null; high: number | null; busy: boolean }; refresh: () => Promise<void> }) {
  const [working, setWorking] = useState(false);
  const busy = working || vrr.busy;
  const change = async (on: boolean) => {
    setWorking(true);
    try { fail("VRR range", await setVrr(on)); await refresh(); } finally { setWorking(false); }
  };
  const ask = (on: boolean) => on
    ? showModal(<ConfirmModal strTitle="Wider VRR range" strOKButtonText="Turn on" onOK={() => change(true)}
        strDescription="This adds startup options to Bazzite and gives Linux an edited description of your screen. It needs a restart. If the screen stays black after that, turn it off over SSH or pick the previous Bazzite entry in the boot menu." />)
    : change(false);
  const restart = vrr.on !== vrr.running;
  return (
    <>
      <PanelSectionRow>
        <ToggleField label="VRR from 28 Hz" checked={vrr.on} disabled={busy} onChange={ask}
          description={busy ? "Changing startup options. This can take a minute." : "Instead of 48 Hz. Smoother between 28 and 48 FPS."} />
      </PanelSectionRow>
      <PanelSectionRow><Field label="Range now">{vrr.low && vrr.high ? `${vrr.low}–${vrr.high} Hz` : "–"}</Field></PanelSectionRow>
      {!busy && restart && (
        <PanelSectionRow>
          <Press layout="below" description="Needed before the change takes effect"
            onClick={() => (window as any).SteamClient.System.RestartPC()}>Restart now</Press>
        </PanelSectionRow>
      )}
      {!restart && vrr.on && vrr.low !== null && vrr.low > 28 && <PanelSectionRow><Field label="Not in use" description="Linux did not accept the wider range." /></PanelSectionRow>}
    </>
  );
}

/** Tells the backend about Steam's downloads for as long as the plugin runs, also while the panel is closed. */
function watchDownloads() {
  let now: Overview | null = null;
  let told = false;
  let running = false; // download mode: silence would look like a broken panel, so its end is told as well
  const steam = (window as any).SteamClient;
  const busy = () => !!now && now.update_appid > 0 && !now.paused && now.update_state !== "None" && !Router.MainRunningApp;
  const tell = () => { const b = busy(); if (b || told || running) { told = b; screenOffNews(b); } };
  const splash = new Splash(() => now, () => { screenOffStay(); }, () => { screenOffStop(); });
  const downloads = steam.Downloads.RegisterForDownloadOverview((o: Overview) => {
    if (o.remote_client_id && o.remote_client_id !== "0") return; // a download on another computer
    now = o;
    if (busy() !== told) tell();
  });
  const timer = window.setInterval(tell, 5000);
  const begin = addEventListener("screen_off_begin", () => { running = true; Router.CloseSideMenus(); splash.open(); });
  const dark = addEventListener("screen_dark", () => splash.light(false));
  const lit = addEventListener("screen_lit", () => splash.light(true));
  const end = addEventListener<[string]>("screen_off_end", (reason) => {
    running = false;
    splash.close();
    if (reason === "done" || reason === "battery") steam.System.SuspendPC();
  });
  // The backend has the power button during a download. This passes on what is meant for Steam.
  const press = addEventListener<[string]>("screen_power", (kind) => { steam.URL.ExecuteSteamURL(`steam://${kind}powerpress`); });
  return () => {
    downloads.unregister();
    window.clearInterval(timer);
    splash.close();
    removeEventListener("screen_off_begin", begin);
    removeEventListener("screen_dark", dark);
    removeEventListener("screen_lit", lit);
    removeEventListener("screen_off_end", end);
    removeEventListener("screen_power", press);
  };
}

function MainMenu({ away, mode, refresh }: { away: NonNullable<State["away"]>; mode?: string | null; refresh: () => Promise<void> }) {
  return (
    <PanelSection title="In the main menu">
      <PanelSectionRow>
        <ToggleField label="Ultra quiet" checked={away.quiet} onChange={async (v) => { fail("Main menu", await setHomeQuiet(v)); await refresh(); }}
          description={mode ? "12 W while you are in Steam's menus, also with a game in the background. Your own mode is back as soon as you return to the game." : "Choose a power mode first. It is used in your games."} />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField label="Freeze the game" checked={away.freeze} onChange={async (v) => { fail("Main menu", await setHomeFreeze(v)); await refresh(); }}
          description="The game stands still while you are in Steam's menus and goes on when you return. Not for online games: they lose the connection." />
      </PanelSectionRow>
      {(away.quiet || away.freeze) && away.problem && <PanelSectionRow><Field label="Not working now" description={away.problem} /></PanelSectionRow>}
    </PanelSection>
  );
}

const PARTS: Record<string, string> = { power: "power mode", fans: "fans", boost: "CPU boost", clock: "lowest graphics clock", picture: "picture", buttons: "buttons" };

function GameSettings({ profile, refresh, onReset }: { profile: ProfileState; refresh: () => Promise<void>; onReset: () => void }) {
  const game = Router.MainRunningApp as any, app = Number(game?.appid ?? 0), name = game?.display_name ?? "this game";
  const on = profile.on && profile.game === app;
  const busy = useRef(false);  // not a disabled switch: that would lose the focus
  const change = async (value: boolean, reset = false) => {
    if (busy.current) return;
    busy.current = true;
    try { fail("Game settings", await setProfile(app, value, reset)); await refresh(); if (reset) onReset(); } finally { busy.current = false; }
  };
  if (!(app > 0)) return null;
  const own = Object.keys(PARTS).filter((p) => profile.own.includes(p)).map((p) => PARTS[p]).join(", ");
  return (
    <PanelSection>
      <PanelSectionRow>
        <ToggleField label={`Own settings for ${name}`} checked={on} onChange={(v) => change(v)}
          description={!on ? "Power mode, fans, CPU boost, graphics clock, picture and buttons for this game only. Your normal settings are back when you close it."
            : own ? `Only for this game: ${own}. Everything else follows your normal settings.`
            : "Change the power mode, fans, CPU boost, graphics clock, picture or buttons now, and it only counts for this game."} />
      </PanelSectionRow>
      {on && own && <PanelSectionRow><Press layout="below" onClick={() => change(true, true)}>Use my normal settings again</Press></PanelSectionRow>}
    </PanelSection>
  );
}

function Docked({ dock, mode, refresh }: { dock: DockState; mode?: string | null; refresh: () => Promise<void> }) {
  const change = async (part: Partial<DockState>) => { fail("Docked mode", await setDock(part)); await refresh(); };
  const game = Router.MainRunningApp as any, app = Number(game?.appid ?? 0), off = dock.skip.includes(app), name = game?.display_name ?? "This game";
  const guard = dock.game?.app === app ? dock.game.guard : null;
  const ask = () => { showModal(<ConfirmModal strTitle="Use it at your own risk?" strOKButtonText="Turn on" onOK={() => change({ anticheat: "all" })}
    strDescription="This is for every game with anti-cheat, and for games the plugin does not know. To change the resolution, a small program runs in the game's Proton for a moment. It does not touch the game's files or memory, but anti-cheat could still see it as cheating. The game could close, or your account could be banned. Nobody knows how each anti-cheat reacts." />); };
  const modes = [{ data: null, label: "Same as handheld" }, ...MODES.filter((m) => m.data !== "custom")];
  return (
    <PanelSection title="Docked">
      <PanelSectionRow>
        <ToggleField label="Games follow the screen" checked={dock.games} disabled={!!dock.error && !dock.games} onChange={(games) => change({ games })}
          description={dock.error ? `Not available: ${dock.error}` : "A running game takes the resolution of your TV or monitor, and goes back when you unplug it. No restart needed. Set the game to borderless. Not every game follows, so save first."} />
      </PanelSectionRow>
      {dock.games && <>
        <PanelSectionRow>
          <Steps rest label="Highest resolution" selectedOption={dock.lines} rgOptions={DOCK_LINES} onChange={(o) => change({ lines: o.data })}
            description={dock.lines ? `For games on a TV or monitor. The picture is enlarged to fit a bigger one.${dock.lines === 2160 ? " 4K is too much for many games." : ""}` : "Games get the resolution that Steam uses on this screen. Steam remembers it for each screen, in Settings > Display."} />
        </PanelSectionRow>
        <PanelSectionRow>
          <Steps rest label="Games with anti-cheat" selectedOption={dock.anticheat} rgOptions={GUARDED} onChange={(o) => o.data === "all" && dock.anticheat !== "all" ? ask() : change({ anticheat: o.data })}
            description={`${GUARDED_TEXT[dock.anticheat]}${guard && dock.anticheat !== "off" && dock.last?.app === app ? ` ${name}, last time: ${dock.last.note}` : ""}`} />
        </PanelSectionRow>
        {app > 0 && !guard && (
          <PanelSectionRow>
            <ToggleField label={`${name} follows`} checked={!off} onChange={(on) => change({ skip: on ? dock.skip.filter((a) => a !== app) : [...dock.skip, app] })}
              description={dock.last?.app === app ? `Last time: ${dock.last.note}` : "Turn it off if the picture is wrong after docking. The plugin does not find every anti-cheat, so turn it off for other online games."} />
          </PanelSectionRow>
        )}
      </>}
      <PanelSectionRow>
        <Steps rest label="Power when docked" selectedOption={dock.mode} rgOptions={modes} disabled={!mode} onChange={(o) => change({ mode: o.data })}
          description={!mode ? "Choose a power mode in Power first. It is used in handheld." : dock.docked ? "In use now." : undefined} />
      </PanelSectionRow>
    </PanelSection>
  );
}

function Downloads({ on, refresh }: { on: boolean; refresh: () => Promise<void> }) {
  return (
    <PanelSection title="Downloads">
      <PanelSectionRow>
        <ToggleField label="Download with screen off" checked={on} onChange={async (v) => { fail("Screen off", await setScreenOff(v)); await refresh(); }}
          description="While Steam downloads, the power button turns the screen off instead of sleeping. Press it again to see the progress. Uses at most 8 W with the joystick lights off, and the back light too if you use custom lighting. Sleeps when the downloads are done." />
      </PanelSectionRow>
    </PanelSection>
  );
}

function SystemCheck() {
  const [result, setResult] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try { setResult(await checkSystem()); } catch (e) { toaster.toast({ title: "Atlas Control", body: String(e) }); } finally { setBusy(false); }
  };
  return (
    <PanelSection>
      <Accordion id="check" label="System check">
        <PanelSectionRow>
          <Press layout="below" disabled={busy} description="Shows what works on this system. Changes nothing." onClick={run}>{busy ? "Checking" : "Check this system"}</Press>
        </PanelSectionRow>
        {result && <PanelSectionRow><Field label="System">{result.system}</Field></PanelSectionRow>}
        {result?.checks.map((c) => <PanelSectionRow key={c.name}><Field label={c.name} description={c.note || undefined}>{c.ok ? "Works" : "Not here"}</Field></PanelSectionRow>)}
      </Accordion>
    </PanelSection>
  );
}

function Battery({ limit }: { limit: number }) {
  const [pick, setPick] = useState<number | null>(null);
  const timer = useRef<number>();
  const change = (v: number) => {
    setPick(v);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => { fail("Charge limit", await setCharge(v)); window.setTimeout(() => setPick(null), 2500); }, 700);
  };
  const value = pick ?? limit;
  return (
    <PanelSection title="Battery">
      <PanelSectionRow>
        <SliderField label="Stop charging at" description={value === 100 ? "No limit" : `Resumes below ${value - 5} %`}
          value={value} min={60} max={100} step={5} valueSuffix=" %" showValue onChange={change} />
      </PanelSectionRow>
    </PanelSection>
  );
}

function XessPanel() {
  const [x, setX] = useState<Xess | null>(null);
  const refresh = async () => { if (!shown) return; try { setX(await getXess()); } catch (e) { problem("panel", e); } };
  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 2000);
    return () => window.clearInterval(id);
  }, []);
  if (!x) return null;

  const run = async (action: string) => {
    if (action !== "check" && Router.MainRunningApp) {
      toaster.toast({ title: "XeSS XMX", body: "Close your game first." });
      return;
    }
    if (!(await xessAction(action))) toaster.toast({ title: "XeSS XMX", body: "Something is already running." });
    await refresh();
  };
  const ask = (action: string, title: string, text: string) =>
    showModal(<ConfirmModal strTitle={title} strDescription={text} onOK={() => run(action)} />);
  const busy = !!x.step;
  const about = "This replaces the Intel graphics driver for your session and changes a DLL in every Proton version and game. "
    + "It is a community project and has only been tested on SteamOS by its maker. Online games with anti-cheat may object to changed files.";

  return (
    <PanelSection title="XeSS XMX driver">
      <PanelSectionRow>
        <Field label={x.installed ? "Installed" : "Not installed"} description={x.driver ?? undefined}>
          {x.installed ? x.version ?? "unknown version" : ""}
        </Field>
      </PanelSectionRow>
      {x.latest && <PanelSectionRow><Field label="Latest version">{x.latest}</Field></PanelSectionRow>}
      {busy && <PanelSectionRow><Field label="Working" description={x.step} /></PanelSectionRow>}
      {x.error && <PanelSectionRow><Field label="Error" description={x.error} /></PanelSectionRow>}
      {x.reboot && !busy && (
        <PanelSectionRow>
          <Press layout="below" description="Needed before the change takes effect"
            onClick={() => (window as any).SteamClient.System.RestartPC()}>Restart now</Press>
        </PanelSectionRow>
      )}
      {(!x.installed || x.update) && (
        <PanelSectionRow>
          <Press layout="below" disabled={busy}
            onClick={() => ask("install", x.installed ? `Update to ${x.latest}?` : "Install the XeSS XMX driver?", about)}>
            {x.installed ? `Update to ${x.latest}` : "Install"}
          </Press>
        </PanelSectionRow>
      )}
      <PanelSectionRow>
        <Press layout="below" disabled={busy} onClick={() => run("check")}
          description={x.checked ? `Last checked ${new Date(x.checked * 1000).toLocaleString()}` : "Not checked yet"}>
          Check for updates
        </Press>
      </PanelSectionRow>
      {x.installed && (
        <PanelSectionRow>
          <Press layout="below" disabled={busy}
            onClick={() => ask("uninstall", "Remove the XeSS XMX driver?", "This brings back the normal driver and the original Proton files.")}>
            Uninstall
          </Press>
        </PanelSectionRow>
      )}
    </PanelSection>
  );
}

const steamApps = () => (window as any).SteamClient.Apps;
/** The game's launch options, or null when Steam does not answer: then they must not be overwritten. */
const launchOptions = (appid: number) => new Promise<string | null>((resolve) => {
  let done = false;
  let handle: { unregister: () => void } | undefined;
  const finish = (value: string | null) => {
    if (done) return;
    done = true;
    resolve(value);
    window.setTimeout(() => handle?.unregister(), 0);
  };
  window.setTimeout(() => finish(null), 5000);
  handle = steamApps().RegisterForAppDetails(appid, (d: any) => { if (d) finish(d.strLaunchOptions ?? ""); });
});
async function changeOptions(appid: number, change: (old: string) => string, manual: string) {
  const old = await launchOptions(appid);
  if (old === null) {
    showModal(<ConfirmModal bAlertDialog strTitle="Change the launch options yourself" strDescription={`Steam did not answer. ${manual}`} />);
    return;
  }
  if (change(old) === old) return;
  // Games that were added by hand have numbers from 2^31 on, and a call of their own.
  if (appid >= 2 ** 31) steamApps().SetShortcutLaunchOptions(appid, change(old));
  else steamApps().SetAppLaunchOptions(appid, change(old));
}

/** OptiScaler only listens inside the game, so close Steam's menu first and then press the key. */
async function sendKey(key: number) {
  Router.CloseSideMenus();
  await new Promise((done) => window.setTimeout(done, 800));
  fail("OptiScaler", await pressKey(key));
}

type Live = { now: Running["values"]; error: string | null };

/** Asks the helper inside the running game for its settings, every few seconds. */
function useLive(appid: number | null) {
  const [live, setLive] = useState<Live>({ now: null, error: null });
  const target = useRef(appid);
  target.current = appid;
  const ask = async (changes: Record<string, number> = {}): Promise<string | null> => {
    if (appid === null) return null;
    const r = await optiLive(appid, changes);
    if (target.current === appid) setLive({ now: r.result?.values ?? null, error: r.ok && r.result?.values ? null : r.error ?? r.result?.problem ?? "no answer" });
    return r.ok ? r.result?.problem ?? null : r.error;
  };
  useEffect(() => {
    setLive({ now: null, error: null });
    if (appid === null) return;
    let stop = false;
    let timer = 0;
    const next = async () => {
      try { if (shown) await ask(); } catch (e) { problem("panel", e); }
      if (!stop) timer = window.setTimeout(next, 3000);
    };
    next();
    return () => { stop = true; window.clearTimeout(timer); };
  }, [appid]);
  return { live, ask };
}

const inUse = (v: NonNullable<Live["now"]>) =>
  v.upscaler === "xess" ? UPSCALER_NAMES.xess : v.upscaler === "fsr31" && FSR_MODELS[v.index] ? FSR_MODELS[v.index]
    : v.upscaler;

function LiveControls({ appid, live, helper, nightly }: { appid: number; live: Live; helper: boolean; nightly: boolean }) {
  const [keys, setKeys] = useState<Settings["keys"] | null>(null);
  useEffect(() => {
    let active = true;
    setKeys(null);
    optiSettings(appid).then((r) => { if (active && r.ok && r.result) setKeys(r.result.keys); });
    return () => { active = false; };
  }, [appid]);
  if (!keys) return null;
  const button = (label: string, key: number, description?: string) => key > 0 && (
    <PanelSectionRow><Press layout="below" description={description} onClick={() => sendKey(key)}>{label}</Press></PanelSectionRow>
  );
  return (
    <PanelSection title="While you play">
      <PanelSectionRow>
        <Field label="Live changes" description={nightly ? "Not available with a nightly. Use OptiScaler's own menu while you play." : !helper ? 'To change settings while you play, close the game and press "Update or repair" once.'
          : live.error ? `Changes are used at the next start: ${live.error}` : undefined}>
          {!helper ? "Not installed" : live.now ? "On" : live.error ? "Off" : "Connecting"}
        </Field>
      </PanelSectionRow>
      {live.now && <PanelSectionRow><Field label="Upscaler in use">{live.now.switching ? "Changing" : inUse(live.now)}</Field></PanelSectionRow>}
      {button("Open OptiScaler's menu", keys.menu, "For everything that is not here. Press again to close it.")}
      {!live.now && button("Frame generation on/off", keys.framegen, "Only if it was on when the game started")}
      {!live.now && button("Show or hide FPS", keys.fps)}
      {button("Change FPS display", keys.fps_style)}
    </PanelSection>
  );
}

const RATIOS = [
  { data: 0, label: "Game's own setting" }, { data: 1, label: "Native (best image)" }, { data: 1.3, label: "Ultra Quality" },
  { data: 1.5, label: "Quality" }, { data: 1.7, label: "Balanced" }, { data: 2, label: "Performance" }, { data: 3, label: "Ultra Performance" },
];

// Settings that are chosen but not written yet, so a panel that opens meanwhile doesn't show the old ones.
const unsaved = new Map<number, { value: Settings; timer: number; fg: boolean }>();
let writes = 0;

function SavedSettings({ appid, live, ask, nightly }: { nightly: boolean; appid: number; live: Live["now"]; ask: (c: Record<string, number>) => Promise<string | null> }) {
  const [s, setS] = useState<Settings | null>(unsaved.get(appid)?.value ?? null);
  const [patching, setPatching] = useState<boolean | null>(null);
  const active = useRef(true);
  const current = useRef({ live, ask });
  current.current = { live, ask };
  const read = async (): Promise<void> => {
    const before = writes;
    const r = await optiSettings(appid);
    if (before !== writes) { read(); return; } // something was saved meanwhile, so this may be old
    if (active.current) setS(unsaved.get(appid)?.value ?? r.result);
  };
  useEffect(() => {
    active.current = true;
    read();
    return () => { active.current = false; };
  }, []);
  if (!s) return null;
  const change = (part: Partial<Settings>) => {
    const entry = { value: { ...(unsaved.get(appid)?.value ?? s), ...part }, timer: 0, fg: "fg" in part || !!unsaved.get(appid)?.fg };
    window.clearTimeout(unsaved.get(appid)?.timer);
    unsaved.set(appid, entry);
    setS(entry.value);
    entry.timer = window.setTimeout(async () => {
      const v = entry.value;
      let r: Result;
      try { r = await optiSave(appid, v.sharpness, v.ratio, v.fps, v.fg, v.fg_source, v.hud, v.spoof); } catch (e) { r = { ok: false, error: String(e) } as Result; }
      writes++;
      fail("Settings", r);
      const game = current.current;
      if (r.ok && v.fg !== -1 && (entry.fg || v.fg >= 3)) {
        await changeOptions(appid, (o) => multiplier(o, v.fg), v.fg >= 3 ? `Add this to the game's launch options: ${multiplier("", v.fg)}` : "Remove XESS_FG from the game's launch options.");
      }
      if (r.ok && game.live) {
        const now: Record<string, number> = { sharp: v.sharpness, ratio: v.ratio, fps: v.fps ? 1 : 0 };
        if (game.live.ready && v.fg !== -1) now.fg = v.fg;
        const problem = await game.ask(now);
        if (problem) toaster.toast({ title: "Used at the next start", body: problem });
      }
      if (unsaved.get(appid) !== entry) return; // changed again meanwhile
      unsaved.delete(appid);
      if (!r.ok && active.current) read(); // show what is really stored
    }, 600);
  };
  const patch = async (on: boolean) => {
    setPatching(on);
    let r: Reply<Settings>;
    try { r = await optiPatcher(appid, on); } catch (e) { r = { ok: false, error: String(e), result: null }; }
    writes++;
    fail("OptiPatcher", r);
    if (r.result) {
      // Only what this changed: other settings may still be waiting to be saved.
      const { patcher, spoof } = r.result;
      const waiting = unsaved.get(appid);
      if (waiting) waiting.value = { ...waiting.value, patcher, spoof };
      if (active.current) setS((old) => old && { ...old, patcher, spoof });
    }
    if (active.current) setPatching(null);
  };
  const patched = patching ?? s.patcher.on;
  const ratios = RATIOS.some((r) => r.data === s.ratio) ? RATIOS : [...RATIOS, { data: s.ratio, label: `Custom (${s.ratio}x)` }];
  const sources = [
    { data: "dlssg", label: "The game's DLSS frame generation" }, { data: "fsrfg", label: "The game's FSR frame generation" },
    { data: "upscaler", label: "OptiScaler's own" },
  ];
  const found = s.fg_found.includes(s.fg_source);
  return (
    <>
    <PanelSection title="Frame generation">
      <PanelSectionRow>
        <Steps label="Multiplier" selectedOption={s.fg} onChange={(o) => change({ fg: o.data })}
          description={live && !live.ready && s.fg > 0 ? "Restart the game to use this. It was off when the game started."
            : s.driver && s.spoof ? 'Only 2x works while "Show an NVIDIA GPU" is on'
            : live && s.fg > live.max + 1 ? `The running game is limited to ${live.max + 1}x. Restart it to use ${s.fg}x.`
            : s.fg === -1 ? "You set this up in OptiScaler's menu. Choosing something here replaces it." : !s.driver ? "3x and 4x need the XeSS XMX driver" : undefined}
          rgOptions={[...(s.fg === -1 ? [{ data: -1, label: "Set in OptiScaler" }] : []), { data: 0, label: "Off" }, { data: 2, label: "2x" },
            ...(s.driver ? [{ data: 3, label: "3x" }, { data: 4, label: "4x" }] : [])]} />
      </PanelSectionRow>
      {s.fg > 0 && (
        <PanelSectionRow>
          <Steps label="Source" selectedOption={s.fg_source} rgOptions={sources} onChange={(o) => change({ fg_source: o.data })}
            description={(live ? "Needs a game restart. " : "") + (s.fg_source === "upscaler" ? "Works in games without frame generation, but text and menus can flicker"
              : `${found ? "" : "Not found in this game. "}Also turn on frame generation in the game's settings`)} />
        </PanelSectionRow>
      )}
      {s.fg > 0 && s.fg_source === "upscaler" && (
        <PanelSectionRow>
          <ToggleField label="Reduce flickering text" description={live ? "Needs a game restart. Turn off if the game crashes." : "Turn off if the game crashes"} checked={s.hud} onChange={(hud) => change({ hud })} />
        </PanelSectionRow>
      )}
    </PanelSection>
    <PanelSection title="Image">
      <PanelSectionRow>
        <Steps label="Render resolution" selectedOption={s.ratio} rgOptions={ratios} onChange={(o) => change({ ratio: o.data })}
          description={live ? "Some games only notice this after you change their own upscaling quality" : undefined} />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField label="Own sharpness" checked={s.sharpness >= 0} onChange={(on) => change({ sharpness: on ? 30 : -1 })} />
      </PanelSectionRow>
      {s.sharpness >= 0 && (
        <PanelSectionRow>
          <SliderField label="Sharpness" value={s.sharpness} min={0} max={100} step={5} valueSuffix=" %" showValue onChange={(sharpness) => change({ sharpness })} />
        </PanelSectionRow>
      )}
      <PanelSectionRow>
        <ToggleField label="Show OptiScaler's FPS" checked={s.fps} onChange={(fps) => change({ fps })} />
      </PanelSectionRow>
    </PanelSection>
    <PanelSection title="Compatibility">
        {!s.patcher.can && !s.patcher.on ? (
          <PanelSectionRow>
            <Field label="OptiPatcher" description={s.patcher.known && nightly ? "Not available with a nightly" : s.patcher.known ? 'Not available with this OptiScaler setup. Try "Update or repair" above.'
              : "Not available: OptiPatcher doesn't know this game"} />
          </PanelSectionRow>
        ) : (
          <PanelSectionRow>
            <ToggleField label="OptiPatcher" checked={patched} disabled={patching !== null} onChange={patch}
              description={patching ? "Adding it to the game" : (live ? "Needs a game restart. " : "") + (patched
                ? "The game offers DLSS without an NVIDIA GPU. Turn this off if the game crashes or DLSS is missing, for example after a game update."
                : "Lets this game offer DLSS without showing it an NVIDIA GPU, so XeSS can use the XMX cores. Changes the running game, so don't use it online.")} />
          </PanelSectionRow>
        )}
        {s.driver && <PanelSectionRow>
          <ToggleField label="Show an NVIDIA GPU" checked={s.spoof} disabled={patched || patching !== null} onChange={(spoof) => change({ spoof })}
            description={patched ? "Not needed with OptiPatcher" : (live ? "Needs a game restart. " : "") + (s.spoof ? "XeSS can't use the XMX cores while this is on. Turn it off for better XeSS, 3x and 4x."
              : "Only turn this on if DLSS is missing from the game's settings. XeSS then can't use the XMX cores.")} />
        </PanelSectionRow>}
    </PanelSection>
    </>
  );
}

let lastGame: number | null = null; // reopen the tab on the same game

const UPSCALER_NAMES: Record<string, string> = { xess: "XeSS", fsr: "FSR 4.1.2", "fsr-lite": "FSR 4.1.2 Lite" };
// Positions in OptiScaler's list, as in FSR_INDEX of optiscaler_tool.py. The Skip variants can only be chosen in its own menu.
const FSR_MODELS: Record<number, string> = { 6: "FSR 4.1.2", 7: "FSR 4.1.2 Skip", 8: "FSR 4.1.2 QSkip", 9: "FSR 4.1.2 Lite", 10: "FSR 4.1.2 Lite Skip" };

function OtherGames() {
  const [games, setGames] = useState<Game[]>([]);
  const [info, setInfo] = useState<GameInfo | null>(null);
  const [folder, setFolder] = useState("");
  const [dll, setDll] = useState("dxgi");
  const [upscaler, setUpscaler] = useState("xess");
  const [nightly, setNightly] = useState(false);
  const [step, setStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<number | null>(lastGame);
  const [checking, setChecking] = useState(false);
  const request = useRef(0);
  const running = Number(Router.MainRunningApp?.appid ?? 0);
  const { live, ask } = useLive(info?.installed?.live && running === info.appid ? running : null);
  const working = useRef(false);

  useEffect(() => {
    optiGames().then((r) => { if (r.ok && r.result) setGames(r.result); else setError(r.error); });
    const playing = Number(Router.MainRunningApp?.appid ?? 0) || lastGame;
    if (playing !== null) load(playing);
    // Show a change that was started before the panel was closed.
    let seen = false;
    const id = window.setInterval(async () => {
      if (working.current || !shown) return;
      const s = await optiStep();
      if (working.current) return;
      if (s) { seen = true; setStep(s); }
      else if (seen) { seen = false; setStep(null); if (lastGame !== null) load(lastGame); }
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  const load = async (appid: number) => {
    const mine = ++request.current;
    lastGame = appid;
    setChosen(appid);
    setError(null);
    setInfo(null);
    setChecking(true);
    const r = await optiInspect(appid);
    if (mine !== request.current) return; // another game was chosen meanwhile
    setChecking(false);
    setInfo(r.result);
    if (!r.ok || !r.result) { setError(r.error); return; }
    setFolder(r.result.installed?.folder ?? r.result.folders[0] ?? "");
    setDll(r.result.dll);
    setUpscaler(r.result.installed?.upscaler ?? "xess");
    setNightly(!!r.result.installed?.nightly);
  };
  const work = async (job: () => Promise<string | null>) => {
    if (Router.MainRunningApp) { setError("Not applied. Close your game, then try again."); return; }
    setError(null);
    working.current = true;
    setStep("Starting");
    const id = window.setInterval(async () => { const s = await optiStep(); if (s) setStep(s); }, 1000);
    let problem: string | null = null;
    try { problem = await job(); } catch (e) { problem = String(e); } finally { window.clearInterval(id); working.current = false; setStep(null); }
    if (info) await load(info.appid);
    if (problem) setError(problem);
  };
  const install = (g: GameInfo, use = { folder, dll, upscaler, nightly }) => work(async () => {
    const r = await optiInstall(g.appid, use.folder, use.dll, use.upscaler, use.nightly);
    if (!r.ok || !r.result) return r.error;
    const { new: after, old: before, fg } = r.result;
    const change = (o: string, from: string[]) => { const next = switchOverrides(o, from, after); return fg >= 3 ? multiplier(next, fg) : next; };
    await changeOptions(g.appid, (o) => change(o, before), `Use these launch options: ${change("", [])}`);
    toaster.toast({ title: g.name, body: `Now set to ${UPSCALER_NAMES[use.upscaler]}. Used the next time the game starts.` });
    return null;
  });
  // Once OptiScaler is in the game, a new choice is applied right away like the other settings.
  const switchTo = async (g: GameInfo, next: string, playing: boolean) => {
    working.current = true;
    const r = await optiSwitch(g.appid, next, playing).catch((e) => ({ ok: false, error: String(e) }));
    working.current = false;
    if (lastGame !== g.appid) return;
    if (r.ok) {
      setInfo((i) => (i?.installed && i.appid === g.appid ? { ...i, installed: { ...i.installed, upscaler: next } } : i));
      toaster.toast({ title: g.name, body: playing ? `Changing to ${UPSCALER_NAMES[next]}. The picture can freeze for a second.`
        : `Now set to ${UPSCALER_NAMES[next]}. Used the next time the game starts.` });
    } else {
      setUpscaler(g.installed?.upscaler ?? "xess");
      setError(r.error);
    }
  };
  const pick = (part: Partial<{ folder: string; dll: string; upscaler: string; nightly: boolean }>) => {
    const next = { folder, dll, upscaler, nightly, ...part };
    setFolder(next.folder); setDll(next.dll); setUpscaler(next.upscaler); setNightly(next.nightly); setError(null);
    const old = info?.installed;
    if (!info || !old || (next.upscaler !== "xess" && info.fsr_problem)) return;
    if (next.folder === old.folder && next.dll === old.dll && next.nightly === !!old.nightly) {
      if (next.upscaler === old.upscaler) return;
      const playing = Number(Router.MainRunningApp?.appid ?? 0) === info.appid;
      if (playing && live.now && next.upscaler !== "xess" && !old.fsr) {
        setUpscaler(old.upscaler);
        setError("The FSR files are not in this game yet. Close the game and choose FSR once. After that you can switch while you play.");
        return;
      }
      if (playing ? live.now : !Router.MainRunningApp && old.live && (next.upscaler === "xess" || old.fsr)) {
        switchTo(info, next.upscaler, playing);
        return;
      }
    }
    install(info, next);
  };
  const chooseVersion = (next: boolean) => {
    if (!next) { pick({ nightly: false }); return; }
    showModal(<ConfirmModal strTitle="Use a nightly of OptiScaler?" strOKButtonText="Use the nightly" onOK={() => pick({ nightly: true })}
      strDescription={'This is version 10, which is not finished and changes almost every day. The game can crash or look wrong. Your settings from this panel are kept, but others from OptiScaler\'s own menu start fresh. OptiPatcher and changes while you play only work with the normal version. "Update or repair" gets the newest nightly. You can go back here at any time.'} />);
  };
  const remove = (g: GameInfo) => work(async () => {
    const r = await optiRemove(g.appid);
    if (!r.ok || !r.result) return r.error;
    const { old, fg } = r.result;
    await changeOptions(g.appid, (o) => { const next = switchOverrides(o, old, []); return fg >= 3 ? multiplier(next, 0) : next; }, "Remove WINEDLLOVERRIDES, XESS_FG and DXVK_CONFIG from the game's launch options.");
    return null;
  });
  const usable = info && !info.anticheat && !info.clawdeck && info.folders.length > 0;

  const now = info?.installed;
  const changed = !!now && (now.upscaler !== upscaler || now.folder !== folder || now.dll !== dll || !!now.nightly !== nightly);
  return (
    <>
    <PanelSection title="OptiScaler">
      <PanelSectionRow>
        <Choice label="Game" strDefaultLabel="Choose a game" selectedOption={chosen} disabled={!!step}
          rgOptions={games.map((g) => ({ data: g.appid, label: g.shortcut ? `${g.name} (non-Steam)` : g.name }))} onChange={(o) => load(o.data)} />
      </PanelSectionRow>
      {checking && <PanelSectionRow><Field label="Checking the game" description="Large games can take a moment" /></PanelSectionRow>}
      {info?.has_xess && <PanelSectionRow><Field label="This game supports XeSS" description="OptiScaler may not be needed. Look for XeSS in the game's graphics settings first." /></PanelSectionRow>}
      {info?.anticheat && <PanelSectionRow><Field label="Not available" description="This game has anti-cheat software. OptiScaler could get you banned." /></PanelSectionRow>}
      {info?.clawdeck && <PanelSectionRow><Field label="Managed by ClawDeck" description="ClawDeck already added OptiScaler to this game. Remove it there first, or keep using it there." /></PanelSectionRow>}
      {info && !info.folders.length && <PanelSectionRow><Field label="Not available" description="No Windows version of this game was found. Force a Proton version in its compatibility settings first." /></PanelSectionRow>}
      {info && usable && <>
        <PanelSectionRow>
          <Field label="Upscalers found" description={info.upscalers.length ? undefined : "OptiScaler needs a game with DLSS, FSR 2 or newer, or XeSS. It can be hidden inside the game, so check its graphics settings."}>
            {info.upscalers.join(", ") || "None"}
          </Field>
        </PanelSectionRow>
        {info.installed && <PanelSectionRow><Field label="OptiScaler">{info.installed.version}</Field></PanelSectionRow>}
        <PanelSectionRow>
          <Choice label="Upscaler" selectedOption={upscaler} disabled={!!step}
            description={upscaler === "xess" ? undefined : info.fsr_problem ? `Not available: ${info.fsr_problem}` : "DirectX 12 games only. The first start takes longer."}
            rgOptions={Object.entries(UPSCALER_NAMES).map(([data, label]) => ({ data, label }))}
            onChange={(o) => pick({ upscaler: o.data })} />
        </PanelSectionRow>
        <PanelSectionRow>
          <Press layout="below" disabled={!!step || (upscaler !== "xess" && !!info.fsr_problem)} onClick={() => install(info)}>{!now ? "Add to this game" : changed ? "Apply changes" : "Update or repair"}</Press>
        </PanelSectionRow>
      </>}
      {step && <PanelSectionRow><Field label="Working" description={step} /></PanelSectionRow>}
      {error && <PanelSectionRow><Field label="Error" description={error} /></PanelSectionRow>}
    </PanelSection>
    {info?.installed && !step && <>
      {running === info.appid && <LiveControls appid={info.appid} live={live} helper={!!info.installed.live} nightly={!!info.installed.nightly} />}
      <SavedSettings key={`${info.appid}-${info.installed.version}`} appid={info.appid} live={live.now} ask={ask} nightly={!!info.installed.nightly} />
      <PanelSection><PanelSectionRow><Field description={live.now ? "Changes are saved and apply right away, unless it says that a restart is needed." : "Changes are saved right away and used the next time the game starts."} /></PanelSectionRow></PanelSection>
    </>}
    {info && usable && (
      <PanelSection title="Setup">
        <PanelSectionRow>
          <Choice label="Version" selectedOption={nightly} disabled={!!step} description={nightly ? "Not finished, can crash. For testers" : undefined}
            rgOptions={[{ data: false, label: "Normal (0.9.5)" }, { data: true, label: "Nightly (10, untested)" }]} onChange={(o) => chooseVersion(o.data)} />
        </PanelSectionRow>
        {info.folders.length > 1 && (
          <PanelSectionRow>
            <Choice label="Folder" selectedOption={folder} disabled={!!step} rgOptions={info.folders.map((f) => ({ data: f, label: f === "." ? "Main folder" : f }))}
              onChange={(o) => pick({ folder: o.data })} />
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <Choice label="Load as" description="Try another one if the game doesn't start or nothing happens" selectedOption={dll} disabled={!!step}
            rgOptions={info.dlls.map((d) => ({ data: d, label: `${d}.dll` }))} onChange={(o) => pick({ dll: o.data })} />
        </PanelSectionRow>
        {info.installed && (
          <PanelSectionRow><Press layout="below" disabled={!!step} onClick={() => remove(info)}>Remove from this game</Press></PanelSectionRow>
        )}
      </PanelSection>
    )}
    {info?.installed && !usable && (
      <PanelSection><PanelSectionRow><Press layout="below" disabled={!!step} onClick={() => remove(info)}>Remove from this game</Press></PanelSectionRow></PanelSection>
    )}
    </>
  );
}

const TABS: { id: string; label: string; icon: ReactNode }[] = [
  { id: "power", label: "Power", icon: <FaFan /> },
  { id: "screen", label: "Screen", icon: <FaTv /> },
  { id: "lights", label: "Lights", icon: <FaLightbulb /> },
  { id: "controls", label: "Controls", icon: <FaGamepad /> },
  { id: "optiscaler", label: "OptiScaler", icon: <FaTachometerAlt /> },
  { id: "system", label: "System", icon: <FaCog /> },
];
let lastTab = "power";

const TAB_WIDTH = 62, FADE = 44; // about four and a half tabs fit, so the cut one shows that there are more

function TabBar({ tab, onPick }: { tab: string; onPick: (id: string) => void }) {
  const bar = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState({ left: false, right: true });
  const look = () => {
    const el = bar.current;
    if (!el?.clientWidth) return; // the menu is closed
    const left = el.scrollLeft > 4, right = el.scrollLeft < el.scrollWidth - el.clientWidth - 4;
    setMore((m) => (m.left === left && m.right === right ? m : { left, right }));
  };
  // Not scrollIntoView: that would move the whole panel too
  const bring = (id: string, behavior: ScrollBehavior = "smooth") => {
    const el = bar.current, one = el?.querySelector<HTMLElement>(`[data-tab="${id}"]`);
    if (!el?.clientWidth || !one) return;
    el.scrollTo?.({ left: one.offsetLeft - el.offsetLeft - (el.clientWidth - one.offsetWidth) / 2, behavior });
  };
  useEffect(() => bring(tab), [tab]);
  useEffect(() => {
    const el = bar.current, Observer = (el?.ownerDocument.defaultView as any)?.ResizeObserver;
    if (!el || !Observer) return;
    const observer = new Observer(() => { bring(lastTab, "auto"); look(); }); // also when the menu opens
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const mask = `linear-gradient(to right, ${more.left ? `transparent, #000 ${FADE}px` : "#000, #000"}, ${more.right ? `#000 calc(100% - ${FADE}px), transparent` : "#000"})`;
  return (
    <div ref={bar} className="atlas-tabs" onScroll={look} style={{ overflowX: "auto", overflowY: "hidden", margin: "0 6px 12px", scrollbarWidth: "none", WebkitMaskImage: mask, maskImage: mask }}>
      <style>{".atlas-tabs::-webkit-scrollbar { display: none; }"}</style>
      <Focusable flow-children="horizontal" style={{ display: "flex", gap: 2, width: "max-content" }}>
        {TABS.map((t) => (
          <div key={t.id} data-tab={t.id} style={{ flex: "none", width: TAB_WIDTH }}>
            <DialogButton onClick={() => onPick(t.id)} onGamepadFocus={() => bring(t.id)}
              style={{ minWidth: 0, width: "100%", padding: "8px 0", display: "flex", flexDirection: "column", alignItems: "center", gap: 4,
                fontSize: 11, lineHeight: "14px", borderBottom: `3px solid ${t.id === tab ? "#1a9fff" : "transparent"}` }}>
              {t.icon}<span>{t.label}</span>
            </DialogButton>
          </div>
        ))}
      </Focusable>
    </div>
  );
}

const heldBack = (reasons: string | null) => {
  if (!reasons) return "–";
  if (reasons === "none") return "Nothing";
  const names = reasons.split(/\s+/).map((r) => (/pl\d/.test(r) ? "Power limit" : /therm|prochot|ratl/.test(r) ? "Heat" : /vr|icc/.test(r) ? "Power supply" : r));
  return [...new Set(names)].join(", ");
};

function Custom({ saved, disabled, onSaved }: { saved: { watts: number; boost: number; speed: string }; disabled: boolean; onSaved: () => void }) {
  const [value, setValue] = useState(saved);
  const timer = useRef<number>();
  const change = (part: Partial<typeof value>) => {
    const next = { ...value, ...part };
    // P2 follows P1 while they are equal, and is never lower.
    if (part.watts !== undefined && (value.boost === value.watts || next.boost < part.watts)) next.boost = part.watts;
    setValue(next);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => { fail("Power limit", await setCustom(next.watts, next.boost, next.speed)); onSaved(); }, 400);
  };
  return (
    <>
      <PanelSectionRow>
        <SliderField label={`P1: ${value.watts} W`} description="Steady limit" value={value.watts} min={8} max={40} step={1} disabled={disabled} onChange={(watts) => change({ watts })} />
      </PanelSectionRow>
      <PanelSectionRow>
        <SliderField label={`P2: ${value.boost} W`} description={value.boost === value.watts ? "Short bursts. Same as P1, so power stays at the limit." : "Short bursts. Power can go above P1 for a while."}
          value={value.boost} min={value.watts} max={65} step={1} disabled={disabled} onChange={(boost) => change({ boost })} />
      </PanelSectionRow>
      <PanelSectionRow>
        <Steps label="Processor speed" selectedOption={value.speed} rgOptions={SPEEDS} disabled={disabled} onChange={(o) => change({ speed: o.data })} />
      </PanelSectionRow>
    </>
  );
}

function Points({ curve }: { curve: Curve }) {
  const [points, setPoints] = useState(curve.points);
  const timer = useRef<number>();
  const save = (next: number[]) => {
    setPoints(next);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => fail("Fan curve", await setCurve(next)), 500);
  };
  // The curve never falls: a point takes the ones after it up with it, and the ones before it down.
  const change = (at: number, value: number) => save(points.map((p, i) => (i < at ? Math.min(p, value) : i > at ? Math.max(p, value) : value)));
  return (
    <>
      {curve.temps.map((t, i) => (
        <PanelSectionRow key={t}>
          <SliderField label={`${i ? "At" : "Up to"} ${t} °C: ${points[i]} %`} value={points[i]} min={curve.least[i]} max={100} step={1} onChange={(v) => change(i, v)} />
        </PanelSectionRow>
      ))}
      <PanelSectionRow>
        <Press layout="below" description="At 95 °C the fans always run at full speed, whatever you choose." onClick={() => save(curve.start)}>Reset the curve</Press>
      </PanelSectionRow>
    </>
  );
}

function Fans({ saved, curve, mode, disabled, refresh }: { saved: string; curve?: Curve; mode?: string | null; disabled: boolean; refresh: () => Promise<void> }) {
  const [value, setValue] = useState(saved);
  const timer = useRef<number>();
  const waiting = useRef(false);
  useEffect(() => { if (!waiting.current) setValue(saved); }, [saved]);  // the plugin turns a curve off that does not work
  const change = (fans: string) => {
    setValue(fans);
    waiting.current = true;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      const use = async () => { const done = await setFans(fans); fail("Fans", done); waiting.current = false; if (!done.ok) setValue(saved); await refresh(); };
      const back = () => { waiting.current = false; setValue(saved); };
      if (fans !== "curve" || saved === "curve") use();
      else showModal(<ConfirmModal strTitle="Your own curve (experimental)" strOKButtonText="Use my curve" onOK={use} onCancel={back}
        strDescription="Linux has no driver for these fans, so the plugin loads a small one of its own. It is new and has only been tried on one Atlas 8 with Bazzite, not yet on SteamOS. If the device freezes, hold the power button to restart it: the curve is then off. If the plugin stops, the fans go back to automatic within 10 seconds." />);
    }, 700);
  };
  const choices = curve && (!curve.missing || saved === "curve") ? [...FANS, OWN] : FANS;
  const about = value === "auto" ? "Quiet in every mode, except Turbo: that uses Balance, the fastest" : value === "curve" ? "Experimental. The fans follow the temperature the way you choose" : "Used in every mode, whichever you choose";
  const now = !mode ? "Choose a power mode first" : curve?.now ? `${curve.now.temp} °C, fans at ${curve.now.percent} %${curve.now.slowing ? ", slowing down" : ""}` : "Starting";
  return (
    <Accordion id="fans" label={`Fans: ${choices.find((f) => f.data === value)?.label ?? value}`}>
      <PanelSectionRow>
        <Steps label="All modes" description={about} selectedOption={value} rgOptions={choices} disabled={disabled} onChange={(o) => change(o.data)} />
      </PanelSectionRow>
      {curve?.problem && <PanelSectionRow><Field label="The curve is not running" description={curve.problem} /></PanelSectionRow>}
      {curve?.missing && <PanelSectionRow><Field label="No own curve here" description={curve.missing} /></PanelSectionRow>}
      {curve && value === "curve" && saved === "curve" && <>
        {!curve.problem && <PanelSectionRow><Field label="Now">{now}</Field></PanelSectionRow>}
        {!!curve.still && <PanelSectionRow><Field label={`Fan ${curve.still} is not turning`} focusable description={`It should turn, but reports almost no speed. Fan ${3 - curve.still} now runs faster to help. If this keeps happening, the fan may be broken: choose a lower power limit and ask Acer about the warranty.`} /></PanelSectionRow>}
        <Points curve={curve} />
      </>}
    </Accordion>
  );
}

function Content() {
  useMenuOpen();
  const [tab, setTab] = useState(lastTab);
  const [state, setState] = useState<State | null>(null);
  const [removed, setRemoved] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [resets, setResets] = useState(0);
  const alive = useRef(true);
  const visible = useQuickAccessVisible();
  shown = visible;
  useEffect(() => { if (visible) refresh(); }, [visible]);

  const refresh = async () => {
    if (!shown) return;
    try {
      const s = await getState();
      if (alive.current) setState(s);
    } catch (e) {
      problem("panel", e);
    }
  };

  useEffect(() => {
    alive.current = true;
    refresh();
    const id = window.setInterval(refresh, 2000);
    return () => { alive.current = false; window.clearInterval(id); };
  }, []);

  if (!state) return <PanelSection title="Loading" spinner />;
  if (!state.supported)
    return <PanelSection><PanelSectionRow>This plugin only supports the Acer Predator Atlas 8 (PA08-I51).</PanelSectionRow></PanelSection>;

  const pickTab = (id: string) => { lastTab = id; setTab(id); };
  const move = (by: number) => pickTab(TABS[(TABS.findIndex((t) => t.id === tab) + by + TABS.length) % TABS.length].id);
  const save = (part: Partial<State>) => setState((s) => (s ? { ...s, ...part } : s));
  const choose = async (mode: string) => {
    fail("Power mode", await setMode(mode));
    await refresh();
  };
  const mode = state.mode;
  // Sliders keep their own values while they are moved, so they start anew when other settings count
  const whose = `${state.profile?.on ? state.profile.game : 0} ${resets}`;
  const modes = MODES.map((m) => (m.data === "turbo" && state.charging ? { ...m, label: "Turbo (40 W, charging)" } : m));

  return (
    <Focusable onButtonDown={(e) => {
      if (e.detail.button === GamepadButton.BUMPER_LEFT) move(-1);
      if (e.detail.button === GamepadButton.BUMPER_RIGHT) move(1);
    }}>
      <TabBar tab={tab} onPick={pickTab} />
      {state.profile && <GameSettings profile={state.profile} refresh={refresh} onReset={() => setResets((n) => n + 1)} />}
      <Fragment key={whose}>
      {tab === "power" && <>
      <PanelSection title="Power mode">
        <PanelSectionRow>
          <Steps rest label="Mode" description={state.away?.now ? "Ultra quiet now, in the main menu. This mode is for your games." : state.dock?.docked && state.dock.mode ? `Docked now, with ${MODES.find((m) => m.data === state.dock?.mode)?.label}. This mode is for handheld.` : undefined} selectedOption={state.mode} rgOptions={modes} disabled={!!state.error || !!state.follow} onChange={(o) => choose(o.data)} />
        </PanelSectionRow>
        {mode === "custom" && state.custom && <Custom saved={state.custom} disabled={!!state.error || !!state.follow} onSaved={refresh} />}
        {state.fan && <Fans saved={state.fan} curve={state.curve} mode={state.mode} refresh={refresh} disabled={!!state.error || !!state.follow} />}
        <PanelSectionRow>
          <ToggleField label="Keep this mode" description={state.profile?.on && state.profile.own.includes("power") ? "Your normal mode, after a restart. This game always uses its own." : "Use it again after a restart"} checked={!!state.keep}
            disabled={!!state.error || !!state.follow} onChange={async (v) => { await setKeep(v); await refresh(); }} />
        </PanelSectionRow>
        {state.follow && (
          <PanelSectionRow>
            <Press layout="below" description="An earlier script (atlas-ec-follow) is changing the mode. Turn it off to choose the mode here."
              onClick={async () => { await stopFollow(); await refresh(); }}>Turn off old script</Press>
          </PanelSectionRow>
        )}
        {(state.steam_tdp || removed) && (
          <PanelSectionRow>
            <Press layout="below" disabled={removing || !state.steam_tdp}
              description={state.steam_tdp ? "Steam's slider changes the same power limit. Remove it so only this plugin does." : "Restart the Atlas to finish."}
              onClick={async () => {
                setRemoving(true);
                try {
                  const r = await removeSteamTdp();
                  fail("Steam TDP", r);
                  await refresh();
                  if (alive.current && r.ok) setRemoved(true);
                } finally { if (alive.current) setRemoving(false); }
              }}>{state.steam_tdp ? "Remove Steam's TDP slider" : "Steam's TDP slider removed"}</Press>
          </PanelSectionRow>
        )}
        {state.cpu_boost && (
          <PanelSectionRow>
            <Steps rest label="CPU boost" selectedOption={state.cpu_boost.choice} rgOptions={CPU_BOOSTS} onChange={async (o) => { fail("CPU boost", await setCpuBoost(o.data)); await refresh(); }}
              description={state.cpu_boost.error ? `Not working: ${state.cpu_boost.error}` : CPU_BOOST_TEXT[state.cpu_boost.choice]} />
          </PanelSectionRow>
        )}
        {state.gpu_min && (
          <PanelSectionRow>
            <Steps rest label="Lowest graphics clock" selectedOption={state.gpu_min.choice} rgOptions={GPU_CLOCKS} onChange={async (o) => { fail("Graphics clock", await setGpuMin(o.data)); await refresh(); }}
              description={state.gpu_min.error ? `Not working: ${state.gpu_min.error}`
                : state.gpu_min.choice ? "The graphics don't go below this while they work. The power limit and the heat protection still come first."
                : "The driver decides. If the frame rate of a game dips every few seconds, try 2000 MHz with the game's own settings."} />
          </PanelSectionRow>
        )}
        {state.error && <PanelSectionRow><Field label="Controller error" description={state.error} /></PanelSectionRow>}
      </PanelSection>
      {state.away && <MainMenu away={state.away} mode={state.mode} refresh={refresh} />}
      {state.charge != null && <Battery limit={state.charge} />}
      <Downloads on={!!state.screen_off} refresh={refresh} />
      <PanelSection>
        <Accordion id="status" label="Status">
          <PanelSectionRow><Field label="Fan 1">{show(state.fans?.[0], "RPM")}</Field></PanelSectionRow>
          <PanelSectionRow><Field label="Fan 2">{show(state.fans?.[1], "RPM")}</Field></PanelSectionRow>
          <PanelSectionRow><Field label="CPU">{show(state.temp, "°C")}</Field></PanelSectionRow>
          <PanelSectionRow><Field label="Power use now">{show(state.watts, "W")}</Field></PanelSectionRow>
          <PanelSectionRow><Field label="Power limit (P1 / P2)">{`${state.limit ?? "–"} / ${state.boost ?? "–"} W`}</Field></PanelSectionRow>
          {state.gpu && <>
            <PanelSectionRow><Field label="Graphics load">{show(state.gpu.busy, "%")}</Field></PanelSectionRow>
            <PanelSectionRow><Field label="Graphics clock">{`${state.gpu.clock ?? "–"} of ${state.gpu.top ?? "–"} MHz`}</Field></PanelSectionRow>
            <PanelSectionRow><Field label="Held back by">{heldBack(state.gpu.held)}</Field></PanelSectionRow>
          </>}
          <PanelSectionRow>
            <ToggleField label="Watts in the overlay" description="Shows CPU and GPU power in Steam's performance overlay, from level 2" checked={!!state.overlay}
              onChange={async (v) => { const r = await setOverlay(v); fail("Overlay", r); if (r.note) toaster.toast({ title: "Atlas Control", body: r.note }); await refresh(); }} />
          </PanelSectionRow>
        </Accordion>
      </PanelSection>
      <SystemCheck />
      </>}
      {tab === "screen" && <>
        {state.dock && <Docked dock={state.dock} mode={state.mode} refresh={refresh} />}
        {state.picture && <Picture state={state.picture} Press={Press} Steps={Steps} fail={fail} />}
        <PanelSection title="Refresh rate">
          <Vrr dock={state.dock_vrr} refresh={refresh} fail={fail}
            confirm={(title, text, yes) => showModal(<ConfirmModal strTitle={title} strDescription={text} strOKButtonText="Try it" onOK={yes} />)} />
          {state.vrr && <Range vrr={state.vrr} refresh={refresh} />}
        </PanelSection>
      </>}
      {tab === "lights" && state.lights && <Lighting saved={state.lights} problem={state.lights_problem} onSave={(lights) => save({ lights })} />}
      {tab === "controls" && <>{state.pad && <BuiltIn pad={state.pad} refresh={refresh} />}<Buttons /><Vibration saved={state.rumble ?? 50} savedSoft={state.soft ?? 0} onSave={(rumble, soft) => save({ rumble, soft })} /></>}
      {tab === "optiscaler" && <>
        <OtherGames />
        <PanelSection title="Library">
          <PanelSectionRow>
            <ToggleField label="XeSS badge" description="In your library, on a game's page and in Steam's search, for games known to support XeSS. The list is updated once a week with data from PCGamingWiki. It is not complete." checked={!!state.badge}
              onChange={async (v) => { fail("XeSS badge", await setBadge(v)); refreshBadge(); await refresh(); }} />
          </PanelSectionRow>
          <PanelSectionRow><CollectionSwitch fail={fail} /></PanelSectionRow>
        </PanelSection>
      </>}
      {tab === "system" && <>
        <Updates Press={Press} fail={fail} />
        {state.wake && (
          <PanelSection title="Sleep">
            <PanelSectionRow>
              <ToggleField label="Wake with Bluetooth controller" checked={state.wake.on} disabled={!!state.wake.error && !state.wake.on}
                description={state.wake.error ? `Not possible now: ${state.wake.error}.` : "Turn on a paired controller to wake the Atlas. Bluetooth controllers are turned off when it goes to sleep, or they would wake it right away."}
                onChange={async (v) => { fail("Wake with controller", await setWake(v)); await refresh(); }} />
            </PanelSectionRow>
            {state.quiet_sleep && QUIET_SLEEP.map(({ name, label, text }) => {
              const { on, missing, problem } = state.quiet_sleep![name];
              return (
                <PanelSectionRow key={name}>
                  <ToggleField label={label} checked={on} disabled={!!missing && !on} description={missing ? `Not in use: ${missing}.` : problem ? `Not working: ${problem}` : text}
                    onChange={async (v) => { fail(label, await setQuietSleep(name, v)); await refresh(); }} />
                </PanelSectionRow>
              );
            })}
            {state.clock && <>
              <PanelSectionRow>
                <ToggleField label="Correct the clock after sleep" checked={state.clock.on} disabled={!!state.clock.error}
                  description={state.clock.error ? `Not needed: ${state.clock.error}.`
                    : `After sleep the clock can be an hour ahead. Linux then slows it down for hours, and the sound crackles. This sets it right at once, as soon as there is internet.${state.clock.problem ? ` Did not work: ${state.clock.problem}.` : state.clock.fixed ? ` Last corrected by ${minutes(state.clock.fixed / 60)}.` : ""}`}
                  onChange={async (v) => { fail("Clock after sleep", await setClock(v)); await refresh(); }} />
              </PanelSectionRow>
              {state.hibernate && <Hibernate state={state.hibernate} refresh={refresh} />}
              <PanelSectionRow><Field label="Last sleep" description={sleepText(state.clock.sleep)} focusable /></PanelSectionRow>
            </>}
          </PanelSection>
        )}
        <XessPanel />
        <Feedback Press={Press} />
      </>}
      </Fragment>
    </Focusable>
  );
}

const minutes = (value: number) => (value < 1 ? "under 1 min" : value < 90 ? `${Math.round(value)} min` : `${(value / 60).toFixed(1)} h`);

function Hibernate({ state, refresh }: { state: HibernateState; refresh: () => Promise<void> }) {
  const change = async (minutes: number) => { fail("Hibernate", await setHibernate(minutes)); await refresh(); };
  const choose = (minutes: number) => {
    if (!minutes || state.minutes) { change(minutes); return; }
    showModal(<ConfirmModal strTitle="Hibernate after sleep?" strOKButtonText="Turn on" onOK={() => change(minutes)}
      strDescription={`${minutes === AT_ONCE ? "The power button and Steam's sleep then hibernate instead. " : ""}The Atlas then saves its memory to the SSD and switches off completely, so it uses no battery. Press the power button to go on where you were, which takes about half a minute. A Bluetooth controller can't wake it then. This needs a file of ${state.size} GB on the SSD, which is deleted when you turn it off. While it is hibernated, don't start Windows and don't change its drives: that can damage your files. New: save your game first.`} />);
  };
  const text = state.missing && !state.minutes ? `Not possible: ${state.missing}.` : state.busy ? (state.minutes ? "Getting ready. This can take a minute." : "Deleting the file.")
    : state.problem ? `Not in use: ${state.problem}` : state.minutes === AT_ONCE ? `${state.failed ? `${state.failed} ` : ""}Instead of sleeping, the Atlas saves its memory and switches off, also with the charger. This takes longer with a big game open: wait, and don't press the power button again until it is off, or it only sleeps. With a TV or a monitor connected it only sleeps too. Press the power button to go on.`
      : state.minutes ? "After this time asleep, the Atlas saves its memory and switches off. Not with the charger, a TV or a monitor connected. Press the power button to go on." : "Sleeps first, and later switches off without losing your game. Saves battery on long breaks.";
  return <>
    <PanelSectionRow>
      <Steps rest label="Hibernate after sleep" selectedOption={state.minutes} rgOptions={HIBERNATE} disabled={state.busy || (!!state.missing && !state.minutes)} onChange={(o) => choose(o.data)} description={text} />
    </PanelSectionRow>
    {state.minutes > 0 && state.ready && !state.busy && <PanelSectionRow>
      <Press layout="below" description="Saves the memory and switches off at once, also with the charger" onClick={async () => { fail("Hibernate", await hibernateNow()); }}>Hibernate now</Press>
    </PanelSectionRow>}
  </>;
}

function sleepText(last: LastSleep | null) {
  if (!last) return "Not known yet: it is measured the next time the Atlas sleeps.";
  if (last.slept === false) return `The Atlas could not go to sleep, so everything kept running${last.blame ? ` (${last.blame})` : ""}.`;
  const length = last.minutes === null ? "" : ` for ${minutes(last.minutes)}`;
  const parts = last.direct ? [`Saved to the SSD and switched off${length}`] : [last.minutes === null ? "Length not known yet: that needs internet for the right time" : `Slept ${minutes(last.minutes)}`];
  if (last.deep !== null && !last.direct) parts.push(`${minutes(last.deep)} of it in deep sleep`);
  if (last.hibernated && !last.direct) parts.push("then saved to the SSD and switched off");
  if (last.used !== null) parts.push(last.plugged ? "charger was connected" : `battery used: ${Math.max(0, last.used).toFixed(1)} %`);
  const light = !last.hibernated && last.minutes !== null && last.deep !== null && last.minutes >= 10 && last.deep < last.minutes / 2;
  return `${parts.join(", ")}.${light ? " That is little deep sleep, which uses more battery." : ""}`;
}

/** A handheld with a power gauge on its screen. */
// The same shapes as images/logo.svg
const AtlasIcon = () => (
  <svg viewBox="32 36 192 192" width="1.25em" height="1.25em" fill="currentColor">
    <path d="M42 228H86V84L42 128Z" />
    <path d="M106 228H150V36L106 80Z" />
    <path d="M170 228H214V120L170 164Z" />
  </svg>
);

export default definePlugin(() => {
  const onUpdate = addEventListener<[string]>("xess_update", (tag) =>
    toaster.toast({ title: "XeSS XMX driver", body: `Version ${tag} is available` }));
  const stopWatching = watchDownloads();
  const removeBadge = addBadge();
  const stopCollection = watchCollection();
  const stopUpdates = watchUpdates();
  const stopFilter = watchColourFilter();
  const stopVrr = watchVrr();
  return {
    name: "Atlas Control",
    titleView: <div className={staticClasses.Title} style={{ display: "flex", alignItems: "center", gap: 8 }}><AtlasIcon />Atlas Control</div>,
    alwaysRender: true, // otherwise a menu on top of the panel makes Decky build it again from the start
    content: <Content />,
    icon: <AtlasIcon />,
    onDismount() { removeEventListener("xess_update", onUpdate); stopWatching(); removeBadge(); stopCollection(); stopUpdates(); stopFilter(); stopVrr(); },
  };
});
