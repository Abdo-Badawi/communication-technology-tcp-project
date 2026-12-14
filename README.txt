======================================================================
Communication Technology - Final Project
Python TCP Client/Server Network Application
======================================================================

1. OVERVIEW
-----------
A multi-client TCP client/server application using only the Python
standard library: sockets, threads, hashlib, logging.

Features required by the project:
- Server accepts multiple clients at the same time (thread per client).
- Client login with a username; duplicate/invalid usernames are rejected.
- Online users list (USERS).
- Server files list (LIST_FILES).
- File upload and download in 4096-byte chunks.
- SHA-256 verification for every upload and download using the hash helpers
  in protocol.py.
- Approved server commands only: RUN|TIME, RUN|HOSTNAME, RUN|SERVER_INFO,
  RUN|LIST_FILES. Any other command is rejected (no remote shell).
- Events are logged to server.log.
- Invalid requests and network errors are handled without crashing.

2. FILES
--------
- server.py      : TCP server, thread-per-client, request handlers, logging.
- client.py      : Simple command-line TCP client (typed protocol commands).
- protocol.py    : Message and SHA-256 file helpers.
- config.py      : Shared settings (host, port, chunk size, folders, log).
- server_files/  : Files available on the server.
- downloads/     : Files downloaded by the client.
- server.log     : Server log file.
- README.txt     : This file.

3. HOW TO RUN
-------------
Use Python 3.10 or newer. No extra packages are needed.

Step 1: Start the server:
    python server.py

    Example output:
        Server IP: 192.168.1.20 | Port: 5000 (use 127.0.0.1 on this PC)

Step 2: Start three clients (in separate terminals/windows):
    python client.py

    Press Enter for the default IP (127.0.0.1) and port (5000) on the same
    computer. From another device on the LAN, enter the server's local IP.
    Then type LOGIN|username with a different username for each client
    (for example LOGIN|Ahmed, LOGIN|Sara, LOGIN|Mohamed).

    If another device cannot connect, allow TCP port 5000 in the server
    computer's firewall.

4. CLIENT COMMANDS
------------------
The client accepts protocol commands directly:
    LOGIN|username          register a username
    USERS                   show online users
    LIST_FILES              list files in server_files/
    UPLOAD|local_file_path  upload a local file to server_files/
    DOWNLOAD|filename       download a file from server_files/ to downloads/
    RUN|TIME                run an approved server command
    RUN|HOSTNAME            (also RUN|SERVER_INFO and RUN|LIST_FILES)
    LOGOUT                  disconnect cleanly

For example, to upload a local file:
    > UPLOAD|test.txt
The client calculates size and SHA-256 and sends the protocol request
UPLOAD|test.txt|size|sha256 automatically.

5. PROTOCOL (COMMAND|arg1|arg2 + newline)
-----------------------------------------
LOGIN|username                    -> OK|Welcome username or ERROR|reason
USERS                             -> USERS|user1,user2,...
LIST_FILES                        -> FILES|name|size|name|size...
UPLOAD|filename|size|sha256       -> READY (or ERROR|reason)
  followed by exactly "size" bytes -> FILE_OK|filename or FILE_ERROR|filename
DOWNLOAD|filename                 -> FILE_META|filename|size|sha256
  followed by exactly "size" bytes    (or ERROR|reason)
  client sends FILE_OK|filename or FILE_ERROR|filename
RUN|TIME (or other approved)      -> OK|output or ERROR|reason
LOGOUT                            -> OK|Goodbye

6. SHA-256 FILE INTEGRITY
-------------------------
UPLOAD:
- Client calculates SHA-256 with get_file_metadata() in protocol.py before
  sending and sends it in the UPLOAD metadata.
- Server saves the bytes in a temporary .part file, recalculates SHA-256 with
  verify_file(), and prints Sender and Receiver hashes.
- Hash match  -> .part renamed to filename, client receives FILE_OK|filename.
- Hash fail   -> .part deleted, client receives FILE_ERROR|filename.

DOWNLOAD:
- Server calculates size and SHA-256 with get_file_metadata() in protocol.py
  and sends them in FILE_META.
- Client saves the bytes in a temporary .part file in downloads/, recalculates
  SHA-256 with verify_file(), and prints both hashes.
- Hash match  -> .part renamed to final file, client sends FILE_OK|filename.
- Hash fail   -> .part deleted, client sends FILE_ERROR|filename.

Both sides use rb/wb binary mode and read/write CHUNK_SIZE (4096) bytes.

7. DEMO CHECKLIST
-----------------
1. Start server.py; show its IP and port.
2. Start 3 clients (for example Ahmed, Sara, Mohamed) and log in.
3. Try logging in with an already-used username (duplicate rejected).
4. Type USERS to show all online users.
5. Type LIST_FILES to show server files.
6. Type UPLOAD|test.txt to upload a file; show matching Sender/Receiver
   SHA-256 and FILE_OK; check the file in server_files/.
7. From another client type DOWNLOAD|test.txt; show matching hashes and
   FILE_OK; check the file in downloads/.
8. Type RUN|TIME and RUN|HOSTNAME; show the returned output.
9. Test RUN|WHOAMI (unsupported command) and DOWNLOAD|missing.txt (missing
   file); both return ERROR without crashing.
10. Type LOGOUT and inspect server.log.

8. NOTES
--------
- Local teaching project; traffic is not encrypted (no TLS).
- Only the four approved RUN commands can run; there is no shell access.
- All settings (port, chunk size, folders, log file) are in config.py.
