#!/usr/bin/env python3
"""Measure how fast VIA packets travel to the keyboard and back. Sends only "get protocol version"."""
import os
import runpy
import select
import statistics
import time

via = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "via-backup.py"))
REQUEST = b"\x00\x01" + bytes(31)


def drain(fd, wait):
    while select.select([fd], [], [], wait)[0]:
        os.read(fd, 64)


def round_trips(fd, count):
    times, lost = [], 0
    for _ in range(count):
        start = time.monotonic()
        os.write(fd, REQUEST)
        if select.select([fd], [], [], 0.5)[0] and os.read(fd, 64)[0] == 0x01:
            times.append((time.monotonic() - start) * 1000)
        else:
            lost += 1
            drain(fd, 0.2)
    return times, lost


def paced(fd, interval, count):
    """Send at a fixed pace without waiting for each answer, then count the answers."""
    got, start = 0, time.monotonic()
    for i in range(count):
        os.write(fd, REQUEST)
        due = start + (i + 1) * interval
        while (left := due - time.monotonic()) > 0:
            if select.select([fd], [], [], left)[0]:
                got += os.read(fd, 64)[0] == 0x01
    while select.select([fd], [], [], 0.5)[0]:
        got += os.read(fd, 64)[0] == 0x01
    return got


fd = os.open(via["find_raw_hid"](), os.O_RDWR)
drain(fd, 0.1)
times, lost = round_trips(fd, 200)
if times:
    times.sort()
    print(f"round trip: {len(times)} ok, {lost} lost, median {statistics.median(times):.1f} ms, "
          f"95% {times[int(len(times) * 0.95)]:.1f} ms, {1000 / statistics.mean(times):.0f} packets/s")
    for ms in (20, 10, 5, 3):
        got = paced(fd, ms / 1000, 200)
        print(f"one packet every {ms:>2} ms: {got}/200 answered")
        time.sleep(0.5)
        drain(fd, 0.2)
else:
    print("no answer at all - is the keyboard awake and on 2.4G?")
os.close(fd)
