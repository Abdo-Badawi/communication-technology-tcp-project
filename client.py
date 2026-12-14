"""Simple TCP client for the Communication Technology project.

The user types protocol commands directly, for example:
LOGIN|Ahmed   USERS   LIST_FILES   UPLOAD|test.txt
DOWNLOAD|test.txt   RUN|TIME   LOGOUT
"""

import os
import socket

from config import CHUNK_SIZE, CLIENT_HOST, DOWNLOADS_DIR, PORT, TIMEOUT
from protocol import (build_message, build_status, get_file_metadata,
                      is_safe_filename, parse_message, recv_line, send_line,
                      verify_file)


def upload(sock, path):
    """Send a local file in chunks with SHA-256 verification."""
    path = path.strip().strip('"')
    if not os.path.isfile(path):
        print("File not found.")
        return

    # get_file_metadata() calculates the sender SHA-256 before transfer.
    name, size, sha256 = get_file_metadata(path)
    print("Sender SHA-256:", sha256)
    send_line(sock, build_message("UPLOAD", name, size, sha256))
    reply = recv_line(sock)
    if reply != "READY":
        print("Upload rejected:", reply)
        return
    with open(path, "rb") as file:
        while True:
            chunk = file.read(CHUNK_SIZE)
            if not chunk:
                break
            sock.sendall(chunk)
    print("Upload result:", recv_line(sock))


def download(sock, name):
    """Receive a file in chunks and verify its SHA-256."""
    send_line(sock, build_message("DOWNLOAD", name))
    reply = recv_line(sock)
    command, arguments = parse_message(reply)
    if command != "FILE_META" or len(arguments) != 3:
        print("Download failed:", reply)
        return

    name, size_text, expected = arguments
    if not is_safe_filename(name) or not size_text.isdigit():
        print("Invalid file metadata.")
        return
    size = int(size_text)
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)
    final_path = os.path.join(DOWNLOADS_DIR, name)
    part_path = final_path + ".part"
    print("Expected SHA-256:", expected)
    try:
        received = 0
        with open(part_path, "wb") as file:
            while received < size:
                chunk = sock.recv(min(CHUNK_SIZE, size - received))
                if not chunk:
                    raise ConnectionError("Connection lost during download")
                file.write(chunk)
                received += len(chunk)

        # verify_file() prints both hashes and returns True if they match.
        if verify_file(part_path, expected, CHUNK_SIZE):
            os.replace(part_path, final_path)
            send_line(sock, build_status(name, True))
            print("Download complete and verified:", final_path)
        else:
            send_line(sock, build_status(name, False))
            print("Integrity error: SHA-256 mismatch, file discarded.")
    finally:
        if os.path.exists(part_path):
            os.remove(part_path)


def main():
    sock = None
    try:
        host = input(f"Server IP [{CLIENT_HOST}]: ").strip() or CLIENT_HOST
        port_text = input(f"Server Port [{PORT}]: ").strip()
        port = int(port_text) if port_text else PORT
        os.makedirs(DOWNLOADS_DIR, exist_ok=True)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(TIMEOUT)
        sock.connect((host, port))
        print("Connected to server.")
        print("Commands:")
        print("  LOGIN|username")
        print("  USERS")
        print("  LIST_FILES")
        print("  UPLOAD|local_file_path")
        print("  DOWNLOAD|filename")
        print("  RUN|TIME | RUN|HOSTNAME | RUN|SERVER_INFO | RUN|LIST_FILES")
        print("  LOGOUT")

        while True:
            text = input("> ").strip()
            if not text:
                continue
            command, arguments = parse_message(text)

            if command == "UPLOAD":
                if len(arguments) != 1:
                    print("Usage: UPLOAD|local_file_path")
                else:
                    upload(sock, arguments[0])
                continue

            if command == "DOWNLOAD":
                if len(arguments) != 1:
                    print("Usage: DOWNLOAD|filename")
                else:
                    download(sock, arguments[0])
                continue

            # LOGIN, USERS, LIST_FILES, RUN and LOGOUT are sent as typed.
            send_line(sock, text)
            reply = recv_line(sock)
            if command == "RUN" and reply.startswith("OK|"):
                print("Server output:", reply[3:])
            else:
                print(reply)
            if command == "LOGOUT":
                break

    except ConnectionRefusedError:
        print("Connection refused: is the server running?")
    except TimeoutError:
        print("Operation timed out.")
    except (ConnectionError, OSError) as exc:
        print("Connection error:", exc)
    except ValueError as exc:
        print("Invalid input:", exc)
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        if sock is not None:
            sock.close()
        print("Disconnected.")


if __name__ == "__main__":
    main()
