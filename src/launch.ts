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

const INTEL = "dxgi.customVendorId = 8086";
const CONFIG = /DXVK_CONFIG=(?:"([^"]*)"|'([^']*)'|(\S*))/;

/** 3x and 4x frame generation. Intel's library only allows more than 2x when the XeSS XMX driver is told so with
 * XESS_FG, and it only asks on an Intel GPU, which Proton can hide from games with XeSS. Old versions of the library
 * crash when they see one, but OptiScaler gives the game its own newer one instead. */
export function multiplier(options: string, times: number): string {
  let out = options.replace(/(^|\s)XESS_FG=\S*\s*/g, "$1");
  const match = out.match(CONFIG);
  const parts = (match ? match[1] ?? match[2] ?? match[3] ?? "" : "").split(";").map((p) => p.trim()).filter(Boolean);
  const others = parts.filter((p) => p.replace(/\s/g, "") !== INTEL.replace(/\s/g, ""));
  const wanted = times >= 3 && !others.some((p) => /customVendorId/i.test(p)) ? [...others, INTEL] : others;
  if (wanted.join() !== parts.join()) {
    const text = wanted.length ? `DXVK_CONFIG="${wanted.join("; ")}"` : "";
    if (!match) out = `${text} ${out.includes("%command%") ? out : `%command% ${out}`}`;
    else out = out.replace(text ? CONFIG : new RegExp(CONFIG.source + "\\s*"), () => text);
  }
  if (times >= 3) return `XESS_FG=${times} ${out.includes("%command%") ? out : `%command% ${out}`}`.trim();
  return out === options ? options : out.trim().replace(/^%command%$/, "");
}
