import { Router, appDetailsHeaderClasses, findClassModule } from "@decky/ui";
import { addEventListener, callable, removeEventListener, routerHook } from "@decky/api";
import { Component, ReactNode, useEffect, useRef, useState } from "react";
import { problem } from "./log";
import { createPortal } from "react-dom";

const NAME = "AtlasControlXessBadge";
const hasXess = callable<[number], boolean>("xess_badge");
const getGames = callable<[], number[]>("xess_games");
const open = new Set<() => void>();
let games = new Set<number>(); // empty while the badges are off
const loadGames = async () => { try { games = new Set(await getGames()); } catch (e) { problem("no XeSS list", e); } };
/** After the setting or the list changed. */
export const refreshBadge = () => { loadGames(); open.forEach((look) => look()); };

const STYLE = { position: "absolute", pointerEvents: "none", background: "rgba(14, 20, 27, 0.8)", borderLeft: "3px solid #1a9fff", borderRadius: 4, color: "#fff", fontWeight: 700 } as const;
const MARK = "atlas-control-xess";

/** The game on a cover. Only a component's own instance is always up to date; what React keeps on the elements can be old. */
function appOn(box: Element): number {
  let left = 12; // the picture comes first
  for (const element of Array.from(box.querySelectorAll("*"))) {
    if (element.classList.contains(MARK)) continue;
    if (!left--) break;
    const key = Object.keys(element).find((k) => k.startsWith("__reactFiber$"));
    for (let node = key && (element as any)[key]; node && node.stateNode !== box; node = node.return) {
      const appid = node.stateNode?.props?.app?.appid;
      if (typeof appid === "number") return appid;
    }
  }
  return 0;
}

let boxes: Record<string, string> | undefined;

/** Steam reuses covers for other games while scrolling, so each one is compared with what it shows now. */
function markCovers(page: Document) {
  boxes ??= findClassModule((m) => m.LibraryItemBox) as typeof boxes;
  if (!boxes?.LibraryItemBox) return;
  for (const box of Array.from(page.getElementsByClassName(boxes.LibraryItemBox))) {
    const small = [boxes.InLibraryManager, boxes.InDownloads].some((name) => name && box.classList.contains(name));
    const wanted = !small && games.size > 0 && games.has(appOn(box));
    mark(page, box, wanted);
  }
}

function mark(page: Document, box: Element, wanted: boolean) {
  const old = box.querySelector(`:scope > .${MARK}`);
  if (old && !wanted) old.remove();
  if (!old && wanted) {
    const label = page.createElement("div");
    label.className = MARK;
    label.textContent = "XeSS";
    Object.assign(label.style, STYLE, { top: "6px", left: "6px", zIndex: "3", padding: "1px 6px", fontSize: "11px", lineHeight: "16px", borderRadius: "3px" });
    box.append(label);
  }
}

/** The game that a search result is about: one of your own, or one from the store. 0 for DLC, friends, tags and bundles. */
function resultOf(picture: Element): number {
  const key = Object.keys(picture).find((k) => k.startsWith("__reactFiber$"));
  let node = key && (picture as any)[key];
  for (let i = 0; node && i < 40; i++, node = node.return) {
    const item = node.memoizedProps?.item; // a result never becomes another one, so this can't be old
    if (!item) continue;
    if (typeof item.GetAppID === "function") return item.GetStoreItemType?.() === 0 && item.GetAppType?.() !== 4 ? item.GetAppID() : 0;
    return typeof item.appid === "number" ? item.appid : 0;
  }
  return 0;
}

/** The names of Steam's styles change with every version, but the roles for screen readers stay. */
function markResults(page: Document) {
  for (const box of Array.from(page.querySelectorAll('[role="grid"] [role="row"] [role="link"]'))) {
    const picture = box.querySelector("img");
    mark(page, box, !!picture && games.size > 0 && games.has(resultOf(picture)));
  }
}

function clearCovers(page?: Document) {
  page?.querySelectorAll(`.${MARK}`).forEach((mark) => mark.remove());
}

/** Whatever goes wrong in the badge must never take Steam's page down. */
class Safe extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  componentDidCatch(e: unknown) { problem("no XeSS badge", e); }
  render() { return this.state.broken ? null : this.props.children; }
}

/** The game that a picture belongs to. Steam only keeps that in React, not in the page itself. */
function gameOf(picture: Element) {
  const key = Object.keys(picture).find((k) => k.startsWith("__reactFiber$"));
  let node = key && (picture as any)[key];
  for (let i = 0; node && i < 12; i++, node = node.return) {
    const props = node.stateNode?.props; // of a class component: always current, unlike memoizedProps found this way
    const appid = props?.appid ?? props?.overview?.appid;
    if (typeof appid === "number") return appid;
  }
  return 0;
}

/** A small label on a game's picture, for games that bring XeSS themselves. */
function Label({ picture, appid }: { picture: Element; appid: number }) {
  const [shown, setShown] = useState(false);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    let latest = 0;
    const look = () => {
      const mine = ++latest;
      hasXess(appid).catch(() => false).then((yes) => {
        if (mine !== latest) return;
        setShown(yes);
        if (yes && !games.has(appid)) games = new Set(games).add(appid); // just found on this device
      });
    };
    open.add(look);
    look();
    return () => { latest = -1; open.delete(look); };
  }, []);

  // The picture fills the screen while a game starts: stay out of it.
  useEffect(() => {
    const names = Object.entries(appDetailsHeaderClasses).filter(([n]) => n.startsWith("Fullscreen") && n !== "FullscreenExitDone").map(([, c]) => c);
    const look = () => setStarting(names.some((name) => picture.classList.contains(name)));
    const observer = new MutationObserver(look);
    observer.observe(picture, { attributes: true, attributeFilter: ["class"] });
    look();
    return () => observer.disconnect();
  }, []);

  if (!shown || starting) return null;
  return (
    <div style={{ ...STYLE, top: 84, right: 24, zIndex: 1, padding: "4px 12px", fontSize: 16, lineHeight: "22px", letterSpacing: 0.5 }}>XeSS</div>
  );
}

/** Steam has no official place for this, so it looks for the picture on the page and adds to it, without changing Steam's own parts. */
function Finder() {
  const here = useRef<HTMLSpanElement>(null);
  const [found, setFound] = useState<{ picture: Element; appid: number } | null>(null);
  useEffect(() => {
    let page: Document | undefined, covers = true, results = true;
    const look = () => {
      page = (Router as any)?.WindowStore?.GamepadUIMainWindowInstance?.BrowserWindow?.document ?? here.current?.ownerDocument;
      const name = appDetailsHeaderClasses?.TopCapsule;
      const picture = page && name ? page.getElementsByClassName(name)[0] : undefined;
      const appid = picture?.parentElement ? gameOf(picture) : 0;
      setFound((old) => (!picture || !appid ? null : old?.picture === picture && old.appid === appid ? old : { picture, appid }));
      try { if (page && covers) markCovers(page); } catch (e) { covers = false; problem("no XeSS badges in the library", e); }
      try { if (page && results) markResults(page); } catch (e) { results = false; problem("no XeSS badges in the search", e); }
    };
    const id = window.setInterval(look, 500);
    look();
    return () => { window.clearInterval(id); clearCovers(page); };
  }, []);
  return (
    <>
      <span ref={here} style={{ display: "none" }} />
      {found && createPortal(<Safe><Label picture={found.picture} appid={found.appid} /></Safe>, found.picture.parentElement!, `${found.appid}`)}
    </>
  );
}

export function addBadge() {
  loadGames();
  const changed = addEventListener("xess_games", refreshBadge);
  routerHook.addGlobalComponent(NAME, () => <Safe><Finder /></Safe>);
  return () => { removeEventListener("xess_games", changed); routerHook.removeGlobalComponent(NAME); };
}
