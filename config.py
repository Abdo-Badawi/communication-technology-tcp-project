"""Shared configuration for the TCP client/server project."""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

HOST = "0.0.0.0"           # server listens on all interfaces
CLIENT_HOST = "127.0.0.1"  # default client target (same computer)
PORT = 5000

ENCODING = "utf-8"
CHUNK_SIZE = 4096
MAX_LINE_LENGTH = 4096
TIMEOUT = 300  # seconds

SERVER_FILES_DIR = os.path.join(BASE_DIR, "server_files")
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
LOG_FILE = os.path.join(BASE_DIR, "server.log")
