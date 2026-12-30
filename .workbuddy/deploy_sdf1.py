#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deploy sdf1 (CDK/bond) JAR to prod SFTP server.
Usage:
  python deploy_sdf1.py list          # just list /plugins to confirm the sdf1 jar name
  python deploy_sdf1.py <jar> [remote]  # upload <jar> to remote (default /plugins/Sdf1.jar)
"""
import io
import socket
import sys
import paramiko

HOST = "sfe4-connect.simpfun.cn"
PORT = 2046
USER = "sfe3192491.df7d2f7f"
PASS = "5350427807"


def open_sftp():
    # paramiko.Transport doesn't accept timeout/banner_timeout kwargs; build
    # the socket first with a real connect timeout, then wrap it.
    sock = socket.create_connection((HOST, PORT), timeout=30)
    t = paramiko.Transport(sock)
    t.connect(username=USER, password=PASS)
    return paramiko.SFTPClient.from_transport(t), t


def cmd_list():
    sftp, t = open_sftp()
    try:
        print("=== /plugins/ ===")
        for a in sftp.listdir_attr("/plugins"):
            print(f"{a.st_mode:o} {a.st_size:>10}  {a.filename}")
    finally:
        try:
            sftp.close()
        finally:
            t.close()


def cmd_upload(local, remote):
    import os
    # Git Bash sometimes mangles relative/forward-slash Windows paths; resolve
    # against this script's repo root (.. of .workbuddy) so target/Sdf1.jar
    # always points at the freshly built jar.
    if not os.path.isfile(local) and os.path.basename(local) == "Sdf1.jar":
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        local = os.path.join(repo, "target", "Sdf1.jar")
    if not os.path.isfile(local):
        print("ERR: local jar not found:", local)
        sys.exit(1)
    lsz = os.path.getsize(local)
    sftp, t = open_sftp()
    try:
        # check existing
        try:
            st = sftp.stat(remote)
            print(f"remote exists: {remote} size={st.st_size}")
        except IOError:
            print(f"remote not present yet: {remote}")
        # upload to a temp name then rename (mirror the pattern that worked for PHP)
        tmp = remote + ".uploading"
        with open(local, "rb") as f:
            sftp.putfo(f, tmp)
        try:
            sftp.remove(remote)
        except IOError:
            pass
        sftp.rename(tmp, remote)
        st2 = sftp.stat(remote)
        print(f"UPLOADED {local} ({lsz} bytes) -> {remote} remote size={st2.st_size}")
        # verify by reading back first 4 bytes (zip magic PK\x03\x04)
        rf = sftp.open(remote, "rb")
        head = rf.read(4)
        rf.close()
        print("magic bytes:", head, "OK" if head[:2] == b"PK" else "MISMATCH!")
    finally:
        try:
            sftp.close()
        finally:
            t.close()


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "list":
        cmd_list()
    elif len(sys.argv) >= 3:
        local = sys.argv[2]
        remote = sys.argv[3] if len(sys.argv) >= 4 else "/plugins/Sdf1.jar"
        cmd_upload(local, remote)
    else:
        print("usage: list | <local.jar> [remote]")
        sys.exit(2)
