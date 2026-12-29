// The keyboard behind a WebHID device. Over the radio, packets get lost and replies can arrive
// late or twice, so every command is repeated until a reply to exactly that command arrives
// (the same rules as r75/device.py).
"use strict";

(function (exports, protocol) {
    class NotResponding extends Error {}
    class Rejected extends Error {}

    class Keyboard {
        constructor(hid, { timeout = 300, retries = 3 } = {}) {
            this.hid = hid;
            this.timeout = timeout;
            this.retries = retries;
            this.queue = Promise.resolve();
            this.waiting = null;
            hid.addEventListener("inputreport", (event) => {
                const data = event.data;
                const reply = new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
                if (this.waiting) this.waiting(reply);
            });
        }

        // Commands run one after the other. The first `echoed` bytes of the reply are ours.
        request(packet, echoed = protocol.SIZE) {
            const result = this.queue.then(() => this.send(packet, echoed));
            this.queue = result.catch(() => {});
            return result;
        }

        async send(packet, echoed) {
            for (let attempt = 0; attempt <= this.retries; attempt++) {
                let timer;
                const reply = new Promise((resolve) => {
                    this.waiting = (data) => {
                        const ours = (data[0] === packet[0] || data[0] === protocol.REJECTED) &&
                            packet.slice(1, echoed).every((byte, i) => data[i + 1] === byte);
                        if (ours) resolve(Uint8Array.from(data));
                    };
                    timer = setTimeout(() => resolve(null), this.timeout);
                });
                try {
                    await this.hid.sendReport(0, packet);
                    const data = await reply;
                    if (data && data[0] === protocol.REJECTED) throw new Rejected("Die Tastatur lehnt den Befehl ab.");
                    if (data) return data;
                } finally {
                    clearTimeout(timer);
                    this.waiting = null;
                }
            }
            throw new NotResponding("Die Tastatur antwortet nicht (schläft sie?).");
        }

        async info() {
            return protocol.parseInfo(await this.request(protocol.infoRequest(), 3));
        }

        async profileRead(profile) {
            const colors = [];
            for (let start = 0; start < 82; start += 8) {
                const count = Math.min(8, 82 - start);
                const reply = await this.request(protocol.profileGet(profile, start, count), 6);
                for (let i = 0; i < count; i++) colors.push(Array.from(reply.slice(6 + 3 * i, 9 + 3 * i)));
            }
            return colors;
        }

        // only the packets of eight that contain one of the changed LEDs
        async profileWrite(profile, colors, leds) {
            const starts = [...new Set(leds.map((led) => led - (led % 8)))].sort((a, b) => a - b);
            for (const start of starts) {
                await this.request(protocol.profileSet(profile, colors.slice(start, start + 8), start)[0]);
            }
        }

        show(profile) { return this.request(protocol.show(profile)); }
        save() { return this.request(protocol.save()); }
        revert() { return this.request(protocol.revert()); }
    }

    exports.Keyboard = Keyboard;
    exports.NotResponding = NotResponding;
    exports.Rejected = Rejected;
})(typeof module !== "undefined" ? module.exports : (window.link = {}),
   typeof module !== "undefined" ? require("./protocol.js") : window.protocol);
