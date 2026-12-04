"""Envoi des candidatures par SMTP (Gmail : mot de passe d'application).

Variables : SMTP_HOST (défaut smtp.gmail.com), SMTP_PORT (465), SMTP_USER, SMTP_PASSWORD,
JOBPILOT_EMAIL (expéditeur), JOBPILOT_BCC_SELF=1 (copie à soi-même, défaut).
"""
from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path


def configured() -> bool:
    return bool(os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASSWORD"))


def build_message(to: str, subject: str, body: str, signature: str, attachments: list[Path]) -> EmailMessage:
    sender = os.environ.get("JOBPILOT_EMAIL") or os.environ.get("SMTP_USER", "")
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    if os.environ.get("JOBPILOT_BCC_SELF", "1") == "1" and sender:
        msg["Bcc"] = sender
    msg.set_content(f"{body.rstrip()}\n\n{signature}")
    for p in attachments:
        msg.add_attachment(Path(p).read_bytes(), maintype="application", subtype="pdf", filename=Path(p).name)
    return msg


def send(msg: EmailMessage) -> None:
    if not configured():
        raise RuntimeError("SMTP non configuré (SMTP_USER / SMTP_PASSWORD)")
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=30) as s:
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as s:
            s.starttls(context=ctx)
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            s.send_message(msg)
