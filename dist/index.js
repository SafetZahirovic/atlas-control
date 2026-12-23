const manifest = {"name":"Atlas Control"};
const API_VERSION = 3;
const internalAPIConnection = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!internalAPIConnection) {
    throw new Error('[@decky/api]: Failed to connect to the loader as as the loader API was not initialized. This is likely a bug in Decky Loader.');
}
let api;
try {
    api = internalAPIConnection.connect(API_VERSION, manifest.name);
}
catch {
    api = internalAPIConnection.connect(1, manifest.name);
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version 1. Some features may not work.`);
}
if (api._version != API_VERSION) {
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version ${api._version}. Some features may not work.`);
}
const callable = api.callable;
const addEventListener = api.addEventListener;
const removeEventListener = api.removeEventListener;
const toaster = api.toaster;
const definePlugin = (fn) => {
    return (...args) => {
        return fn(...args);
    };
};

var DefaultContext = {
  color: undefined,
  size: undefined,
  className: undefined,
  style: undefined,
  attr: undefined
};
var IconContext = SP_REACT.createContext && /*#__PURE__*/SP_REACT.createContext(DefaultContext);

var _excluded = ["attr", "size", "title"];
function _objectWithoutProperties(e, t) { if (null == e) return {}; var o, r, i = _objectWithoutPropertiesLoose(e, t); if (Object.getOwnPropertySymbols) { var n = Object.getOwnPropertySymbols(e); for (r = 0; r < n.length; r++) o = n[r], -1 === t.indexOf(o) && {}.propertyIsEnumerable.call(e, o) && (i[o] = e[o]); } return i; }
function _objectWithoutPropertiesLoose(r, e) { if (null == r) return {}; var t = {}; for (var n in r) if ({}.hasOwnProperty.call(r, n)) { if (-1 !== e.indexOf(n)) continue; t[n] = r[n]; } return t; }
function _extends() { return _extends = Object.assign ? Object.assign.bind() : function (n) { for (var e = 1; e < arguments.length; e++) { var t = arguments[e]; for (var r in t) ({}).hasOwnProperty.call(t, r) && (n[r] = t[r]); } return n; }, _extends.apply(null, arguments); }
function ownKeys(e, r) { var t = Object.keys(e); if (Object.getOwnPropertySymbols) { var o = Object.getOwnPropertySymbols(e); r && (o = o.filter(function (r) { return Object.getOwnPropertyDescriptor(e, r).enumerable; })), t.push.apply(t, o); } return t; }
function _objectSpread(e) { for (var r = 1; r < arguments.length; r++) { var t = null != arguments[r] ? arguments[r] : {}; r % 2 ? ownKeys(Object(t), true).forEach(function (r) { _defineProperty(e, r, t[r]); }) : Object.getOwnPropertyDescriptors ? Object.defineProperties(e, Object.getOwnPropertyDescriptors(t)) : ownKeys(Object(t)).forEach(function (r) { Object.defineProperty(e, r, Object.getOwnPropertyDescriptor(t, r)); }); } return e; }
function _defineProperty(e, r, t) { return (r = _toPropertyKey(r)) in e ? Object.defineProperty(e, r, { value: t, enumerable: true, configurable: true, writable: true }) : e[r] = t, e; }
function _toPropertyKey(t) { var i = _toPrimitive(t, "string"); return "symbol" == typeof i ? i : i + ""; }
function _toPrimitive(t, r) { if ("object" != typeof t || !t) return t; var e = t[Symbol.toPrimitive]; if (void 0 !== e) { var i = e.call(t, r); if ("object" != typeof i) return i; throw new TypeError("@@toPrimitive must return a primitive value."); } return ("string" === r ? String : Number)(t); }
function Tree2Element(tree) {
  return tree && tree.map((node, i) => /*#__PURE__*/SP_REACT.createElement(node.tag, _objectSpread({
    key: i
  }, node.attr), Tree2Element(node.child)));
}
function GenIcon(data) {
  return props => /*#__PURE__*/SP_REACT.createElement(IconBase, _extends({
    attr: _objectSpread({}, data.attr)
  }, props), Tree2Element(data.child));
}
function IconBase(props) {
  var elem = conf => {
    var attr = props.attr,
      size = props.size,
      title = props.title,
      svgProps = _objectWithoutProperties(props, _excluded);
    var computedSize = size || conf.size || "1em";
    var className;
    if (conf.className) className = conf.className;
    if (props.className) className = (className ? className + " " : "") + props.className;
    return /*#__PURE__*/SP_REACT.createElement("svg", _extends({
      stroke: "currentColor",
      fill: "currentColor",
      strokeWidth: "0"
    }, conf.attr, attr, svgProps, {
      className: className,
      style: _objectSpread(_objectSpread({
        color: props.color || conf.color
      }, conf.style), props.style),
      height: computedSize,
      width: computedSize,
      xmlns: "http://www.w3.org/2000/svg"
    }), title && /*#__PURE__*/SP_REACT.createElement("title", null, title), props.children);
  };
  return IconContext !== undefined ? /*#__PURE__*/SP_REACT.createElement(IconContext.Consumer, null, conf => elem(conf)) : elem(DefaultContext);
}

// THIS FILE IS AUTO GENERATED
function FaTachometerAlt (props) {
  return GenIcon({"attr":{"viewBox":"0 0 576 512"},"child":[{"tag":"path","attr":{"d":"M288 32C128.94 32 0 160.94 0 320c0 52.8 14.25 102.26 39.06 144.8 5.61 9.62 16.3 15.2 27.44 15.2h443c11.14 0 21.83-5.58 27.44-15.2C561.75 422.26 576 372.8 576 320c0-159.06-128.94-288-288-288zm0 64c14.71 0 26.58 10.13 30.32 23.65-1.11 2.26-2.64 4.23-3.45 6.67l-9.22 27.67c-5.13 3.49-10.97 6.01-17.64 6.01-17.67 0-32-14.33-32-32S270.33 96 288 96zM96 384c-17.67 0-32-14.33-32-32s14.33-32 32-32 32 14.33 32 32-14.33 32-32 32zm48-160c-17.67 0-32-14.33-32-32s14.33-32 32-32 32 14.33 32 32-14.33 32-32 32zm246.77-72.41l-61.33 184C343.13 347.33 352 364.54 352 384c0 11.72-3.38 22.55-8.88 32H232.88c-5.5-9.45-8.88-20.28-8.88-32 0-33.94 26.5-61.43 59.9-63.59l61.34-184.01c4.17-12.56 17.73-19.45 30.36-15.17 12.57 4.19 19.35 17.79 15.17 30.36zm14.66 57.2l15.52-46.55c3.47-1.29 7.13-2.23 11.05-2.23 17.67 0 32 14.33 32 32s-14.33 32-32 32c-11.38-.01-20.89-6.28-26.57-15.22zM480 384c-17.67 0-32-14.33-32-32s14.33-32 32-32 32 14.33 32 32-14.33 32-32 32z"},"child":[]}]})(props);
}function FaMicrochip (props) {
  return GenIcon({"attr":{"viewBox":"0 0 512 512"},"child":[{"tag":"path","attr":{"d":"M416 48v416c0 26.51-21.49 48-48 48H144c-26.51 0-48-21.49-48-48V48c0-26.51 21.49-48 48-48h224c26.51 0 48 21.49 48 48zm96 58v12a6 6 0 0 1-6 6h-18v6a6 6 0 0 1-6 6h-42V88h42a6 6 0 0 1 6 6v6h18a6 6 0 0 1 6 6zm0 96v12a6 6 0 0 1-6 6h-18v6a6 6 0 0 1-6 6h-42v-48h42a6 6 0 0 1 6 6v6h18a6 6 0 0 1 6 6zm0 96v12a6 6 0 0 1-6 6h-18v6a6 6 0 0 1-6 6h-42v-48h42a6 6 0 0 1 6 6v6h18a6 6 0 0 1 6 6zm0 96v12a6 6 0 0 1-6 6h-18v6a6 6 0 0 1-6 6h-42v-48h42a6 6 0 0 1 6 6v6h18a6 6 0 0 1 6 6zM30 376h42v48H30a6 6 0 0 1-6-6v-6H6a6 6 0 0 1-6-6v-12a6 6 0 0 1 6-6h18v-6a6 6 0 0 1 6-6zm0-96h42v48H30a6 6 0 0 1-6-6v-6H6a6 6 0 0 1-6-6v-12a6 6 0 0 1 6-6h18v-6a6 6 0 0 1 6-6zm0-96h42v48H30a6 6 0 0 1-6-6v-6H6a6 6 0 0 1-6-6v-12a6 6 0 0 1 6-6h18v-6a6 6 0 0 1 6-6zm0-96h42v48H30a6 6 0 0 1-6-6v-6H6a6 6 0 0 1-6-6v-12a6 6 0 0 1 6-6h18v-6a6 6 0 0 1 6-6z"},"child":[]}]})(props);
}function FaLightbulb (props) {
  return GenIcon({"attr":{"viewBox":"0 0 352 512"},"child":[{"tag":"path","attr":{"d":"M96.06 454.35c.01 6.29 1.87 12.45 5.36 17.69l17.09 25.69a31.99 31.99 0 0 0 26.64 14.28h61.71a31.99 31.99 0 0 0 26.64-14.28l17.09-25.69a31.989 31.989 0 0 0 5.36-17.69l.04-38.35H96.01l.05 38.35zM0 176c0 44.37 16.45 84.85 43.56 115.78 16.52 18.85 42.36 58.23 52.21 91.45.04.26.07.52.11.78h160.24c.04-.26.07-.51.11-.78 9.85-33.22 35.69-72.6 52.21-91.45C335.55 260.85 352 220.37 352 176 352 78.61 272.91-.3 175.45 0 73.44.31 0 82.97 0 176zm176-80c-44.11 0-80 35.89-80 80 0 8.84-7.16 16-16 16s-16-7.16-16-16c0-61.76 50.24-112 112-112 8.84 0 16 7.16 16 16s-7.16 16-16 16z"},"child":[]}]})(props);
}function FaGamepad (props) {
  return GenIcon({"attr":{"viewBox":"0 0 640 512"},"child":[{"tag":"path","attr":{"d":"M480.07 96H160a160 160 0 1 0 114.24 272h91.52A160 160 0 1 0 480.07 96zM248 268a12 12 0 0 1-12 12h-52v52a12 12 0 0 1-12 12h-24a12 12 0 0 1-12-12v-52H84a12 12 0 0 1-12-12v-24a12 12 0 0 1 12-12h52v-52a12 12 0 0 1 12-12h24a12 12 0 0 1 12 12v52h52a12 12 0 0 1 12 12zm216 76a40 40 0 1 1 40-40 40 40 0 0 1-40 40zm64-96a40 40 0 1 1 40-40 40 40 0 0 1-40 40z"},"child":[]}]})(props);
}function FaFan (props) {
  return GenIcon({"attr":{"viewBox":"0 0 512 512"},"child":[{"tag":"path","attr":{"d":"M352.57 128c-28.09 0-54.09 4.52-77.06 12.86l12.41-123.11C289 7.31 279.81-1.18 269.33.13 189.63 10.13 128 77.64 128 159.43c0 28.09 4.52 54.09 12.86 77.06L17.75 224.08C7.31 223-1.18 232.19.13 242.67c10 79.7 77.51 141.33 159.3 141.33 28.09 0 54.09-4.52 77.06-12.86l-12.41 123.11c-1.05 10.43 8.11 18.93 18.59 17.62 79.7-10 141.33-77.51 141.33-159.3 0-28.09-4.52-54.09-12.86-77.06l123.11 12.41c10.44 1.05 18.93-8.11 17.62-18.59-10-79.7-77.51-141.33-159.3-141.33zM256 288a32 32 0 1 1 32-32 32 32 0 0 1-32 32z"},"child":[]}]})(props);
}function FaChevronUp (props) {
  return GenIcon({"attr":{"viewBox":"0 0 448 512"},"child":[{"tag":"path","attr":{"d":"M240.971 130.524l194.343 194.343c9.373 9.373 9.373 24.569 0 33.941l-22.667 22.667c-9.357 9.357-24.522 9.375-33.901.04L224 227.495 69.255 381.516c-9.379 9.335-24.544 9.317-33.901-.04l-22.667-22.667c-9.373-9.373-9.373-24.569 0-33.941L207.03 130.525c9.372-9.373 24.568-9.373 33.941-.001z"},"child":[]}]})(props);
}function FaChevronDown (props) {
  return GenIcon({"attr":{"viewBox":"0 0 448 512"},"child":[{"tag":"path","attr":{"d":"M207.029 381.476L12.686 187.132c-9.373-9.373-9.373-24.569 0-33.941l22.667-22.667c9.357-9.357 24.522-9.375 33.901-.04L224 284.505l154.745-154.021c9.379-9.335 24.544-9.317 33.901.04l22.667 22.667c9.373 9.373 9.373 24.569 0 33.941L240.971 381.476c-9.373 9.372-24.569 9.372-33.942 0z"},"child":[]}]})(props);
}

// Add or remove one DLL override in Steam launch options, leaving everything else alone.
const FIND = /WINEDLLOVERRIDES=(?:"([^"]*)"|'([^']*)'|(\S*))/;
function addOverride(options, dll) {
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
function removeOverride(options, dll) {
    const match = options.match(FIND);
    if (!match)
        return options;
    const old = match[1] ?? match[2] ?? match[3] ?? "";
    const kept = old.split(";").filter((part) => part && part !== `${dll}=n,b`);
    if (kept.length === old.split(";").filter(Boolean).length)
        return options;
    const result = kept.length ? options.replace(FIND, () => `WINEDLLOVERRIDES="${kept.join(";")}"`)
        : options.replace(new RegExp(FIND.source + "\\s*"), "");
    return result.trim().replace(/^%command%$/, "");
}
/** Replace the overrides of an earlier installation with those of the new one. */
function switchOverrides(options, before, after) {
    // Without this, an error window of the FSR build can stop the game where nobody sees it.
    const quiet = "FSR4_XMX_NO_DIALOG=1 ";
    let out = options.split(quiet).join("");
    out = before.reduce((o, dll) => removeOverride(o, dll), out);
    out = after.reduce((o, dll) => addOverride(o, dll), out);
    return after.includes("cabinet") ? quiet + out : out;
}

const getState = callable("get_state");
const setMode = callable("set_mode");
const setLights = callable("set_lights");
const setRumble = callable("set_rumble");
const testRumble = callable("test_rumble");
const getButtons = callable("get_buttons");
const tryButtons = callable("try_buttons");
const finishButtons = callable("finish_buttons");
const setCharge = callable("set_charge");
const setCustom = callable("set_custom");
const setFans = callable("set_fans");
const removeSteamTdp = callable("remove_steam_tdp");
const setOverlay = callable("set_overlay");
const checkSystem = callable("check_system");
const setVrr = callable("set_vrr");
const setKeep = callable("set_keep");
const stopFollow = callable("stop_follow");
const FANS = [{ data: "auto", label: "Automatic" }, { data: "quiet", label: "Quiet" }, { data: "balance", label: "Balance" }, { data: "turbo", label: "Turbo" }];
const SPEEDS = [{ data: "low", label: "Low (slow in games)" }, { data: "balanced", label: "Balanced" }, { data: "high", label: "High" }];
const MODES = [
    { data: "ultra", label: "Ultra quiet (12 W)" }, { data: "quiet", label: "Quiet (15 W)" }, { data: "balanced", label: "Balanced (20 W)" },
    { data: "performance", label: "Performance (25 W)" }, { data: "turbo", label: "Turbo (30 W)" }, { data: "custom", label: "Custom" },
];
const show = (v, unit) => (v == null ? "–" : `${v} ${unit}`);
const getXess = callable("get_xess");
const xessAction = callable("xess_action");
const optiGames = callable("opti_games");
const optiInspect = callable("opti_inspect");
const optiInstall = callable("opti_install");
const optiRemove = callable("opti_remove");
const optiSettings = callable("opti_settings");
const optiSave = callable("opti_save");
const optiLive = callable("opti_live");
const optiSwitch = callable("opti_switch");
const pressKey = callable("press_key");
const optiStep = callable("opti_step");
const fail = (what, r) => { if (!r.ok)
    toaster.toast({ title: "Atlas Control", body: `${what}: ${r.error}` }); };
// While the menu is closed or covered, nothing needs to be read again.
let shown = true;
// Steam moves away from a button that becomes disabled, so this one only looks that way.
function Press({ disabled, onClick, children, ...rest }) {
    return (window.SP_REACT.createElement(DFL.ButtonItem, { ...rest, onClick: (e) => { if (!disabled)
            onClick?.(e); } },
        window.SP_REACT.createElement("span", { style: { opacity: disabled ? 0.4 : 1, display: "block", width: "100%" } }, children)));
}
const opened = {};
/** Details that stay out of the way until the row is pressed. */
function Accordion({ id, label, children }) {
    const [open, setOpen] = SP_REACT.useState(!!opened[id]);
    return (window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", onClick: () => { opened[id] = !open; setOpen(!open); } },
                window.SP_REACT.createElement("span", { style: { display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%" } },
                    window.SP_REACT.createElement("span", null, label),
                    open ? window.SP_REACT.createElement(FaChevronUp, null) : window.SP_REACT.createElement(FaChevronDown, null)))),
        open && children));
}
// For a few choices: a slider stays in the panel, a menu would cover it. "rest" waits until the slider stops.
function Steps({ label, description, selectedOption, rgOptions, onChange, disabled, rest }) {
    const [pick, setPick] = SP_REACT.useState(null);
    const timer = SP_REACT.useRef();
    const at = pick ?? rgOptions.findIndex((o) => o.data === selectedOption);
    const change = (i) => {
        if (!rest) {
            onChange(rgOptions[i]);
            return;
        }
        setPick(i);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(async () => { try {
            await onChange(rgOptions[i]);
        }
        finally {
            setPick(null);
        } }, 600);
    };
    return (window.SP_REACT.createElement(DFL.SliderField, { label: `${label}: ${rgOptions[at]?.label ?? "Not chosen"}`, description: description, value: Math.max(at, 0), min: 0, max: rgOptions.length - 1, step: 1, notchCount: rgOptions.length, notchTicksVisible: true, disabled: disabled, onChange: change }));
}
// Steam's own dropdown keeps a copy of the value and can go on showing an old one. This always shows what it is given.
function Choice({ label, description, selectedOption, rgOptions, onChange, disabled, strDefaultLabel }) {
    const open = (e) => DFL.showContextMenu(window.SP_REACT.createElement(DFL.Menu, { label: label }, rgOptions.map((o) => (window.SP_REACT.createElement(DFL.MenuItem, { key: String(o.data), selected: o.data === selectedOption, onClick: () => { if (o.data !== selectedOption)
            onChange(o); } }, o.label)))), e.currentTarget ?? undefined);
    return (window.SP_REACT.createElement(Press, { layout: "below", label: label, description: description, disabled: disabled, onClick: open }, rgOptions.find((o) => o.data === selectedOption)?.label ?? strDefaultLabel ?? "Choose"));
}
function hexToHsl(hex) {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
    const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min, l = (max + min) / 2;
    const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
    const h = d === 0 ? 0 : max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return { h: Math.round(h * 60), s: Math.round(s * 100), l: Math.round(l * 100) };
}
function hslToHex(text) {
    const [h, s, l] = (text.match(/[\d.]+/g) ?? []).map(Number);
    const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
    const part = (n) => {
        const k = (n + h / 30) % 12;
        return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, "0");
    };
    return `#${part(0)}${part(8)}${part(4)}`;
}
function ColorButton({ label, value, onPick }) {
    const open = () => {
        const { h, s, l } = hexToHsl(value);
        const modal = DFL.showModal(window.SP_REACT.createElement(DFL.ColorPickerModal, { title: label, defaultH: h, defaultS: s, defaultL: l, onConfirm: (text) => onPick(hslToHex(text)), closeModal: () => modal.Close() }));
    };
    return (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
        window.SP_REACT.createElement(Press, { layout: "below", onClick: open },
            window.SP_REACT.createElement("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center" } },
                label,
                window.SP_REACT.createElement("div", { style: { width: 28, height: 18, borderRadius: 4, background: value, border: "1px solid #888" } })))));
}
function Lighting({ saved, onSave }) {
    const [lights, setLocal] = SP_REACT.useState(saved);
    const latest = SP_REACT.useRef(saved);
    const timer = SP_REACT.useRef();
    const change = (part) => {
        latest.current = { ...latest.current, ...part };
        setLocal(latest.current);
        onSave(latest.current);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(async () => fail("Lighting", await setLights(latest.current)), 400);
    };
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "Lighting" },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.ToggleField, { label: "Custom lighting", description: "Off brings back the original joystick lighting", checked: lights.enabled, onChange: (enabled) => change({ enabled }) })),
        lights.enabled && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Steps, { label: "Effect", selectedOption: lights.effect, rgOptions: [{ data: "solid", label: "Solid" }, { data: "breathing", label: "Breathing" }, { data: "off", label: "Lights off" }], onChange: (o) => change({ effect: o.data }) })),
            lights.effect !== "off" && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
                window.SP_REACT.createElement(ColorButton, { label: lights.left === lights.right ? "Rings" : "Rings (now two colours)", value: lights.left, onPick: (left) => change({ left, right: left }) }),
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.SliderField, { label: "Rings brightness", value: lights.brightness, min: 0, max: 100, step: 5, showValue: true, onChange: (brightness) => change({ brightness }) })),
                window.SP_REACT.createElement(ColorButton, { label: "Back", value: lights.logo, onPick: (logo) => change({ logo }) }),
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.SliderField, { label: "Back brightness", value: lights.logo_brightness, min: 0, max: 100, step: 5, showValue: true, onChange: (logo_brightness) => change({ logo_brightness }) })),
                window.SP_REACT.createElement(Accordion, { id: "lights", label: "Each ring by itself" },
                    window.SP_REACT.createElement(ColorButton, { label: "Left ring", value: lights.left, onPick: (left) => change({ left }) }),
                    window.SP_REACT.createElement(ColorButton, { label: "Right ring", value: lights.right, onPick: (right) => change({ right }) })),
                lights.effect === "breathing" && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.SliderField, { label: "Speed", value: lights.speed, min: 0, max: 20, step: 1, showValue: true, onChange: (speed) => change({ speed }) })))))));
}
// Fine steps at the low end, where the motors are already strong.
const SOFT = ["Off", "A little", "Medium", "A lot", "Most"];
const STRENGTHS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 30, 40, 50, 60, 70, 80, 90, 100];
const nearest = (v) => STRENGTHS.reduce((best, s, i) => (Math.abs(s - v) < Math.abs(STRENGTHS[best] - v) ? i : best), 0);
// InputPlumber's names; its North and West are the X and Y buttons.
const BUTTONS = {
    Guide: "Guide (hold)", QuickAccess: "Predator button (tap)", QuickAccess2: "Predator button (hold)", Select: "View / Select", SelectHold: "View / Select (hold)", Start: "Menu / Start", StartHold: "Menu / Start (hold)",
    South: "A", East: "B", North: "X", West: "Y", LeftBumper: "LB", RightBumper: "RB", LeftStick: "Left stick press", RightStick: "Right stick press",
    RightPaddle1: "M1 (back)", LeftPaddle1: "M2 (back)", DPadUp: "D-pad up", DPadDown: "D-pad down", DPadLeft: "D-pad left", DPadRight: "D-pad right",
};
const { QuickAccess2: _1, SelectHold: _2, StartHold: _3, ...PLAIN } = BUTTONS;
const ACTIONS = {
    ...PLAIN, Guide: "Steam menu (Guide)", QuickAccess: "Quick access menu (…)", RightPaddle1: "M1", LeftPaddle1: "M2", Screenshot: "Screenshot", Keyboard: "On-screen keyboard", None: "Nothing",
};
const usual = (b) => (b === "QuickAccess2" ? "Screenshot" : b.endsWith("Hold") ? "None" : b);
let lastButton = "Guide";
function Buttons() {
    const [state, setState] = SP_REACT.useState(null);
    const [button, setButton] = SP_REACT.useState(lastButton);
    const [both, setBoth] = SP_REACT.useState(false);
    const [busy, setBusy] = SP_REACT.useState(false);
    const active = SP_REACT.useRef(true);
    const asked = SP_REACT.useRef(0);
    const read = async () => {
        const mine = ++asked.current;
        const s = await getButtons();
        if (active.current && mine === asked.current)
            setState(s);
    };
    const trying = state?.left != null;
    SP_REACT.useEffect(() => {
        active.current = true;
        read();
        return () => { active.current = false; };
    }, []);
    SP_REACT.useEffect(() => {
        if (!trying)
            return;
        const id = window.setInterval(read, 1000);
        return () => window.clearInterval(id);
    }, [trying]);
    if (!state)
        return null;
    const run = async (job) => {
        setBusy(true);
        try {
            fail("Buttons", await job());
            await read();
        }
        finally {
            if (active.current)
                setBusy(false);
        }
    };
    const now = (b) => state.map[b] ?? usual(b);
    const assign = (target) => {
        const map = { ...state.map, [button]: target };
        if (both && button in ACTIONS && target in BUTTONS && target !== button)
            map[target] = button;
        run(() => tryButtons(map));
    };
    const changed = Object.keys(BUTTONS).filter((b) => now(b) !== usual(b));
    const missing = ["Guide", "QuickAccess", "South", "East"].filter((t) => !Object.keys(BUTTONS).some((b) => now(b) === t));
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "Buttons" },
        trying && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Keep these buttons?", description: "Try them now. Without an answer they go back by themselves." },
                    state.left,
                    " s")),
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, onClick: () => run(() => finishButtons(true)) }, "Keep")),
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, onClick: () => run(() => finishButtons(false)) }, "Go back"))),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Choice, { label: "Button", selectedOption: button, rgOptions: Object.entries(BUTTONS).map(([data, label]) => ({ data, label })), onChange: (o) => { lastButton = o.data; setButton(o.data); } })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Choice, { label: "Works as", selectedOption: now(button), disabled: busy, onChange: (o) => assign(o.data), rgOptions: Object.entries(ACTIONS).map(([data, label]) => ({ data, label: data === usual(button) ? `${label} (normal)` : label })) })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.ToggleField, { label: "Swap the two", description: "Also gives the other button this one's job", checked: both && button in ACTIONS, disabled: !(button in ACTIONS), onChange: setBoth })),
        (state.map.SelectHold || state.map.StartHold) && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "About hold", description: "Hold for half a second. A short press now works when you let go, and games can't see that button being held." }))),
        changed.map((b) => window.SP_REACT.createElement(DFL.PanelSectionRow, { key: b },
            window.SP_REACT.createElement(DFL.Field, { label: BUTTONS[b] }, ACTIONS[now(b)]))),
        missing.length > 0 && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Careful", description: `No button works as: ${missing.map((t) => ACTIONS[t]).join(", ")}` })),
        changed.length > 0 && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, onClick: () => run(() => tryButtons({})) }, "All buttons back to normal")),
        state.error && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Error", description: state.error }))));
}
function Vibration({ saved, savedSoft, onSave }) {
    const [value, setValue] = SP_REACT.useState(saved);
    const [soft, setSoft] = SP_REACT.useState(savedSoft);
    const [busy, setBusy] = SP_REACT.useState(false);
    const timer = SP_REACT.useRef();
    const change = (v, s) => {
        setValue(v);
        setSoft(s);
        onSave(v, s);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(async () => fail("Vibration", await setRumble(v, s)), 300);
    };
    const test = async (real) => {
        setBusy(true);
        try {
            fail("Vibration test", await testRumble(real));
        }
        finally {
            setBusy(false);
        }
    };
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "Vibration" },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.SliderField, { label: value === 0 ? "Strength: off" : `Strength: ${value} %`, description: "Set in the controller itself. 50 % is the factory setting.", value: nearest(value), min: 0, max: STRENGTHS.length - 1, step: 1, onChange: (i) => change(STRENGTHS[i], soft) })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.SliderField, { label: `Softer: ${SOFT[soft]}`, description: "If the lowest strength is still too much, this runs the motors in short bursts.", value: soft, min: 0, max: SOFT.length - 1, step: 1, disabled: value === 0, onChange: (s) => change(value, s) })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, description: "Left, right, then both", onClick: () => test(true) }, "Test the motors")),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, description: "The same test, the way games send it", onClick: () => test(false) }, "Test as a game"))));
}
function Screen({ vrr, refresh }) {
    const [working, setWorking] = SP_REACT.useState(false);
    const busy = working || vrr.busy;
    const change = async (on) => {
        setWorking(true);
        try {
            fail("VRR range", await setVrr(on));
            await refresh();
        }
        finally {
            setWorking(false);
        }
    };
    const ask = (on) => on
        ? DFL.showModal(window.SP_REACT.createElement(DFL.ConfirmModal, { strTitle: "Wider VRR range", strOKButtonText: "Turn on", onOK: () => change(true), strDescription: "This adds startup options to Bazzite and gives Linux an edited description of your screen. It needs a restart. If the screen stays black after that, turn it off over SSH or pick the previous Bazzite entry in the boot menu." }))
        : change(false);
    const restart = vrr.on !== vrr.running;
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "Screen" },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.ToggleField, { label: "VRR from 28 Hz", checked: vrr.on, disabled: busy, onChange: ask, description: busy ? "Changing startup options. This can take a minute." : "Instead of 48 Hz. Smoother between 28 and 48 FPS." })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Range now" }, vrr.low && vrr.high ? `${vrr.low}–${vrr.high} Hz` : "–")),
        !busy && restart && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", description: "Needed before the change takes effect", onClick: () => window.SteamClient.System.RestartPC() }, "Restart now"))),
        !restart && vrr.on && vrr.low !== null && vrr.low > 28 && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Not in use", description: "Linux did not accept the wider range." }))));
}
function SystemCheck() {
    const [result, setResult] = SP_REACT.useState(null);
    const [busy, setBusy] = SP_REACT.useState(false);
    const run = async () => {
        setBusy(true);
        try {
            setResult(await checkSystem());
        }
        catch (e) {
            toaster.toast({ title: "Atlas Control", body: String(e) });
        }
        finally {
            setBusy(false);
        }
    };
    return (window.SP_REACT.createElement(DFL.PanelSection, null,
        window.SP_REACT.createElement(Accordion, { id: "check", label: "System check" },
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, description: "Shows what works on this system. Changes nothing.", onClick: run }, busy ? "Checking" : "Check this system")),
            result && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "System" }, result.system)),
            result?.checks.map((c) => window.SP_REACT.createElement(DFL.PanelSectionRow, { key: c.name },
                window.SP_REACT.createElement(DFL.Field, { label: c.name, description: c.note || undefined }, c.ok ? "Works" : "Not here"))),
            result?.file && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Report to share", description: result.file })))));
}
function Battery({ limit }) {
    const [pick, setPick] = SP_REACT.useState(null);
    const timer = SP_REACT.useRef();
    const change = (v) => {
        setPick(v);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(async () => { fail("Charge limit", await setCharge(v)); window.setTimeout(() => setPick(null), 2500); }, 700);
    };
    const value = pick ?? limit;
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "Battery" },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.SliderField, { label: "Stop charging at", description: value === 100 ? "No limit" : `Resumes below ${value - 5} %`, value: value, min: 60, max: 100, step: 5, valueSuffix: " %", showValue: true, onChange: change }))));
}
function XessPanel() {
    const [x, setX] = SP_REACT.useState(null);
    const refresh = async () => { if (!shown)
        return; try {
        setX(await getXess());
    }
    catch (e) {
        console.error("Atlas Control", e);
    } };
    SP_REACT.useEffect(() => {
        refresh();
        const id = window.setInterval(refresh, 2000);
        return () => window.clearInterval(id);
    }, []);
    if (!x)
        return null;
    const run = async (action) => {
        if (action !== "check" && DFL.Router.MainRunningApp) {
            toaster.toast({ title: "XeSS XMX", body: "Close your game first." });
            return;
        }
        if (!(await xessAction(action)))
            toaster.toast({ title: "XeSS XMX", body: "Something is already running." });
        await refresh();
    };
    const ask = (action, title, text) => DFL.showModal(window.SP_REACT.createElement(DFL.ConfirmModal, { strTitle: title, strDescription: text, onOK: () => run(action) }));
    const busy = !!x.step;
    const about = "This replaces the Intel graphics driver for your session and changes a DLL in every Proton version and game. "
        + "It is a community project and has only been tested on SteamOS by its maker. Online games with anti-cheat may object to changed files.";
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "XeSS XMX driver" },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: x.installed ? "Installed" : "Not installed", description: x.driver ?? undefined }, x.installed ? x.version ?? "unknown version" : "")),
        x.latest && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Latest version" }, x.latest)),
        busy && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Working", description: x.step })),
        x.error && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Error", description: x.error })),
        x.reboot && !busy && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", description: "Needed before the change takes effect", onClick: () => window.SteamClient.System.RestartPC() }, "Restart now"))),
        (!x.installed || x.update) && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, onClick: () => ask("install", x.installed ? `Update to ${x.latest}?` : "Install the XeSS XMX driver?", about) }, x.installed ? `Update to ${x.latest}` : "Install"))),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, onClick: () => run("check"), description: x.checked ? `Last checked ${new Date(x.checked * 1000).toLocaleString()}` : "Not checked yet" }, "Check for updates")),
        x.installed && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Press, { layout: "below", disabled: busy, onClick: () => ask("uninstall", "Remove the XeSS XMX driver?", "This brings back the normal driver and the original Proton files.") }, "Uninstall")))));
}
const steamApps = () => window.SteamClient.Apps;
/** The game's launch options, or null when Steam does not answer: then they must not be overwritten. */
const launchOptions = (appid) => new Promise((resolve) => {
    let done = false;
    let handle;
    const finish = (value) => {
        if (done)
            return;
        done = true;
        resolve(value);
        window.setTimeout(() => handle?.unregister(), 0);
    };
    window.setTimeout(() => finish(null), 5000);
    handle = steamApps().RegisterForAppDetails(appid, (d) => { if (d)
        finish(d.strLaunchOptions ?? ""); });
});
async function changeOptions(appid, change, manual) {
    const old = await launchOptions(appid);
    if (old === null) {
        DFL.showModal(window.SP_REACT.createElement(DFL.ConfirmModal, { bAlertDialog: true, strTitle: "Change the launch options yourself", strDescription: `Steam did not answer. ${manual}` }));
        return;
    }
    if (change(old) !== old)
        steamApps().SetAppLaunchOptions(appid, change(old));
}
/** OptiScaler only listens inside the game, so close Steam's menu first and then press the key. */
async function sendKey(key) {
    DFL.Router.CloseSideMenus();
    await new Promise((done) => window.setTimeout(done, 800));
    fail("OptiScaler", await pressKey(key));
}
/** Asks the helper inside the running game for its settings, every few seconds. */
function useLive(appid) {
    const [live, setLive] = SP_REACT.useState({ now: null, error: null });
    const target = SP_REACT.useRef(appid);
    target.current = appid;
    const ask = async (changes = {}) => {
        if (appid === null)
            return null;
        const r = await optiLive(appid, changes);
        if (target.current === appid)
            setLive({ now: r.result?.values ?? null, error: r.ok && r.result?.values ? null : r.error ?? r.result?.problem ?? "no answer" });
        return r.ok ? r.result?.problem ?? null : r.error;
    };
    SP_REACT.useEffect(() => {
        setLive({ now: null, error: null });
        if (appid === null)
            return;
        let stop = false;
        let timer = 0;
        const next = async () => {
            try {
                if (shown)
                    await ask();
            }
            catch (e) {
                console.error("Atlas Control", e);
            }
            if (!stop)
                timer = window.setTimeout(next, 3000);
        };
        next();
        return () => { stop = true; window.clearTimeout(timer); };
    }, [appid]);
    return { live, ask };
}
const inUse = (v) => v.upscaler === "xess" ? UPSCALER_NAMES.xess : v.upscaler === "fsr31" && v.index === 7 ? UPSCALER_NAMES.fsr
    : v.upscaler === "fsr31" && v.index === 10 ? UPSCALER_NAMES["fsr-lite"] : v.upscaler;
function LiveControls({ appid, live, helper }) {
    const [keys, setKeys] = SP_REACT.useState(null);
    SP_REACT.useEffect(() => {
        let active = true;
        setKeys(null);
        optiSettings(appid).then((r) => { if (active && r.ok && r.result)
            setKeys(r.result.keys); });
        return () => { active = false; };
    }, [appid]);
    if (!keys)
        return null;
    const button = (label, key, description) => key > 0 && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
        window.SP_REACT.createElement(Press, { layout: "below", description: description, onClick: () => sendKey(key) }, label)));
    return (window.SP_REACT.createElement(DFL.PanelSection, { title: "While you play" },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Live changes", description: !helper ? 'To change settings while you play, close the game and press "Update or repair" once.'
                    : live.error ? `Changes are used at the next start: ${live.error}` : undefined }, !helper ? "Not installed" : live.now ? "On" : live.error ? "Off" : "Connecting")),
        live.now && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.Field, { label: "Upscaler in use" }, live.now.switching ? "Changing" : inUse(live.now))),
        button("Open OptiScaler's menu", keys.menu, "For everything that is not here. Press again to close it."),
        !live.now && button("Frame generation on/off", keys.framegen, "Only if it was on when the game started"),
        !live.now && button("Show or hide FPS", keys.fps),
        button("Change FPS display", keys.fps_style)));
}
const RATIOS = [
    { data: 0, label: "Game's own setting" }, { data: 1, label: "Native (best image)" }, { data: 1.3, label: "Ultra Quality" },
    { data: 1.5, label: "Quality" }, { data: 1.7, label: "Balanced" }, { data: 2, label: "Performance" }, { data: 3, label: "Ultra Performance" },
];
// Settings that are chosen but not written yet, so a panel that opens meanwhile doesn't show the old ones.
const unsaved = new Map();
let writes = 0;
function SavedSettings({ appid, live, ask }) {
    const [s, setS] = SP_REACT.useState(unsaved.get(appid)?.value ?? null);
    const active = SP_REACT.useRef(true);
    const current = SP_REACT.useRef({ live, ask });
    current.current = { live, ask };
    const read = async () => {
        const before = writes;
        const r = await optiSettings(appid);
        if (before !== writes) {
            read();
            return;
        } // something was saved meanwhile, so this may be old
        if (active.current)
            setS(unsaved.get(appid)?.value ?? r.result);
    };
    SP_REACT.useEffect(() => {
        active.current = true;
        read();
        return () => { active.current = false; };
    }, []);
    if (!s)
        return null;
    const change = (part) => {
        const entry = { value: { ...(unsaved.get(appid)?.value ?? s), ...part }, timer: 0 };
        window.clearTimeout(unsaved.get(appid)?.timer);
        unsaved.set(appid, entry);
        setS(entry.value);
        entry.timer = window.setTimeout(async () => {
            const v = entry.value;
            let r;
            try {
                r = await optiSave(appid, v.sharpness, v.ratio, v.fps, v.fg, v.fg_source, v.hud, v.spoof);
            }
            catch (e) {
                r = { ok: false, error: String(e) };
            }
            writes++;
            fail("Settings", r);
            const game = current.current;
            if (r.ok && game.live) {
                const now = { sharp: v.sharpness, ratio: v.ratio, fps: v.fps ? 1 : 0 };
                if (game.live.ready && v.fg !== -1)
                    now.fg = v.fg;
                const problem = await game.ask(now);
                if (problem)
                    toaster.toast({ title: "Used at the next start", body: problem });
            }
            if (unsaved.get(appid) !== entry)
                return; // changed again meanwhile
            unsaved.delete(appid);
            if (!r.ok && active.current)
                read(); // show what is really stored
        }, 600);
    };
    const ratios = RATIOS.some((r) => r.data === s.ratio) ? RATIOS : [...RATIOS, { data: s.ratio, label: `Custom (${s.ratio}x)` }];
    const sources = [
        { data: "dlssg", label: "The game's DLSS frame generation" }, { data: "fsrfg", label: "The game's FSR frame generation" },
        { data: "upscaler", label: "OptiScaler's own" },
    ];
    const found = s.fg_found.includes(s.fg_source);
    return (window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
        window.SP_REACT.createElement(DFL.PanelSection, { title: "Frame generation" },
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Steps, { label: "Multiplier", selectedOption: s.fg, onChange: (o) => change({ fg: o.data }), description: live && !live.ready && s.fg > 0 ? "Restart the game to use this. It was off when the game started."
                        : s.driver && s.spoof ? 'Only 2x works while "Show an NVIDIA GPU" is on'
                            : live && s.fg > live.max + 1 ? `This game only offers up to ${live.max + 1}x right now`
                                : s.fg === -1 ? "You set this up in OptiScaler's menu. Choosing something here replaces it." : !s.driver ? "3x and 4x need the XeSS XMX driver" : undefined, rgOptions: [...(s.fg === -1 ? [{ data: -1, label: "Set in OptiScaler" }] : []), { data: 0, label: "Off" }, { data: 2, label: "2x" },
                        ...(s.driver ? [{ data: 3, label: "3x" }, { data: 4, label: "4x" }] : [])] })),
            s.fg > 0 && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Steps, { label: "Source", selectedOption: s.fg_source, rgOptions: sources, onChange: (o) => change({ fg_source: o.data }), description: (live ? "Needs a game restart. " : "") + (s.fg_source === "upscaler" ? "Works in games without frame generation, but text and menus can flicker"
                        : `${found ? "" : "Not found in this game. "}Also turn on frame generation in the game's settings`) }))),
            s.fg > 0 && s.fg_source === "upscaler" && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.ToggleField, { label: "Reduce flickering text", description: live ? "Needs a game restart. Turn off if the game crashes." : "Turn off if the game crashes", checked: s.hud, onChange: (hud) => change({ hud }) })))),
        window.SP_REACT.createElement(DFL.PanelSection, { title: "Image" },
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Steps, { label: "Render resolution", selectedOption: s.ratio, rgOptions: ratios, onChange: (o) => change({ ratio: o.data }), description: live ? "Some games only notice this after you change their own upscaling quality" : undefined })),
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.ToggleField, { label: "Own sharpness", checked: s.sharpness >= 0, onChange: (on) => change({ sharpness: on ? 30 : -1 }) })),
            s.sharpness >= 0 && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.SliderField, { label: "Sharpness", value: s.sharpness, min: 0, max: 100, step: 5, valueSuffix: " %", showValue: true, onChange: (sharpness) => change({ sharpness }) }))),
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.ToggleField, { label: "Show OptiScaler's FPS", checked: s.fps, onChange: (fps) => change({ fps }) }))),
        s.driver && (window.SP_REACT.createElement(DFL.PanelSection, { title: "Compatibility" },
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.ToggleField, { label: "Show an NVIDIA GPU", checked: s.spoof, onChange: (spoof) => change({ spoof }), description: (live ? "Needs a game restart. " : "") + (s.spoof ? "XeSS can't use the XMX cores while this is on. Turn it off for better XeSS, 3x and 4x."
                        : "Only turn this on if DLSS is missing from the game's settings. XeSS then can't use the XMX cores.") }))))));
}
let lastGame = null; // reopen the tab on the same game
const UPSCALER_NAMES = { xess: "XeSS", fsr: "FSR 4.1.2", "fsr-lite": "FSR 4.1.2 Lite" };
function OtherGames() {
    const [games, setGames] = SP_REACT.useState([]);
    const [info, setInfo] = SP_REACT.useState(null);
    const [folder, setFolder] = SP_REACT.useState("");
    const [dll, setDll] = SP_REACT.useState("dxgi");
    const [upscaler, setUpscaler] = SP_REACT.useState("xess");
    const [step, setStep] = SP_REACT.useState(null);
    const [error, setError] = SP_REACT.useState(null);
    const [chosen, setChosen] = SP_REACT.useState(lastGame);
    const [checking, setChecking] = SP_REACT.useState(false);
    const request = SP_REACT.useRef(0);
    const running = Number(DFL.Router.MainRunningApp?.appid ?? 0);
    const { live, ask } = useLive(info?.installed?.live && running === info.appid ? running : null);
    const working = SP_REACT.useRef(false);
    SP_REACT.useEffect(() => {
        optiGames().then((r) => { if (r.ok && r.result)
            setGames(r.result);
        else
            setError(r.error); });
        const playing = Number(DFL.Router.MainRunningApp?.appid ?? 0) || lastGame;
        if (playing !== null)
            load(playing);
        // Show a change that was started before the panel was closed.
        let seen = false;
        const id = window.setInterval(async () => {
            if (working.current || !shown)
                return;
            const s = await optiStep();
            if (working.current)
                return;
            if (s) {
                seen = true;
                setStep(s);
            }
            else if (seen) {
                seen = false;
                setStep(null);
                if (lastGame !== null)
                    load(lastGame);
            }
        }, 1000);
        return () => window.clearInterval(id);
    }, []);
    const load = async (appid) => {
        const mine = ++request.current;
        lastGame = appid;
        setChosen(appid);
        setError(null);
        setInfo(null);
        setChecking(true);
        const r = await optiInspect(appid);
        if (mine !== request.current)
            return; // another game was chosen meanwhile
        setChecking(false);
        setInfo(r.result);
        if (!r.ok || !r.result) {
            setError(r.error);
            return;
        }
        setFolder(r.result.installed?.folder ?? r.result.folders[0] ?? "");
        setDll(r.result.dll);
        setUpscaler(r.result.installed?.upscaler ?? "xess");
    };
    const work = async (job) => {
        if (DFL.Router.MainRunningApp) {
            setError("Not applied. Close your game, then try again.");
            return;
        }
        setError(null);
        working.current = true;
        setStep("Starting");
        const id = window.setInterval(async () => { const s = await optiStep(); if (s)
            setStep(s); }, 1000);
        let problem = null;
        try {
            problem = await job();
        }
        catch (e) {
            problem = String(e);
        }
        finally {
            window.clearInterval(id);
            working.current = false;
            setStep(null);
        }
        if (info)
            await load(info.appid);
        if (problem)
            setError(problem);
    };
    const install = (g, use = { folder, dll, upscaler }) => work(async () => {
        const r = await optiInstall(g.appid, use.folder, use.dll, use.upscaler);
        if (!r.ok || !r.result)
            return r.error;
        const { new: after, old: before } = r.result;
        await changeOptions(g.appid, (o) => switchOverrides(o, before, after), `Use these launch options: ${switchOverrides("", [], after)}`);
        toaster.toast({ title: g.name, body: `Now set to ${UPSCALER_NAMES[use.upscaler]}. Used the next time the game starts.` });
        return null;
    });
    // Once OptiScaler is in the game, a new choice is applied right away like the other settings.
    const switchTo = async (g, next, playing) => {
        working.current = true;
        const r = await optiSwitch(g.appid, next, playing).catch((e) => ({ ok: false, error: String(e) }));
        working.current = false;
        if (lastGame !== g.appid)
            return;
        if (r.ok) {
            setInfo((i) => (i?.installed && i.appid === g.appid ? { ...i, installed: { ...i.installed, upscaler: next } } : i));
            toaster.toast({ title: g.name, body: playing ? `Changing to ${UPSCALER_NAMES[next]}. The picture can freeze for a second.`
                    : `Now set to ${UPSCALER_NAMES[next]}. Used the next time the game starts.` });
        }
        else {
            setUpscaler(g.installed?.upscaler ?? "xess");
            setError(r.error);
        }
    };
    const pick = (part) => {
        const next = { folder, dll, upscaler, ...part };
        setFolder(next.folder);
        setDll(next.dll);
        setUpscaler(next.upscaler);
        setError(null);
        const old = info?.installed;
        if (!info || !old || (next.upscaler !== "xess" && info.fsr_problem))
            return;
        if (next.folder === old.folder && next.dll === old.dll) {
            if (next.upscaler === old.upscaler)
                return;
            const playing = Number(DFL.Router.MainRunningApp?.appid ?? 0) === info.appid;
            if (playing && live.now && next.upscaler !== "xess" && !old.fsr) {
                setUpscaler(old.upscaler);
                setError("The FSR files are not in this game yet. Close the game and choose FSR once. After that you can switch while you play.");
                return;
            }
            if (playing ? live.now : !DFL.Router.MainRunningApp && old.live && (next.upscaler === "xess" || old.fsr)) {
                switchTo(info, next.upscaler, playing);
                return;
            }
        }
        install(info, next);
    };
    const remove = (g) => work(async () => {
        const r = await optiRemove(g.appid);
        if (!r.ok || !r.result)
            return r.error;
        const { old } = r.result;
        await changeOptions(g.appid, (o) => switchOverrides(o, old, []), "Remove WINEDLLOVERRIDES from the game's launch options.");
        return null;
    });
    const usable = info && !info.anticheat && !info.clawdeck && info.folders.length > 0;
    const now = info?.installed;
    const changed = !!now && (now.upscaler !== upscaler || now.folder !== folder || now.dll !== dll);
    return (window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
        window.SP_REACT.createElement(DFL.PanelSection, { title: "OptiScaler" },
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Choice, { label: "Game", strDefaultLabel: "Choose a game", selectedOption: chosen, disabled: !!step, rgOptions: games.map((g) => ({ data: g.appid, label: g.name })), onChange: (o) => load(o.data) })),
            checking && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Checking the game", description: "Large games can take a moment" })),
            info?.anticheat && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Not available", description: "This game has anti-cheat software. OptiScaler could get you banned." })),
            info?.clawdeck && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Managed by ClawDeck", description: "ClawDeck already added OptiScaler to this game. Remove it there first, or keep using it there." })),
            info && !info.folders.length && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Not available", description: "No Windows version of this game was found. Force a Proton version in its compatibility settings first." })),
            info && usable && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.Field, { label: "Upscalers found", description: info.upscalers.includes("XeSS") ? "This game already has XeSS, so try its own setting first."
                            : info.upscalers.length ? undefined : "OptiScaler needs a game with DLSS, FSR 2 or newer, or XeSS. It can be hidden inside the game, so check its graphics settings." }, info.upscalers.join(", ") || "None")),
                info.installed && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.Field, { label: "OptiScaler" }, info.installed.version)),
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(Choice, { label: "Upscaler", selectedOption: upscaler, disabled: !!step, description: upscaler === "xess" ? undefined : info.fsr_problem ? `Not available: ${info.fsr_problem}` : "DirectX 12 games only. The first start takes longer.", rgOptions: Object.entries(UPSCALER_NAMES).map(([data, label]) => ({ data, label })), onChange: (o) => pick({ upscaler: o.data }) })),
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(Press, { layout: "below", disabled: !!step || (upscaler !== "xess" && !!info.fsr_problem), onClick: () => install(info) }, !now ? "Add to this game" : changed ? "Apply changes" : "Update or repair"))),
            step && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Working", description: step })),
            error && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(DFL.Field, { label: "Error", description: error }))),
        info?.installed && !step && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
            running === info.appid && window.SP_REACT.createElement(LiveControls, { appid: info.appid, live: live, helper: !!info.installed.live }),
            window.SP_REACT.createElement(SavedSettings, { key: `${info.appid}-${info.installed.version}`, appid: info.appid, live: live.now, ask: ask }),
            window.SP_REACT.createElement(DFL.PanelSection, null,
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.Field, { description: live.now ? "Changes are saved and apply right away, unless it says that a restart is needed." : "Changes are saved right away and used the next time the game starts." })))),
        info && usable && (window.SP_REACT.createElement(DFL.PanelSection, { title: "Setup" },
            info.folders.length > 1 && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Choice, { label: "Folder", selectedOption: folder, disabled: !!step, rgOptions: info.folders.map((f) => ({ data: f, label: f === "." ? "Main folder" : f })), onChange: (o) => pick({ folder: o.data }) }))),
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Choice, { label: "Load as", description: "Try another one if the game doesn't start or nothing happens", selectedOption: dll, disabled: !!step, rgOptions: info.dlls.map((d) => ({ data: d, label: `${d}.dll` })), onChange: (o) => pick({ dll: o.data }) })),
            info.installed && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Press, { layout: "below", disabled: !!step, onClick: () => remove(info) }, "Remove from this game"))))),
        info?.installed && !usable && (window.SP_REACT.createElement(DFL.PanelSection, null,
            window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                window.SP_REACT.createElement(Press, { layout: "below", disabled: !!step, onClick: () => remove(info) }, "Remove from this game"))))));
}
const TABS = [
    { id: "power", label: "Power", icon: window.SP_REACT.createElement(FaFan, null) },
    { id: "lights", label: "Lights", icon: window.SP_REACT.createElement(FaLightbulb, null) },
    { id: "controls", label: "Controls", icon: window.SP_REACT.createElement(FaGamepad, null) },
    { id: "optiscaler", label: "OptiScaler", icon: window.SP_REACT.createElement(FaTachometerAlt, null) },
    { id: "driver", label: "Driver", icon: window.SP_REACT.createElement(FaMicrochip, null) },
];
let lastTab = "power";
function TabBar({ tab, onPick }) {
    return (window.SP_REACT.createElement(DFL.Focusable, { "flow-children": "horizontal", style: { display: "flex", gap: 2, padding: "0 6px 12px" } }, TABS.map((t) => (window.SP_REACT.createElement(DFL.DialogButton, { key: t.id, onClick: () => onPick(t.id), style: { minWidth: 0, flex: 1, padding: "8px 0", display: "flex", flexDirection: "column", alignItems: "center", gap: 4,
            fontSize: 10, lineHeight: "14px", borderBottom: `3px solid ${t.id === tab ? "#1a9fff" : "transparent"}` } },
        t.icon,
        window.SP_REACT.createElement("span", null, t.label))))));
}
const heldBack = (reasons) => {
    if (!reasons)
        return "–";
    if (reasons === "none")
        return "Nothing";
    const names = reasons.split(/\s+/).map((r) => (/pl\d/.test(r) ? "Power limit" : /therm|prochot|ratl/.test(r) ? "Heat" : /vr|icc/.test(r) ? "Power supply" : r));
    return [...new Set(names)].join(", ");
};
function Custom({ saved, disabled, onSaved }) {
    const [value, setValue] = SP_REACT.useState(saved);
    const timer = SP_REACT.useRef();
    const change = (part) => {
        const next = { ...value, ...part };
        // P2 follows P1 while they are equal, and is never lower.
        if (part.watts !== undefined && (value.boost === value.watts || next.boost < part.watts))
            next.boost = part.watts;
        setValue(next);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(async () => { fail("Power limit", await setCustom(next.watts, next.boost, next.speed)); onSaved(); }, 400);
    };
    return (window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.SliderField, { label: `P1: ${value.watts} W`, description: "Steady limit", value: value.watts, min: 8, max: 40, step: 1, disabled: disabled, onChange: (watts) => change({ watts }) })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(DFL.SliderField, { label: `P2: ${value.boost} W`, description: value.boost === value.watts ? "Short bursts. Same as P1, so power stays at the limit." : "Short bursts. Power can go above P1 for a while.", value: value.boost, min: value.watts, max: 65, step: 1, disabled: disabled, onChange: (boost) => change({ boost }) })),
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Steps, { label: "Processor speed", selectedOption: value.speed, rgOptions: SPEEDS, disabled: disabled, onChange: (o) => change({ speed: o.data }) }))));
}
function Fans({ saved, disabled }) {
    const [value, setValue] = SP_REACT.useState(saved);
    const timer = SP_REACT.useRef();
    const change = (fans) => {
        setValue(fans);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(async () => fail("Fans", await setFans(fans)), 500);
    };
    return (window.SP_REACT.createElement(Accordion, { id: "fans", label: `Fans: ${FANS.find((f) => f.data === value)?.label}` },
        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
            window.SP_REACT.createElement(Steps, { label: "All modes", description: value === "auto" ? "Quiet in every mode, except Turbo" : "Used in every mode, whichever you choose", selectedOption: value, rgOptions: FANS, disabled: disabled, onChange: (o) => change(o.data) }))));
}
function Content() {
    const [tab, setTab] = SP_REACT.useState(lastTab);
    const [state, setState] = SP_REACT.useState(null);
    const [removed, setRemoved] = SP_REACT.useState(false);
    const [removing, setRemoving] = SP_REACT.useState(false);
    const alive = SP_REACT.useRef(true);
    const visible = DFL.useQuickAccessVisible();
    shown = visible;
    SP_REACT.useEffect(() => { if (visible)
        refresh(); }, [visible]);
    const refresh = async () => {
        if (!shown)
            return;
        try {
            const s = await getState();
            if (alive.current)
                setState(s);
        }
        catch (e) {
            console.error("Atlas Control", e);
        }
    };
    SP_REACT.useEffect(() => {
        alive.current = true;
        refresh();
        const id = window.setInterval(refresh, 2000);
        return () => { alive.current = false; window.clearInterval(id); };
    }, []);
    if (!state)
        return window.SP_REACT.createElement(DFL.PanelSection, { title: "Loading", spinner: true });
    if (!state.supported)
        return window.SP_REACT.createElement(DFL.PanelSection, null,
            window.SP_REACT.createElement(DFL.PanelSectionRow, null, "This plugin only supports the Acer Predator Atlas 8 (PA08-I51)."));
    const pickTab = (id) => { lastTab = id; setTab(id); };
    const move = (by) => pickTab(TABS[(TABS.findIndex((t) => t.id === tab) + by + TABS.length) % TABS.length].id);
    const save = (part) => setState((s) => (s ? { ...s, ...part } : s));
    const choose = async (mode) => {
        fail("Power mode", await setMode(mode));
        await refresh();
    };
    const mode = state.mode;
    const modes = MODES.map((m) => (m.data === "turbo" && state.charging ? { ...m, label: "Turbo (40 W, charging)" } : m));
    return (window.SP_REACT.createElement(DFL.Focusable, { onButtonDown: (e) => {
            if (e.detail.button === DFL.GamepadButton.BUMPER_LEFT)
                move(-1);
            if (e.detail.button === DFL.GamepadButton.BUMPER_RIGHT)
                move(1);
        } },
        window.SP_REACT.createElement(TabBar, { tab: tab, onPick: pickTab }),
        tab === "power" && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
            window.SP_REACT.createElement(DFL.PanelSection, { title: "Power mode" },
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(Steps, { rest: true, label: "Mode", selectedOption: state.mode, rgOptions: modes, disabled: !!state.error || !!state.follow, onChange: (o) => choose(o.data) })),
                mode === "custom" && state.custom && window.SP_REACT.createElement(Custom, { saved: state.custom, disabled: !!state.error || !!state.follow, onSaved: refresh }),
                state.fan && window.SP_REACT.createElement(Fans, { saved: state.fan, disabled: !!state.error || !!state.follow }),
                window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.ToggleField, { label: "Keep this mode", description: "Use it again after a restart", checked: !!state.keep, disabled: !!state.error || !!state.follow, onChange: async (v) => { await setKeep(v); await refresh(); } })),
                state.follow && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(Press, { layout: "below", description: "An earlier script (atlas-ec-follow) is changing the mode. Turn it off to choose the mode here.", onClick: async () => { await stopFollow(); await refresh(); } }, "Turn off old script"))),
                (state.steam_tdp || removed) && (window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(Press, { layout: "below", disabled: removing || !state.steam_tdp, description: state.steam_tdp ? "Steam's slider changes the same power limit. Remove it so only this plugin does." : "Restart the Atlas to finish.", onClick: async () => {
                            setRemoving(true);
                            try {
                                const r = await removeSteamTdp();
                                fail("Steam TDP", r);
                                await refresh();
                                if (alive.current && r.ok)
                                    setRemoved(true);
                            }
                            finally {
                                if (alive.current)
                                    setRemoving(false);
                            }
                        } }, state.steam_tdp ? "Remove Steam's TDP slider" : "Steam's TDP slider removed"))),
                state.error && window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                    window.SP_REACT.createElement(DFL.Field, { label: "Controller error", description: state.error }))),
            state.charge != null && window.SP_REACT.createElement(Battery, { limit: state.charge }),
            state.vrr && window.SP_REACT.createElement(Screen, { vrr: state.vrr, refresh: refresh }),
            window.SP_REACT.createElement(DFL.PanelSection, null,
                window.SP_REACT.createElement(Accordion, { id: "status", label: "Status" },
                    window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                        window.SP_REACT.createElement(DFL.Field, { label: "Fan 1" }, show(state.fans?.[0], "RPM"))),
                    window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                        window.SP_REACT.createElement(DFL.Field, { label: "Fan 2" }, show(state.fans?.[1], "RPM"))),
                    window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                        window.SP_REACT.createElement(DFL.Field, { label: "CPU" }, show(state.temp, "°C"))),
                    window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                        window.SP_REACT.createElement(DFL.Field, { label: "Power use now" }, show(state.watts, "W"))),
                    window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                        window.SP_REACT.createElement(DFL.Field, { label: "Power limit (P1 / P2)" }, `${state.limit ?? "–"} / ${state.boost ?? "–"} W`)),
                    state.gpu && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
                        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                            window.SP_REACT.createElement(DFL.Field, { label: "Graphics load" }, show(state.gpu.busy, "%"))),
                        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                            window.SP_REACT.createElement(DFL.Field, { label: "Graphics clock" }, `${state.gpu.clock ?? "–"} of ${state.gpu.top ?? "–"} MHz`)),
                        window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                            window.SP_REACT.createElement(DFL.Field, { label: "Held back by" }, heldBack(state.gpu.held)))),
                    window.SP_REACT.createElement(DFL.PanelSectionRow, null,
                        window.SP_REACT.createElement(DFL.ToggleField, { label: "Watts in the overlay", description: "Shows CPU and GPU power in Steam's performance overlay, from level 2", checked: !!state.overlay, onChange: async (v) => { const r = await setOverlay(v); fail("Overlay", r); if (r.note)
                                toaster.toast({ title: "Atlas Control", body: r.note }); await refresh(); } })))),
            window.SP_REACT.createElement(SystemCheck, null)),
        tab === "lights" && state.lights && window.SP_REACT.createElement(Lighting, { saved: state.lights, onSave: (lights) => save({ lights }) }),
        tab === "controls" && window.SP_REACT.createElement(window.SP_REACT.Fragment, null,
            window.SP_REACT.createElement(Buttons, null),
            window.SP_REACT.createElement(Vibration, { saved: state.rumble ?? 50, savedSoft: state.soft ?? 0, onSave: (rumble, soft) => save({ rumble, soft }) })),
        tab === "optiscaler" && window.SP_REACT.createElement(OtherGames, null),
        tab === "driver" && window.SP_REACT.createElement(XessPanel, null)));
}
/** A handheld with a power gauge on its screen. */
const AtlasIcon = () => (window.SP_REACT.createElement("svg", { viewBox: "0 0 64 64", width: "1.25em", height: "1.25em", fill: "none", stroke: "currentColor", strokeWidth: 4, strokeLinecap: "round", strokeLinejoin: "round" },
    window.SP_REACT.createElement("rect", { x: "2", y: "11", width: "60", height: "42", rx: "13" }),
    window.SP_REACT.createElement("path", { d: "M19 42a13.5 13.5 0 1 1 26 0" }),
    window.SP_REACT.createElement("path", { d: "M32 40l6.5-9" }),
    window.SP_REACT.createElement("circle", { cx: "10.5", cy: "25", r: "3", fill: "currentColor", stroke: "none" }),
    window.SP_REACT.createElement("circle", { cx: "53.5", cy: "39", r: "3", fill: "currentColor", stroke: "none" })));
var index = definePlugin(() => {
    const onUpdate = addEventListener("xess_update", (tag) => toaster.toast({ title: "XeSS XMX driver", body: `Version ${tag} is available` }));
    return {
        name: "Atlas Control",
        titleView: window.SP_REACT.createElement("div", { className: DFL.staticClasses.Title, style: { display: "flex", alignItems: "center", gap: 8 } },
            window.SP_REACT.createElement(AtlasIcon, null),
            "Atlas Control"),
        alwaysRender: true, // otherwise a menu on top of the panel makes Decky build it again from the start
        content: window.SP_REACT.createElement(Content, null),
        icon: window.SP_REACT.createElement(AtlasIcon, null),
        onDismount() { removeEventListener("xess_update", onUpdate); },
    };
});

export { index as default };
//# sourceMappingURL=index.js.map
