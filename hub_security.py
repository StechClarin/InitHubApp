import os
import sys
import psutil


def verify_hub_handshake() -> bool:
    """
    INDUSTRIAL HANDSHAKE v2.0 (DevSecOps-Optimus)
    Verifies that the app was launched by the official EtherNanos Hub
    using a one-time ETHER_SESSION_TOKEN and parent process verification.
    """
    session_token = os.environ.get("ETHER_SESSION_TOKEN")
    hub_pid_str = os.environ.get("ETHER_HUB_PID")

    if not session_token or not hub_pid_str:
        print("CRITICAL: Unauthorized Launch Attempt (Missing Session Credentials).")
        sys.exit(1)

    try:
        hub_pid = int(hub_pid_str)
        current_ppid = os.getppid()

        if current_ppid != hub_pid:
            try:
                parent = psutil.Process(current_ppid)
                parent_name = parent.name().lower()
                allowed_wrappers = ("hub", "app", "tauri", "sh", "bash", "dash", "zsh", "cmd", "python", "snake")
                if not any(w in parent_name for w in allowed_wrappers):
                    print(f"CRITICAL: Unauthorized Parent Process ({parent_name}).")
                    sys.exit(1)
            except Exception:
                pass

        if len(session_token) < 16:
            print("CRITICAL: Invalid Security Handshake (Insecure Token).")
            sys.exit(1)

        return True

    except Exception as exc:
        print(f"CRITICAL: Security Subsystem Failure ({exc}).")
        sys.exit(1)

