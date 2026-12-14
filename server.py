"""Multi-client TCP server for the Communication Technology project."""

import datetime
import logging
import os
import platform
import socket
import threading

from config import (CHUNK_SIZE, ENCODING, HOST, LOG_FILE, PORT,
                    SERVER_FILES_DIR, TIMEOUT)
from protocol import (build_message, build_status, error, get_file_metadata,
                      is_safe_filename, is_valid_hash, parse_message, recv_line,
                      send_line, validate_command, validate_username, verify_file)

clients = {}  # client socket -> username
clients_lock = threading.Lock()


def server_files():
    """Return a list of (name, size) for files in server_files/."""
    files = []
    for name in sorted(os.listdir(SERVER_FILES_DIR)):
        path = os.path.join(SERVER_FILES_DIR, name)
        if not name.startswith(".") and is_safe_filename(name) and os.path.isfile(path):
            files.append((name, os.path.getsize(path)))
    return files


def handle_upload(sock, arguments, username):
    """Receive a file in chunks and verify its SHA-256."""
    filename, size_text, expected = arguments
    filename = filename.strip()
    expected = expected.strip().lower()
    if not is_safe_filename(filename) or not size_text.isdigit():
        send_line(sock, error("Invalid filename or size"))
        logging.warning("UPLOAD rejected from %s: invalid filename or size", username)
        return
    if not is_valid_hash(expected):
        send_line(sock, error("Invalid SHA-256"))
        logging.warning("UPLOAD rejected from %s: invalid SHA-256", username)
        return

    size = int(size_text)
    final_path = os.path.join(SERVER_FILES_DIR, filename)
    part_path = final_path + ".part"
    logging.info("UPLOAD start: %s (%d bytes) from %s", filename, size, username)
    try:
        send_line(sock, "READY")
        received = 0
        with open(part_path, "wb") as file:
            while received < size:
                chunk = sock.recv(min(CHUNK_SIZE, size - received))
                if not chunk:
                    raise ConnectionError("Connection lost during upload")
                file.write(chunk)
                received += len(chunk)

        if verify_file(part_path, expected, CHUNK_SIZE):
            os.replace(part_path, final_path)
            send_line(sock, build_status(filename, True))
            logging.info("UPLOAD OK: %s from %s", filename, username)
        else:
            os.remove(part_path)
            send_line(sock, build_status(filename, False))
            logging.warning("UPLOAD SHA-256 mismatch: %s from %s", filename, username)
    finally:
        if os.path.exists(part_path):
            os.remove(part_path)


def handle_download(sock, filename, username):
    """Send metadata + file bytes, then read the client's FILE_OK/FILE_ERROR."""
    filename = filename.strip()
    if not is_safe_filename(filename):
        send_line(sock, error("Invalid filename"))
        logging.warning("DOWNLOAD rejected from %s: invalid filename", username)
        return
    path = os.path.join(SERVER_FILES_DIR, filename)
    if not os.path.isfile(path):
        send_line(sock, error("File not found: " + filename))
        logging.warning("DOWNLOAD file not found: %s requested by %s", filename, username)
        return

    # get_file_metadata() calculates the sender SHA-256 before transfer.
    name, size, sha256 = get_file_metadata(path)
    send_line(sock, build_message("FILE_META", name, size, sha256))
    logging.info("DOWNLOAD start: %s to %s", name, username)
    with open(path, "rb") as file:
        while True:
            chunk = file.read(CHUNK_SIZE)
            if not chunk:
                break
            sock.sendall(chunk)

    reply = recv_line(sock)
    if reply == build_status(name, True):
        logging.info("DOWNLOAD verified by client: %s to %s", name, username)
    else:
        logging.warning("DOWNLOAD integrity error from %s: %s", username, reply)


def handle_run(sock, command_name, username):
    """Execute only an approved command and return its output."""
    command_name = command_name.strip().upper()
    logging.info("RUN request from %s: %s", username, command_name)
    if command_name == "TIME":
        output = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    elif command_name == "HOSTNAME":
        output = socket.gethostname()
    elif command_name == "SERVER_INFO":
        output = (f"OS: {platform.system()} {platform.release()}"
                  f" | Python: {platform.python_version()}")
    elif command_name == "LIST_FILES":
        names = [name for name, size in server_files()]
        output = ", ".join(names) if names else "No files"
    else:
        send_line(sock, error("Unsupported command: " + command_name))
        logging.warning("RUN rejected: %s by %s", command_name, username)
        return
    send_line(sock, "OK|" + output.replace("\r", " ").replace("\n", " "))


def handle_client(sock, address):
    """Handle all requests from one client in its own thread."""
    logging.info("Client connected: %s", address)
    sock.settimeout(TIMEOUT)
    username = None
    try:
        while True:
            raw = recv_line(sock)
            command, arguments = parse_message(raw)
            valid, validation_error = validate_command(command, arguments)
            if not valid:
                send_line(sock, validation_error)
                logging.warning("Invalid request from %s: %r", address, raw)
                continue

            if command == "LOGIN":
                if username is not None:
                    send_line(sock, error("Already logged in"))
                    continue
                name = arguments[0].strip()
                if not validate_username(name):
                    send_line(sock, error("Invalid username"))
                    logging.warning("Invalid username rejected: %r", name)
                    continue
                with clients_lock:
                    duplicate = name in clients.values()
                    if not duplicate:
                        clients[sock] = name
                if duplicate:
                    send_line(sock, error("Username already in use"))
                    logging.warning("Duplicate username rejected: %s", name)
                else:
                    username = name
                    send_line(sock, "OK|Welcome " + name)
                    logging.info("Login: %s from %s", name, address)
                continue

            if username is None:
                send_line(sock, error("Please LOGIN first"))
                continue

            if command == "USERS":
                with clients_lock:
                    names = sorted(clients.values())
                send_line(sock, build_message("USERS", ",".join(names)))
                logging.info("USERS requested by %s", username)
            elif command == "LIST_FILES":
                parts = []
                for name, size in server_files():
                    parts += [name, str(size)]
                send_line(sock, build_message("FILES", *parts))
                logging.info("LIST_FILES by %s", username)
            elif command == "UPLOAD":
                handle_upload(sock, arguments, username)
            elif command == "DOWNLOAD":
                handle_download(sock, arguments[0], username)
            elif command == "RUN":
                handle_run(sock, arguments[0], username)
            elif command == "LOGOUT":
                send_line(sock, "OK|Goodbye")
                logging.info("Logout: %s", username)
                break
    except (ConnectionError, OSError) as exc:
        logging.info("Connection closed/error with %s: %s", address, exc)
    except Exception as exc:
        logging.warning("Error with %s: %s", address, exc)
    finally:
        with clients_lock:
            clients.pop(sock, None)
        try:
            sock.close()
        except OSError:
            pass
        logging.info("Disconnected: %s (user=%s)", address, username)


def main():
    """Create the TCP server socket and accept clients forever."""
    os.makedirs(SERVER_FILES_DIR, exist_ok=True)
    logging.basicConfig(
        filename=LOG_FILE, level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        encoding=ENCODING,
    )
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
    except OSError:
        local_ip = "127.0.0.1"
    print(f"Server IP: {local_ip} | Port: {PORT} (use 127.0.0.1 on this PC)")
    logging.info("Server started on %s:%d", HOST, PORT)
    try:
        while True:
            sock, address = server.accept()
            print("Client connected:", address)
            logging.info("Accepted connection from %s", address)
            threading.Thread(target=handle_client, args=(sock, address),
                             daemon=True).start()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        logging.info("Server shutting down")
    finally:
        server.close()


if __name__ == "__main__":
    main()
