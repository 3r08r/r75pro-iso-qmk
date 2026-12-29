// Packets of the lighting protocol, the same as r75/protocol.py. Loaded by <script> and by Node.
"use strict";

(function (exports) {
    const SET = 0x07, GET = 0x08, SAVE = 0x09;
    const INFO = 0x40, PROFILE = 0x41, SHOW = 0x42, REVERT = 0x43;
    const NO_PROFILE = 0xff;

    function packet(...bytes) {
        const data = new Uint8Array(32);
        data.set(bytes);
        return data;
    }

    exports.SIZE = 32;
    exports.REJECTED = 0xff;
    exports.infoRequest = () => packet(GET, 0, INFO);
    exports.parseInfo = (reply) => ({
        version: reply[3],
        leds: reply[4],
        profiles: reply[5],
        active: reply[6] === NO_PROFILE ? null : reply[6],
        snaptap: Boolean(reply[7]),
    });
    exports.profileGet = (profile, start, count) => packet(GET, 0, PROFILE, profile, start, count);
    exports.profileSet = (profile, colors, start = 0) => {
        const packets = [];
        for (let at = 0; at < colors.length; at += 8) {
            const part = colors.slice(at, at + 8);
            packets.push(packet(SET, 0, PROFILE, profile, start + at, part.length, ...part.flat()));
        }
        return packets;
    };
    exports.show = (profile) => packet(SET, 0, SHOW, profile === null ? NO_PROFILE : profile);
    exports.revert = () => packet(SET, 0, REVERT);
    exports.save = () => packet(SAVE, 0);
})(typeof module !== "undefined" ? module.exports : (window.protocol = {}));
