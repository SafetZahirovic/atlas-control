// Add or remove one DLL override in Steam launch options, leaving everything else alone.
const FIND = /WINEDLLOVERRIDES=(?:"([^"]*)"|'([^']*)'|(\S*))/;

export function addOverride(options: string, dll: string): string {
  const entry = `${dll}=n,b`;
  const cleaned = removeOverride(options, dll);
  const match = cleaned.match(FIND);
  if (match) {
    const old = match[1] ?? match[2] ?? match[3] ?? "";
    return cleaned.replace(FIND, () => `WINEDLLOVERRIDES="${old ? `${old};` : ""}${entry}"`);
  }
  const rest = cleaned.trim();
  const command = rest.includes("%command%") ? rest : `%command% ${rest}`.trim();
  return `WINEDLLOVERRIDES="${entry}" ${command}`;
}

export function removeOverride(options: string, dll: string): string {
  const match = options.match(FIND);
  if (!match) return options;
  const old = match[1] ?? match[2] ?? match[3] ?? "";
  const kept = old.split(";").filter((part) => part && part !== `${dll}=n,b`);
  if (kept.length === old.split(";").filter(Boolean).length) return options;
  const result = kept.length ? options.replace(FIND, () => `WINEDLLOVERRIDES="${kept.join(";")}"`)
    : options.replace(new RegExp(FIND.source + "\\s*"), "");
  return result.trim().replace(/^%command%$/, "");
}

/** Replace the overrides of an earlier installation with those of the new one. */
export function switchOverrides(options: string, before: string[], after: string[]): string {
  // Without this, an error window of the FSR build can stop the game where nobody sees it.
  const quiet = "FSR4_XMX_NO_DIALOG=1 ";
  let out = options.split(quiet).join("");
  out = before.reduce((o, dll) => removeOverride(o, dll), out);
  out = after.reduce((o, dll) => addOverride(o, dll), out);
  return after.includes("cabinet") ? quiet + out : out;
}
