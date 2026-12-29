// Talking over a link that loses, delays and repeats packets.
const test = require("node:test");
const assert = require("node:assert");
const protocol = require("../../editor/protocol.js");
const { Keyboard, NotResponding, Rejected } = require("../../editor/device.js");

// answers(packet, sendNumber) -> replies for that send; default: echo
class FakeHid {
    constructor(answers = (packet) => [packet]) {
        this.answers = answers;
        this.sent = [];
        this.log = [];
        this.listeners = [];
    }
    addEventListener(type, listener) { this.listeners.push(listener); }
    async sendReport(id, data) {
        assert.strictEqual(id, 0);
        const packet = Uint8Array.from(data);
        this.sent.push(packet);
        this.log.push("send");
        const replies = this.answers(packet, this.sent.length);
        setImmediate(() => replies.forEach((reply) => {
            this.log.push("reply");
            this.listeners.forEach((listener) => listener({ data: new DataView(Uint8Array.from(reply).buffer) }));
        }));
    }
}

const keyboard = (hid) => new Keyboard(hid, { timeout: 30 });

test("a lost packet is sent again", async () => {
    const hid = new FakeHid((packet, n) => (n === 1 ? [] : [packet]));
    await keyboard(hid).save();
    assert.strictEqual(hid.sent.length, 2);
});

test("a reply to another command is ignored", async () => {
    const hid = new FakeHid((packet) => [protocol.show(1), packet]);
    await keyboard(hid).show(2);
    assert.strictEqual(hid.sent.length, 1);
});

test("a silent keyboard is given up after four tries", async () => {
    const hid = new FakeHid(() => []);
    await assert.rejects(keyboard(hid).save(), NotResponding);
    assert.strictEqual(hid.sent.length, 4);
});

test("a refused command", async () => {
    const hid = new FakeHid((packet) => [[0xff, ...packet.slice(1)]]);
    await assert.rejects(keyboard(hid).show(1), Rejected);
});

test("commands wait for each other", async () => {
    const hid = new FakeHid();
    const k = keyboard(hid);
    await Promise.all([k.show(0), k.show(1)]);
    assert.deepStrictEqual(hid.log, ["send", "reply", "send", "reply"]);
});

test("a failed command does not block the next one", async () => {
    const hid = new FakeHid((packet) => (packet[0] === 0x09 ? [] : [packet]));
    const k = keyboard(hid);
    const failed = assert.rejects(k.save(), NotResponding);
    await k.show(1);
    await failed;
});

test("reading a profile puts 82 colours together", async () => {
    const hid = new FakeHid((packet) => {
        const reply = Uint8Array.from(packet);
        const [start, count] = [packet[4], packet[5]];
        for (let i = 0; i < count; i++) reply[6 + 3 * i] = start + i;
        return [protocol.profileGet(2, start, count), reply];  // first: the other profile's late reply
    });
    const colors = await keyboard(hid).profileRead(0);
    assert.strictEqual(colors.length, 82);
    assert.deepStrictEqual(colors[81], [81, 0, 0]);
});

test("only the packets with changed keys are written", async () => {
    const hid = new FakeHid();
    const colors = Array(82).fill([9, 9, 9]);
    await keyboard(hid).profileWrite(1, colors, [0, 3, 81]);
    assert.deepStrictEqual(hid.sent, [protocol.profileSet(1, colors.slice(0, 8), 0)[0],
                                      protocol.profileSet(1, colors.slice(80), 80)[0]]);
});
