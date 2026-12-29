// The page: choose a profile, select keys, colour them. Changes go to the keyboard at once,
// saving happens only on request.
"use strict";

const UNIT = 52;
const FILTER = { vendorId: 0x342d, productId: 0xe485, usagePage: 0xff60, usage: 0x61 };
const LABELS = {
    esc: "Esc", caret: "^", ss: "ß", acute: "´", backspace: "⌫", home: "Pos1", del: "Entf", end: "Ende",
    knob: "◉", tab: "Tab", ue: "Ü", plus: "+", pageup: "Bild↑", caps: "Feststell", oe: "Ö", ae: "Ä",
    hash: "#", enter: "⏎", pagedown: "Bild↓", lshift: "⇧", less: "<", comma: ",", period: ".",
    minus: "-", rshift: "⇧", up: "↑", lctrl: "Strg", lwin: "Win", lalt: "Alt", space: "",
    altgr: "AltGr", fn: "Fn", left: "←", down: "↓", right: "→",
};
const ALL = LAYOUT.filter((key) => key.led !== null).map((key) => key.led);

const element = (id) => document.getElementById(id);
const profileButtons = [...document.querySelectorAll(".profile")];

let device = null;    // the HIDDevice
let keyboard = null;  // link.Keyboard on top of it
let profile = 0;
let colors = [];      // 82 × [r, g, b] of the shown profile
let selected = new Set();
let unsaved = false;
let busy = false;

function say(text, isError = false) {
    element("status").textContent = text;
    element("status").classList.toggle("error", isError);
}

function connected() {
    say(`Verbunden mit ${device.productName}.` + (unsaved ? " Änderungen noch nicht gespeichert." : ""));
}

function render() {
    for (const key of LAYOUT) {
        if (key.led === null) continue;
        const button = element(`led-${key.led}`);
        const color = colors[key.led];
        button.disabled = !keyboard;
        button.classList.toggle("selected", selected.has(key.led));
        if (!color) continue;
        const [r, g, b] = color;
        button.style.background = `rgb(${r}, ${g}, ${b})`;
        button.style.color = 0.299 * r + 0.587 * g + 0.114 * b > 140 ? "#000" : "#fff";
    }
    for (const button of profileButtons) {
        button.disabled = !keyboard || busy;
        button.classList.toggle("active", keyboard !== null && Number(button.dataset.profile) === profile);
    }
    element("paint").disabled = !keyboard || busy || selected.size === 0;
    element("paint-all").disabled = !keyboard || busy;
    element("save").disabled = !keyboard || busy;
    element("revert").disabled = !keyboard || busy;
}

// one thing at a time; what goes wrong is shown in the page
async function run(action) {
    if (busy) return;
    busy = true;
    render();
    try {
        await action();
        if (keyboard) connected();
    } catch (error) {
        // a sandboxed preview (an editor's or a chat's file viewer) is refused USB altogether
        say(error.name === "SecurityError"
            ? "Diese Ansicht darf nicht an USB-Geräte. Öffne editor/index.html direkt in Chrome, nicht in einer Vorschau."
            : error.message, true);
    } finally {
        busy = false;
        render();
    }
}

async function showProfile(number, target = keyboard) {
    await target.show(number);
    colors = await target.profileRead(number);
    profile = number;
}

async function open(candidate) {
    if (!candidate.opened) await candidate.open();
    const opened = new link.Keyboard(candidate);
    const info = await opened.info();
    if (info.version !== 1) throw new Error("Die Firmware spricht ein anderes Protokoll.");
    say("Lade Farben …");
    await showProfile(info.active === null ? 0 : info.active, opened);
    // only now: painting without the colours would write the wrong keys
    device = candidate;
    keyboard = opened;
}

// with the cable in and the dongle plugged, only the one the switch points to answers
async function openFirst(devices) {
    let failure = new Error("Keine Tastatur gewählt.");
    for (const candidate of devices) {
        try {
            await open(candidate);
            return;
        } catch (error) {
            failure = error;
        }
    }
    throw failure;
}

function paint(leds) {
    const hex = element("color").value;
    const rgb = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
    return run(async () => {
        for (const led of leds) colors[led] = rgb;
        unsaved = true;
        render();
        await keyboard.profileWrite(profile, colors, leds);
    });
}

function build() {
    const board = element("keyboard");
    for (const key of LAYOUT) {
        const button = document.createElement("button");
        button.className = "key";
        button.textContent = LABELS[key.name] ?? key.name.toUpperCase();
        button.disabled = true;
        Object.assign(button.style, {
            left: `${key.x * UNIT}px`, top: `${key.y * UNIT}px`,
            width: `${key.w * UNIT - 4}px`, height: `${key.h * UNIT - 4}px`,
        });
        if (key.led !== null) {
            button.id = `led-${key.led}`;
            button.addEventListener("click", (event) => {
                if (!event.shiftKey) selected = new Set([key.led]);
                else if (!selected.delete(key.led)) selected.add(key.led);
                render();
                event.stopPropagation();
            });
        }
        board.append(button);
    }
    board.style.width = `${Math.max(...LAYOUT.map((key) => key.x + key.w)) * UNIT}px`;
    board.style.height = `${Math.max(...LAYOUT.map((key) => key.y + key.h)) * UNIT}px`;
    board.addEventListener("click", () => {
        selected.clear();
        render();
    });
}

element("connect").addEventListener("click", () => run(async () => {
    await openFirst(await navigator.hid.requestDevice({ filters: [FILTER] }));
}));
for (const button of profileButtons) {
    button.addEventListener("click", () => run(() => showProfile(Number(button.dataset.profile))));
}
element("paint").addEventListener("click", () => paint([...selected]));
element("paint-all").addEventListener("click", () => paint(ALL));
element("save").addEventListener("click", () => run(async () => {
    await keyboard.save();
    unsaved = false;
}));
element("revert").addEventListener("click", () => run(async () => {
    await keyboard.revert();
    colors = await keyboard.profileRead(profile);
    unsaved = false;
}));

build();
if (!navigator.hid) {
    say("Dieser Browser kann kein WebHID. Bitte Chrome oder Chromium nehmen.", true);
    element("connect").disabled = true;
} else {
    navigator.hid.addEventListener("disconnect", (event) => {
        if (event.device !== device) return;
        device = keyboard = null;
        say("Verbindung getrennt.", true);
        render();
    });
    // already allowed in this browser: connect without asking again
    navigator.hid.getDevices().then((devices) => {
        const ours = devices.filter((d) => d.vendorId === FILTER.vendorId && d.productId === FILTER.productId &&
            d.collections.some((c) => c.usagePage === FILTER.usagePage));
        if (ours.length) run(() => openFirst(ours));
    });
}
