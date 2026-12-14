"""Protocol helpers.

Every control message is one text line: COMMAND|arg1|arg2 followed by '\n'.
"""

import hashlib as hl
import os

from config import ENCODING, MAX_LINE_LENGTH

COMMAND_ARGUMENTS = {
    "LOGIN": 1, "USERS": 0, "LIST_FILES": 0,
    "UPLOAD": 3, "DOWNLOAD": 1, "RUN": 1, "LOGOUT": 0,
}


def send_line(sock, message):
    """Send one control message with a newline at the end."""
    sock.sendall((message + "\n").encode(ENCODING))


def recv_line(sock):
    """Read one newline-terminated control message as text."""
    data = bytearray()
    while True:
        byte = sock.recv(1)
        if not byte:
            raise ConnectionError("Connection closed")
        if byte == b"\n":
            return data.decode(ENCODING)
        data.extend(byte)
        if len(data) > MAX_LINE_LENGTH:
            raise ValueError("Message too long")


def build_message(command, *arguments):
    """Build a message such as 'UPLOAD|file.txt|10|abc...'."""
    return "|".join([str(command)] + [str(arg) for arg in arguments])


def parse_message(raw_message):
    """Split 'COMMAND|arg1|arg2' into ('COMMAND', ['arg1', 'arg2'])."""
    raw_message = raw_message.strip()
    if not raw_message:
        return "", []
    parts = raw_message.split("|")
    return parts[0].strip().upper(), [part.strip() for part in parts[1:]]


def validate_command(command, arguments):
    """Return (True, '') when valid, or (False, 'ERROR|...') when invalid."""
    if command not in COMMAND_ARGUMENTS:
        return False, "ERROR|Unknown command: " + (command or "(empty)")
    expected = COMMAND_ARGUMENTS[command]
    if len(arguments) != expected:
        return False, f"ERROR|{command} expects {expected} argument(s)"
    return True, ""


def error(message):
    """Build an error response."""
    return "ERROR|" + str(message)


def validate_username(name):
    """Usernames cannot be empty, too long, or contain separators."""
    return (bool(name) and len(name) <= 32 and "|" not in name
            and "," not in name and not any(ch.isspace() for ch in name))


def is_valid_hash(text):
    """Return True when text has 64 hexadecimal characters."""
    return len(text) == 64 and all(ch in "0123456789abcdefABCDEF" for ch in text)


def is_safe_filename(name):
    """Allow only a plain filename, never a folder path."""
    return (bool(name) and name == os.path.basename(name)
            and not any(ch in name for ch in "|\\/:") and len(name) <= 255
            and name not in (".", "..") and not name.endswith(".part"))


# --------------------------------------------------------- SHA-256 file helpers

def calculate_sha256(path, chunk_size=4096):
    h = hl.sha256()
    with open(path, 'rb') as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path, expected_hash, chunk_size=4096):
    try:
        actual_hash = calculate_sha256(path, chunk_size=chunk_size)
    except FileNotFoundError:
        print("File not found.")
        return False

    expected_hash = expected_hash.strip().lower()

    print(f"Sender   hash is: {expected_hash}")
    print(f"Receiver hash is: {actual_hash}")
    return actual_hash == expected_hash


def build_status(filename, ok):
    if ok:
        return f"FILE_OK|{filename}"
    else:
        return f"FILE_ERROR|{filename}"


def get_file_metadata(path):
    basename = os.path.basename(path)
    size = os.path.getsize(path)
    sha256 = calculate_sha256(path)

    return basename, size, sha256
