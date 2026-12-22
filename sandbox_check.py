"""Linux container checks. Route probes send no packets."""
import errno
import fcntl
import json
import os
import socket
import struct
import sys

from evaluate import cases, run


def interfaces():
    # Linux SIOCGIFFLAGS reads the flags of each interface by name.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        flags = {}
        for _, name in socket.if_nameindex():
            req = struct.pack('16s24x', name.encode())
            data = fcntl.ioctl(sock, 0x8913, req)
            flags[name] = struct.unpack_from('H', data, 16)[0]
        return flags


def validate(uid, flags):
    if uid != 10001:
        raise RuntimeError(f'Expected UID 10001, got {uid}')
    up, loopback = 0x1, 0x8
    if not any(f & loopback for f in flags.values()):
        raise RuntimeError(f'No loopback interface: {flags}')
    external = [n for n,f in flags.items() if f & up and not f & loopback]
    if external:
        raise RuntimeError(f'Non-loopback interfaces UP: {external}')


def check_routes():
    for family, address in [(socket.AF_INET,'192.0.2.1'),(socket.AF_INET6,'2001:db8::1')]:
        try:
            with socket.socket(family, socket.SOCK_DGRAM) as sock:
                sock.connect((address, 9))
        except OSError as exc:
            if exc.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EAFNOSUPPORT,
                             errno.EADDRNOTAVAIL):
                continue
            raise
        raise RuntimeError(f'Unexpected route to {address}')


def check():
    uid = os.getuid()
    print(f'UID={uid}, interfaces={socket.if_nameindex()}', file=sys.stderr)
    flags = interfaces()
    print(f'Linux interface flags={flags}', file=sys.stderr)
    validate(uid, flags)
    check_routes()
    if not os.statvfs('/app').f_flag & os.ST_RDONLY:
        raise RuntimeError('/app is not mounted read-only')
    results = [run(*case,None)['ok'] for case in cases for _ in range(3)]
    print(json.dumps(dict(uid=uid, interface_flags=flags, external_routes=False,
                          app_read_only=True, mode='offline',
                          passed=sum(results), total=len(results))))
    if not all(results):
        raise SystemExit(1)


if __name__ == '__main__':
    check()
