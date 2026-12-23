import { ToggleField, useQuickAccessVisible } from "@decky/ui";
import { addEventListener, callable, removeEventListener } from "@decky/api";
import { useEffect, useState } from "react";
import { problem } from "./log";

type Result = { ok: boolean; error: string | null };
/** A collection we made, and the games we put in it. There can be one for every Steam account on the device. */
type Ours = { id: string; games: number[] };
const load = callable<[], { ours: Ours[]; games: number[] }>("xess_collection");
const save = callable<[string, number[] | null], Result>("save_xess_collection");

const TITLE = "XeSS";
const WAIT = 5000;
let ours: Ours[] = [];
let games: number[] = [];
let queue: Promise<unknown> = Promise.resolve();
/** One change at a time. */
const next = <T,>(job: () => Promise<T>): Promise<T> => {
  const result = queue.then(job);
  queue = result.catch(() => undefined);
  return result;
};

const steam = () => (window as any).collectionStore;
/** Found by its id, never by its name: somebody can have an "XeSS" collection of their own. */
function current() {
  for (const mine of ours) {
    const collection = steam()?.GetCollection?.(mine.id);
    if (collection?.id === mine.id && collection.bIsDeletable) return { mine, collection };
  }
  return null;
}
/** The games on the list that are in this library, as Steam describes them. */
const owned = (): any[] => {
  const known = new Set(games);
  return (steam()?.allGamesCollection?.allApps ?? []).filter((app: any) => known.has(app.appid));
};
const fetchList = async () => { ({ ours, games } = await load()); };
const keep = async (id: string, list: number[] | null) => {
  const result = await save(id, list);
  if (!result?.ok) throw new Error(result?.error ?? "could not save");
  ours = ours.filter((o) => o.id !== id);
  if (list) ours.push({ id, games: list });
};
const until = async (ready: () => boolean) => {
  for (const end = Date.now() + WAIT; !ready(); await new Promise((r) => window.setTimeout(r, 100))) if (Date.now() > end) return false;
  return true;
};

async function create() {
  const store = steam();
  if (!store?.NewUnsavedCollection || !store.GetUserCollectionsByName || !store.GetCollection) throw new Error("this version of Steam is not supported");
  await fetchList();
  if (current()) return;
  // Steam deletes collections with the same name when it saves a new one.
  if (store.GetUserCollectionsByName(TITLE).length) throw new Error(`you already have a collection called ${TITLE}. Rename it first`);
  const apps = owned();
  if (!apps.length) throw new Error("no games from the XeSS list in your library");
  const collection = store.NewUnsavedCollection(TITLE, undefined, apps);
  const id = collection?.id;
  if (typeof id !== "string" || !id || store.GetCollection(id)) throw new Error("this version of Steam is not supported");
  await keep(id, apps.map((app) => app.appid)); // first, so it can always be found again
  try {
    await collection.Save();
    if (!(await until(() => !!current()))) throw new Error("Steam did not save the collection");
  } catch (e) {
    if (!current()) await keep(id, null);
    throw e;
  }
}

async function remove() {
  const found = current();
  if (!found) return;
  await found.collection.AsDeletableCollection().Delete();
  if (!(await until(() => !current()))) throw new Error("Steam did not remove the collection");
  await keep(found.mine.id, null);
}

/** New games go in once, so a game that somebody takes out stays out. Games that leave the list go only if we added them. */
async function update() {
  const found = current();
  if (!found || !games.length) return;
  const { mine, collection } = found;
  const known = new Set(games), done = new Set(mine.games);
  const fresh = owned().filter((app) => !done.has(app.appid));
  const wrong = mine.games.filter((appid) => !known.has(appid));
  if (!fresh.length && !wrong.length) return;
  const add = fresh.filter((app) => !collection.apps.has(app.appid));
  const drop = wrong.filter((appid) => collection.apps.has(appid)).map((appid) => ({ appid }));
  await keep(mine.id, [...mine.games.filter((appid) => known.has(appid)), ...fresh.map((app) => app.appid)]);
  if (add.length) collection.AsDragDropCollection().AddApps(add);
  if (drop.length) collection.AsDragDropCollection().RemoveApps(drop);
}

export function watchCollection() {
  const report = (e: unknown) => problem("XeSS collection", e);
  const refresh = () => { next(async () => { await fetchList(); await update(); }).catch(report); };
  refresh();
  const changed = addEventListener("xess_games", refresh);
  const timer = window.setInterval(() => { if (ours.length) next(update).catch(report); }, 60000); // Steam's library can load late, and grows
  return () => { window.clearInterval(timer); removeEventListener("xess_games", changed); };
}

export function CollectionSwitch({ fail }: { fail: (title: string, result: Result) => void }) {
  const [on, setOn] = useState(!!current());
  const [busy, setBusy] = useState(false);
  const visible = useQuickAccessVisible();
  useEffect(() => { next(fetchList).catch(() => undefined).then(() => setOn(!!current())); }, []);
  useEffect(() => { // it can also be deleted in Steam
    if (!visible || busy) return;
    const look = () => setOn(!!current());
    look();
    const id = window.setInterval(look, 2000);
    return () => window.clearInterval(id);
  }, [visible, busy]);
  return (
    <ToggleField label="XeSS collection" checked={on} disabled={busy}
      description="A collection with the XeSS games in your library. It is saved to your Steam account, so your other computers show it too. Turning this off deletes the collection, not the games."
      onChange={async (v) => {
        setBusy(true);
        try { await next(v ? create : remove); } catch (e) { fail("XeSS collection", { ok: false, error: e instanceof Error ? e.message : String(e) }); }
        setOn(!!current());
        setBusy(false);
      }} />
  );
}
