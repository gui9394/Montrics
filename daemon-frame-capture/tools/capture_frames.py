#!/usr/bin/env python3
"""Capture frame datagrams over UDP loopback and record them as JSONL.

Each received datagram becomes one JSON line with:

- ``t_mono_ns``: local reception time (``CLOCK_MONOTONIC``, ns);
- ``src``: sender address as ``ip:port``;
- ``raw``: the full datagram text, uninterpreted.

Only the Python standard library is used.
"""

import argparse
import json
import os
import select
import socket
import sys
import tempfile
import time

DEFAULT_PORT = 9881
SELF_TEST_PAYLOAD = b'{"pid":1,"seq":1,"t_ns":1}'
BUFSIZE = 65535


def make_record(data, addr):
    return {
        "t_mono_ns": time.clock_gettime_ns(time.CLOCK_MONOTONIC),
        "src": f"{addr[0]}:{addr[1]}",
        "raw": data.decode("utf-8", errors="replace"),
    }


def write_record(out, record):
    out.write(json.dumps(record) + "\n")
    out.flush()


def bind_socket(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        sock.close()
        raise
    return sock


def run_capture(port, seconds, out):
    sock = bind_socket(port)
    deadline = None if seconds is None else time.monotonic() + seconds
    try:
        while True:
            if deadline is None:
                timeout = None
            else:
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    break
            readable, _, _ = select.select([sock], [], [], timeout)
            if not readable:
                if deadline is not None:
                    break
                continue
            data, addr = sock.recvfrom(BUFSIZE)
            write_record(out, make_record(data, addr))
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()
    return 0


def _validate_self_test_record(record):
    expected_keys = {"t_mono_ns", "src", "raw"}
    if set(record) != expected_keys:
        raise ValueError(f"unexpected keys: {sorted(record)}")
    if not isinstance(record["t_mono_ns"], int) or record["t_mono_ns"] <= 0:
        raise ValueError(f"invalid t_mono_ns: {record['t_mono_ns']!r}")
    src = record["src"]
    if not isinstance(src, str) or ":" not in src:
        raise ValueError(f"invalid src: {src!r}")
    ip, _, port_text = src.rpartition(":")
    if not ip or not port_text.isdigit():
        raise ValueError(f"invalid src: {src!r}")
    if record["raw"] != SELF_TEST_PAYLOAD.decode("utf-8"):
        raise ValueError(f"invalid raw: {record['raw']!r}")


def run_self_test(out_path=None):
    """Send a known datagram to our own ephemeral port and validate the record."""
    close_out = out_path is None
    if close_out:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".jsonl", delete=False
        )
        out = tmp
        out_path = tmp.name
    else:
        out = open(out_path, "w", encoding="utf-8")

    sock = bind_socket(0)  # ephemeral free port: avoid colliding with 9881
    sock.settimeout(2.0)
    actual_port = sock.getsockname()[1]
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            client.sendto(SELF_TEST_PAYLOAD, ("127.0.0.1", actual_port))
            data, addr = sock.recvfrom(BUFSIZE)
        finally:
            client.close()
        write_record(out, make_record(data, addr))
    finally:
        sock.close()
        out.close()

    with open(out_path, encoding="utf-8") as fh:
        lines = [line for line in fh.read().splitlines() if line]
    if len(lines) != 1:
        raise ValueError(f"expected exactly one recorded line, got {len(lines)}")
    _validate_self_test_record(json.loads(lines[0]))

    if close_out:
        try:
            os.unlink(out_path)
        except OSError:
            pass
    print("self-test ok")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="UDP port to listen on (default: %(default)s)")
    parser.add_argument("--seconds", type=float, default=None,
                        help="capture duration in seconds (default: run until interrupted)")
    parser.add_argument("--out", default=None,
                        help="JSONL output file (default: stdout)")
    parser.add_argument("--self-test", action="store_true",
                        help="send a known datagram to an ephemeral own port and validate the recorded line")
    args = parser.parse_args(argv)

    try:
        if args.self_test:
            return run_self_test(args.out)
        if args.out:
            with open(args.out, "w", encoding="utf-8", buffering=1) as out:
                return run_capture(args.port, args.seconds, out)
        return run_capture(args.port, args.seconds, sys.stdout)
    except (OSError, ValueError) as exc:
        print(f"capture_frames: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
