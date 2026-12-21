"""Configure real Gmail SMTP/IMAP in .env and sync credentials into the Docker n8n container."""

from __future__ import annotations

import getpass
import imaplib
import json
from pathlib import Path
import smtplib
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
EXAMPLE_PATH = ROOT / ".env.example"
N8N_CONTAINER = "campus_helpdesk_n8n"
N8N_CRED_ID = "campussmtpcred01"
N8N_CRED_NAME = "Campus Helpdesk SMTP"


def _load_env_map(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        data[k.strip()] = v.strip()
    return data


def _update_env_file(path: Path, updates: dict[str, str]) -> None:
    if not path.exists() and EXAMPLE_PATH.exists():
        path.write_text(EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            out.append(line)
            continue
        key, _ = line.split("=", 1)
        k = key.strip()
        if k in updates:
            out.append(f"{k}={updates[k]}")
            seen.add(k)
        else:
            out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def _verify_gmail_auth(gmail_user: str, app_password: str) -> None:
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(gmail_user, app_password)

    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        mail.login(gmail_user, app_password)
        mail.select("INBOX", readonly=True)
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def _sync_n8n_smtp_credential(gmail_user: str, app_password: str) -> None:
    cred_payload = [
        {
            "id": N8N_CRED_ID,
            "name": N8N_CRED_NAME,
            "type": "smtp",
            "data": {
                "user": gmail_user,
                "password": app_password,
                "host": "smtp.gmail.com",
                "port": 465,
                "secure": True,
                "disableStartTls": False,
                "hostName": "",
            },
        }
    ]
    tmp_json = ROOT / "data" / "runtime" / "_tmp_n8n_cred.json"
    tmp_json.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmp_json.write_text(json.dumps(cred_payload), encoding="utf-8")
        subprocess.run(
            ["docker", "cp", str(tmp_json), f"{N8N_CONTAINER}:/tmp/_tmp_n8n_cred.json"],
            check=True,
        )
        subprocess.run(
            ["docker", "exec", N8N_CONTAINER, "n8n", "import:credentials", "--input=/tmp/_tmp_n8n_cred.json"],
            check=True,
        )
        subprocess.run(
            ["docker", "exec", N8N_CONTAINER, "rm", "-f", "/tmp/_tmp_n8n_cred.json"],
            check=False,
        )
    finally:
        if tmp_json.exists():
            tmp_json.unlink()


def main() -> None:
    env_map = _load_env_map(ENV_PATH)
    current_user = env_map.get("GMAIL_USER", "")
    if "ethereal.email" in current_user or "your_" in current_user:
        default_user = "praphulraikar@gmail.com"
    else:
        default_user = current_user or "praphulraikar@gmail.com"

    if len(sys.argv) >= 3:
        gmail_user = sys.argv[1].strip()
        app_password = sys.argv[2].replace(" ", "").strip()
        test_inbox = sys.argv[3].strip() if len(sys.argv) >= 4 else gmail_user
    else:
        entered_user = input(f"Gmail sender address [{default_user}]: ").strip()
        gmail_user = entered_user or default_user
        app_password = getpass.getpass("16-char Google App Password (hidden): ").replace(" ", "").strip()
        entered_inbox = input(f"Recipient test inbox [{gmail_user}]: ").strip()
        test_inbox = entered_inbox or gmail_user

    if not gmail_user or not app_password:
        raise SystemExit("Gmail address and App Password are required.")

    print("[1/4] Verifying live SMTP (smtp.gmail.com:587) & IMAP (imap.gmail.com:993) login...")
    _verify_gmail_auth(gmail_user, app_password)
    print("[OK] Gmail SMTP + IMAP authentication succeeded!")

    print("[2/4] Updating local gitignored .env for real Gmail...")
    _update_env_file(
        ENV_PATH,
        {
            "SMTP_HOST": "smtp.gmail.com",
            "SMTP_PORT": "587",
            "IMAP_HOST": "imap.gmail.com",
            "IMAP_PORT": "993",
            "GMAIL_USER": gmail_user,
            "GMAIL_APP_PASSWORD": app_password,
            "TEST_INBOX_EMAIL": test_inbox,
            "TEST_INBOX_IMAP_USER": "",
            "TEST_INBOX_APP_PASSWORD": "",
        },
    )

    print("[3/4] Importing real Gmail SMTP credential into Docker n8n container...")
    _sync_n8n_smtp_credential(gmail_user, app_password)

    print("[4/4] Recreating Docker containers so n8n, backend & UI pick up Gmail config...")
    subprocess.run(
        ["docker", "compose", "up", "-d", "--force-recreate", "--wait"],
        cwd=str(ROOT),
        check=True,
    )
    print(f"\n[DONE] Real Gmail delivery active ({gmail_user} -> {test_inbox}).")


if __name__ == "__main__":
    main()
