import { DialogButton, DropdownItem, Focusable, ModalRoot, PanelSection, PanelSectionRow, Router, TextField, showModal } from "@decky/ui";
import { callable } from "@decky/api";
import { FC, ReactNode, useEffect, useRef, useState } from "react";
import { noted, problem } from "./log";

type Result = { ok: boolean; error: string | null };
type Draft = Result & { title: string; body: string; can_send: boolean };
type State = { step: "idle" | "sending" } | { step: "code"; code: string; page: string; left: number } | { step: "sent"; number: number; url: string } | { step: "failed"; error: string };
const write = callable<[Record<string, string>, string[]], Draft>("feedback_write");
const saveFile = callable<[], Result & { file: string | null }>("feedback_save");
const send = callable<[], Result>("feedback_send");
const getState = callable<[], State>("feedback_state");
const cancel = callable<[], void>("feedback_cancel");

const list = (...names: string[]) => names.map((name) => ({ data: name, label: name }));
const KINDS = [{ data: "problem", label: "Something doesn't work" }, { data: "idea", label: "I have an idea" }];
const PARTS = list("Power and fans", "Lights", "Buttons", "Vibration", "Battery and charging", "Screen and VRR", "Download mode", "OptiScaler", "XeSS badge or collection", "XeSS XMX driver", "Overlay", "Updates", "The panel itself", "Other");
const WHEN = list("Just now", "In the last hour", "Earlier today", "Before today");
const OFTEN = list("Every time", "Sometimes", "Once");
// https://github.com/login/device
const QR = "M2 2.5h7m1 0h2m2 0h1m1 0h1m1 0h1m2 0h1m2 0h7m-29 1h1m5 0h1m1 0h3m3 0h2m1 0h4m1 0h1m5 0h1m-29 1h1m1 0h3m1 0h1m1 0h4m2 0h1m3 0h1m3 0h1m1 0h3m1 0h1m-29 1h1m1 0h3m1 0h1m1 0h5m5 0h3m1 0h1m1 0h3m1 0h1m-29 1h1m1 0h3m1 0h1m1 0h1m4 0h2m1 0h1m1 0h2m2 0h1m1 0h3m1 0h1m-29 1h1m5 0h1m2 0h1m1 0h1m1 0h1m4 0h3m1 0h1m5 0h1m-29 1h7m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h7m-21 1h2m1 0h1m3 0h3m1 0h1m-19 1h2m1 0h1m1 0h2m2 0h2m1 0h3m1 0h1m1 0h2m1 0h1m1 0h5m-29 1h4m3 0h1m3 0h2m1 0h3m3 0h3m3 0h1m1 0h1m-29 1h3m2 0h2m1 0h1m1 0h1m3 0h1m3 0h1m1 0h1m2 0h1m1 0h4m-29 1h1m1 0h1m1 0h2m1 0h1m1 0h1m3 0h2m1 0h2m1 0h4m2 0h1m1 0h1m-27 1h3m2 0h1m3 0h1m1 0h3m1 0h2m2 0h1m1 0h2m-24 1h1m1 0h2m1 0h1m2 0h1m3 0h1m1 0h1m3 0h1m1 0h4m3 0h2m-26 1h1m1 0h4m2 0h3m2 0h1m1 0h1m4 0h1m2 0h3m-28 1h1m5 0h1m1 0h4m3 0h3m1 0h1m2 0h1m4 0h1m-28 1h1m2 0h3m1 0h2m2 0h2m1 0h3m2 0h3m2 0h1m1 0h1m-26 1h4m4 0h2m1 0h3m1 0h1m2 0h3m3 0h3m-29 1h1m1 0h5m1 0h1m1 0h3m3 0h1m4 0h1m1 0h1m1 0h1m1 0h2m-28 1h1m3 0h1m3 0h3m1 0h1m1 0h1m1 0h2m1 0h1m1 0h1m1 0h1m3 0h1m-29 1h1m2 0h1m2 0h2m2 0h1m1 0h1m1 0h1m1 0h2m1 0h6m2 0h1m-20 1h3m2 0h2m1 0h2m1 0h2m3 0h1m2 0h2m-29 1h7m1 0h1m1 0h1m5 0h5m1 0h1m1 0h1m1 0h3m-29 1h1m5 0h1m2 0h1m2 0h1m1 0h1m1 0h3m1 0h1m3 0h1m3 0h1m-29 1h1m1 0h3m1 0h1m1 0h3m1 0h2m1 0h3m2 0h6m2 0h1m-29 1h1m1 0h3m1 0h1m4 0h1m2 0h2m1 0h1m2 0h2m2 0h1m1 0h1m-27 1h1m1 0h3m1 0h1m1 0h6m3 0h3m3 0h2m1 0h1m1 0h1m-29 1h1m5 0h1m1 0h3m1 0h1m1 0h4m1 0h2m1 0h2m3 0h1m-28 1h7m2 0h2m1 0h2m2 0h3m1 0h1m3 0h1m2 0h2";

const lines = (text: string, size: number) => {
  const all = text.split("\n"), out: string[] = [];
  for (let i = 0; i < all.length; i += size) out.push(all.slice(i, i + size).join("\n"));
  return out;
};

const Row = ({ children }: { children: ReactNode }) => <Focusable flow-children="row" style={{ display: "flex", gap: 10, marginTop: 14 }}>{children}</Focusable>;
const Text = ({ children }: { children: ReactNode }) => <div style={{ margin: "8px 0", lineHeight: 1.4 }}>{children}</div>;

function Form({ closeModal }: { closeModal?: () => void }) {
  const [answers, setAnswers] = useState<Record<string, string>>({ kind: "problem", part: "", what: "", expected: "", when: "Just now", often: "Every time" });
  const [draft, setDraft] = useState<Draft | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [file, setFile] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);
  useEffect(() => () => { alive.current = false; cancel().catch(() => undefined); }, []);

  const step = state?.step;
  useEffect(() => {
    if (step !== "code" && step !== "sending") return;
    const id = window.setInterval(async () => { try { const now = await getState(); if (alive.current) setState(now); } catch (e) { problem("feedback", e); } }, 1000);
    return () => window.clearInterval(id);
  }, [step]);

  const run = async (job: () => Promise<Result>) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await job();
      if (alive.current && !result.ok) setError(result.error ?? "that did not work");
    } catch (e) { problem("feedback", e); if (alive.current) setError(String(e)); }
    if (alive.current) setBusy(false);
  };
  const set = (key: string) => (value: string) => setAnswers((old) => ({ ...old, [key]: value }));
  const review = () => run(async () => {
    if (!answers.part) return { ok: false, error: "Choose what it is about" };
    const game = Router.MainRunningApp as any;
    const result = await write({ ...answers, game: game ? `${game.display_name} (${game.appid})` : "none open" }, noted());
    if (alive.current && result.ok) { setDraft(result); setFile(null); }
    return result;
  });
  const start = () => run(async () => {
    const result = await send();
    if (result.ok) { const now = await getState(); if (alive.current) setState(now); }
    return result;
  });
  const save = () => run(async () => { const result = await saveFile(); if (alive.current) setFile(result.file); return result; });
  const back = () => { cancel().catch(() => undefined); setState(null); setError(null); };

  const wrong = error && <Text><span style={{ color: "#ff8a8a" }}>{error}</span></Text>;
  const saved = file && <Text>Saved as {file}. You can attach it to an issue at github.com/SafetZahirovic/atlas-control</Text>;
  const pick = (label: string, key: string, options: { data: string; label: string }[]) =>
    <DropdownItem label={label} rgOptions={options} selectedOption={answers[key] || undefined} strDefaultLabel="Choose" onChange={(o: { data: string }) => set(key)(o.data)} />;
  const field = (label: string, key: string) =>
    <TextField label={label} value={answers[key]} onChange={(e: any) => set(key)(e.target.value)} />;

  if (state?.step === "sent") return (
    <>
      <Text><b>Thank you! It is issue #{state.number}.</b></Text>
      <Text>{state.url}</Text>
      <Text>GitHub tells you when there is an answer. The plugin has already forgotten your sign-in.</Text>
      <Row><DialogButton onClick={() => closeModal?.()}>Close</DialogButton></Row>
    </>
  );
  if (state?.step === "failed") return (
    <>
      <Text>It was not sent: {state.error}</Text>
      {wrong}{saved}
      <Row><DialogButton onClick={start}>Try again</DialogButton><DialogButton onClick={save}>Save as a file</DialogButton><DialogButton onClick={back}>Back</DialogButton></Row>
    </>
  );
  if (state?.step === "sending") return <Text>Sending…</Text>;
  if (state?.step === "code") return (
    <>
      <div style={{ display: "flex", gap: 24, alignItems: "center" }}>
        <svg viewBox="0 0 33 33" width="170" height="170" style={{ background: "#fff", borderRadius: 6, flexShrink: 0 }} shapeRendering="crispEdges"><path d={QR} stroke="#000" /></svg>
        <div>
          <Text>1. Scan this with your phone, or open {state.page.replace("https://", "")}</Text>
          <Text>2. Sign in to GitHub and enter this code:</Text>
          <div style={{ fontSize: 34, fontWeight: 700, letterSpacing: 3 }}>{state.code}</div>
          <Text>Then it is sent by itself. The code works for {Math.ceil(state.left / 60)} more min.</Text>
        </div>
      </div>
      <Row><DialogButton onClick={back}>Cancel</DialogButton></Row>
    </>
  );
  if (draft) return (
    <>
      <Text>This is everything that will be sent. <b>Everybody can read it on GitHub</b>, under your account's name.</Text>
      <Text><b>{draft.title}</b></Text>
      <div style={{ maxHeight: "42vh", overflowY: "auto", background: "rgba(0,0,0,.3)", borderRadius: 4, padding: 8 }}>
        {lines(draft.body, 10).map((part, i) => (
          <Focusable key={i} onActivate={() => undefined}><pre style={{ margin: 0, fontSize: 11, lineHeight: 1.35, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{part}</pre></Focusable>
        ))}
      </div>
      {!draft.can_send && <Text>Sending is not set up in this version. Save it as a file instead.</Text>}
      {wrong}{saved}
      <Row>
        {draft.can_send && <DialogButton onClick={start}>{busy ? "Working…" : "Send to GitHub"}</DialogButton>}
        <DialogButton onClick={save}>Save as a file</DialogButton>
        <DialogButton onClick={() => { setDraft(null); setError(null); }}>Change</DialogButton>
      </Row>
    </>
  );
  const about = answers.kind === "problem";
  return (
    <>
      {pick("What is it?", "kind", KINDS)}
      {pick("About", "part", PARTS)}
      {field(about ? "What happened?" : "What is your idea?", "what")}
      {about && <>
        {field("What did you expect?", "expected")}
        {pick("When did it happen?", "when", WHEN)}
        {pick("How often?", "often", OFTEN)}
        <Text>Your settings, the system check and the latest logs are added. You see everything before it is sent.</Text>
      </>}
      {wrong}
      <Row><DialogButton onClick={review}>{busy ? "Collecting…" : "Next"}</DialogButton><DialogButton onClick={() => closeModal?.()}>Cancel</DialogButton></Row>
    </>
  );
}

function Window({ closeModal }: { closeModal?: () => void }) {
  return (
    <ModalRoot closeModal={closeModal} onCancel={closeModal} bDisableBackgroundDismiss>
      <div style={{ fontSize: 22, fontWeight: 700, marginBottom: 8 }}>Atlas Control feedback</div>
      <Form closeModal={closeModal} />
    </ModalRoot>
  );
}

export const Feedback = ({ Press }: { Press: FC<any> }) => (
  <PanelSection title="Feedback">
    <PanelSectionRow>
      <Press layout="below" description="Report a problem or share an idea. If something doesn't work, do this before you restart." onClick={() => showModal(<Window />)}>Send feedback</Press>
    </PanelSectionRow>
  </PanelSection>
);
