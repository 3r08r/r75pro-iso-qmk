// The page itself, run against a minimal stand-in for the browser and a keyboard that answers
// like the firmware.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class Element {
    constructor(id = "") {
        this.id = id;
        this.dataset = {};
        this.style = {};
        this.disabled = false;
        this.value = "#ff8800";
        this.textContent = "";
        this.listeners = {};
        const classes = new Set();
        this.classList = { toggle: (name, on) => (on ? classes.add(name) : classes.delete(name)) };
    }
    addEventListener(type, fn) { this.listeners[type] = fn; }
    click(shiftKey = false) { if (!this.disabled) this.listeners.click({ shiftKey, stopPropagation() {} }); }
}

// three profiles; `silent` names a command byte that gets no reply
function fakeDevice(silent = () => false) {
    const store = [0, 1, 2].map((p) => Array.from({ length: 82 }, () => [p, 0, 0]));
    let listener = () => {};
    return {
        store, saves: 0, opened: true, productName: "R75 Pro ISO", vendorId: 0x342d, productId: 0xe485,
        collections: [{ usagePage: 0xff60 }],
        addEventListener: (type, fn) => (listener = fn),
        async sendReport(id, data) {
            const r = Uint8Array.from(data);
            if (silent(r)) return;
            if (r[0] === 9) this.saves++;
            if (r[0] === 8 && r[2] === 0x40) r.set([1, 82, 3, 1, 0], 3);
            if (r[0] === 8 && r[2] === 0x41) for (let i = 0; i < r[5]; i++) r.set(store[r[3]][r[4] + i], 6 + 3 * i);
            if (r[0] === 7 && r[2] === 0x41) {
                for (let i = 0; i < r[5]; i++) store[r[3]][r[4] + i] = Array.from(r.slice(6 + 3 * i, 9 + 3 * i));
            }
            setImmediate(() => listener({ data: new DataView(r.buffer) }));
        },
    };
}

async function page(device, requestDevice = async () => [device]) {
    const elements = {};
    const element = (id) => (elements[id] ??= new Element(id));
    const profiles = [0, 1, 2].map((n) => Object.assign(new Element(), { dataset: { profile: String(n) } }));
    const context = vm.createContext({
        // short timeouts, but long enough that a reply (setImmediate) always comes first
        module: undefined, setTimeout: (fn) => setTimeout(fn, 5), clearTimeout,
        document: {
            getElementById: (id) => element(id),
            querySelectorAll: () => profiles,
            createElement: () => new Element(),
        },
        navigator: { hid: { getDevices: async () => [], requestDevice, addEventListener() {} } },
    });
    element("keyboard").append = (button) => { if (button.id) elements[button.id] = button; };
    context.window = context;
    for (const file of ["layout.js", "protocol.js", "device.js", "editor.js"]) {
        vm.runInContext(fs.readFileSync(path.join(__dirname, "../../editor", file), "utf8"), context, { filename: file });
    }
    const settle = () => new Promise((resolve) => setTimeout(resolve, 200));
    element("connect").click();
    await settle();
    return { element, profiles, settle };
}

test("connecting shows the active profile and painting writes the selected keys", async () => {
    const device = fakeDevice();
    const { element, settle } = await page(device);
    assert.strictEqual(element("led-22").style.background, "rgb(1, 0, 0)");
    element("led-22").click();
    element("led-48").click(true);
    element("paint").click();
    await settle();
    assert.deepStrictEqual(device.store[1][22], [255, 136, 0]);
    assert.deepStrictEqual(device.store[1][48], [255, 136, 0]);
    assert.deepStrictEqual(device.store[1][23], [1, 0, 0]);
});

test("without the colours nothing can be painted", async () => {
    const { element } = await page(fakeDevice((packet) => packet[0] === 8 && packet[2] === 0x41));
    assert.match(element("status").textContent, /antwortet nicht/);
    for (const id of ["paint-all", "save", "revert", "led-22"]) assert.strictEqual(element(id).disabled, true, id);
});

test("colours that never arrived are not shown as painted", async () => {
    let asleep = false;
    const { element, settle } = await page(fakeDevice(() => asleep));
    element("led-22").click();
    asleep = true;
    element("paint").click();
    await settle();
    assert.match(element("status").textContent, /antwortet nicht/);
    assert.strictEqual(element("led-22").style.background, "rgb(1, 0, 0)");
});

test("painting that the keyboard lost is not reported as saved", async () => {
    const device = fakeDevice();
    const { element, settle } = await page(device);
    element("led-22").click();
    element("paint").click();
    await settle();
    device.store[1][22] = [1, 0, 0]; // switched off and on: what was not saved is gone
    element("save").click();
    await settle();
    assert.match(element("status").textContent, /Nichts gespeichert/);
    assert.strictEqual(element("led-22").style.background, "rgb(1, 0, 0)");
    assert.strictEqual(device.saves, 0);
});

test("painting that arrived is saved", async () => {
    const device = fakeDevice();
    const { element, settle } = await page(device);
    element("paint-all").click();
    await settle();
    element("save").click();
    await settle();
    assert.strictEqual(device.saves, 1);
    assert.strictEqual(element("status").textContent, "Verbunden mit R75 Pro ISO.");
});

test("in a preview that may not use USB the page says what to do", async () => {
    const device = fakeDevice();
    const refusal = Object.assign(new Error("Access to the WebHID API is denied"), { name: "SecurityError" });
    const { element } = await page(device, async () => { throw refusal; });
    assert.match(element("status").textContent, /direkt in Chrome/);
});
