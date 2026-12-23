const LAST = 40;
const lines: string[] = [];

/** For the feedback report: Decky does not keep errors of the panel anywhere. */
export function note(what: string) {
  lines.push(`${new Date().toTimeString().slice(0, 8)} ${what}`.slice(0, 300));
  if (lines.length > LAST) lines.shift();
}

export function problem(what: string, e: unknown) {
  console.error(`Atlas Control: ${what}`, e);
  note(`${what}: ${e instanceof Error ? `${e.message} ${(e.stack ?? "").split("\n")[1]?.trim() ?? ""}` : String(e)}`);
}

export const noted = () => [...lines];
