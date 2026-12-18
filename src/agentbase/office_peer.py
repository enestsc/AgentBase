"""Check the local browser's OS account for the optional Windows update service."""

from __future__ import annotations

import ctypes
import os
import socket
import struct
from ctypes import wintypes


def _owner(pid):
    # Query the account only. No process memory, command lines or credentials.
    kernel, security = ctypes.windll.kernel32, ctypes.windll.advapi32
    open_process = kernel.OpenProcess
    open_process.restype = wintypes.HANDLE
    handle = wintypes.HANDLE(open_process(0x1000, False, pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        raise OSError
    token = wintypes.HANDLE()
    try:
        if not security.OpenProcessToken(handle, 8, ctypes.byref(token)):  # TOKEN_QUERY
            raise OSError
        user = ctypes.create_string_buffer(256)
        used = wintypes.DWORD()
        if not security.GetTokenInformation(token, 1, user, len(user), ctypes.byref(used)):  # TokenUser
            raise OSError
        sid = ctypes.c_void_p.from_buffer(user)
        length = security.GetLengthSid(sid)
        if not 0 < length <= 68:
            raise OSError
        return ctypes.string_at(sid, length)
    finally:
        if token:
            kernel.CloseHandle(token)
        kernel.CloseHandle(handle)


def _client_pid(client_port, server_port):
    # IPv4 MIB_TCPTABLE_OWNER_PID. Match both ends of this exact connection.
    query = ctypes.windll.iphlpapi.GetExtendedTcpTable
    size = wintypes.DWORD()
    for _ in range(4):
        if size.value > 16_000_000:
            break
        table = ctypes.create_string_buffer(size.value) if size.value else None
        result = query(table, ctypes.byref(size), False, socket.AF_INET, 4, 0)
        if result == 122:  # ERROR_INSUFFICIENT_BUFFER
            continue
        if result != 0 or table is None:
            break
        loopback = int.from_bytes(socket.inet_aton("127.0.0.1"), "little")
        expected = (loopback, socket.htons(client_port), loopback, socket.htons(server_port))
        for i in range(struct.unpack_from("<I", table)[0]):
            state, local, port, remote, dest, pid = struct.unpack_from("<6I", table, 4 + i * 24)
            if state == 5 and (local, port, remote, dest) == expected and pid:
                return pid
        break
    raise OSError


def same_user(client_port, server_port):
    try:
        return _owner(os.getpid()) == _owner(_client_pid(client_port, server_port))
    except (OSError, AttributeError, ValueError, struct.error):
        return False
