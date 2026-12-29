// The editor builds the same packets as r75/protocol.py.
const test = require("node:test");
const assert = require("node:assert");
const protocol = require("../../editor/protocol.js");
const vectors = require("../vectors.json");

const NAMES = { info_request: "infoRequest", profile_get: "profileGet", profile_set: "profileSet",
                show: "show", revert: "revert", save: "save" };
const NOT_IN_EDITOR = ["live_keys", "live_clear", "palette", "frame"];

function padded(text) {
    const data = new Uint8Array(32);
    text.split(" ").forEach((byte, i) => (data[i] = parseInt(byte, 16)));
    return data;
}

test("vectors", () => {
    let checked = 0;
    for (const v of vectors) {
        if (NOT_IN_EDITOR.includes(v.call)) continue;
        const result = protocol[NAMES[v.call]](...v.args);
        const packets = Array.isArray(result) ? result : [result];
        assert.deepStrictEqual(packets, v.packets.map(padded), v.name);
        checked++;
    }
    assert.strictEqual(checked, 7);
});

test("a whole profile takes 11 packets", () => {
    const packets = protocol.profileSet(0, Array(82).fill([1, 2, 3]));
    assert.strictEqual(packets.length, 11);
    assert.deepStrictEqual([...packets[10].slice(3, 6)], [0, 80, 2]);
});

test("parseInfo", () => {
    assert.deepStrictEqual(protocol.parseInfo(padded("08 00 40 01 52 03 ff 01")),
        { version: 1, leds: 82, profiles: 3, active: null, snaptap: true });
});
