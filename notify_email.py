#!/usr/bin/env python3
"""Send styled email notifications via SMTP.

Reads from environment:
  SMTP_HOST        e.g. smtp.hostinger.com
  SMTP_PORT        e.g. 465 (SSL) or 587 (STARTTLS)
  SMTP_USER        e.g. alerts@yourdomain.com
  SMTP_PASSWORD    mailbox password (never logged)
  SMTP_FROM_EMAIL  defaults to SMTP_USER
  NOTIFY_TO        recipient email address
"""

from __future__ import annotations

import argparse
import html
import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

LEVEL_COLORS = {
    "info": ("#0ea5e9", "#f0f9ff", "UPDATE"),
    "success": ("#10b981", "#ecfdf5", "LIVE"),
    "warn": ("#f59e0b", "#fffbeb", "ACTION NEEDED"),
    "error": ("#ef4444", "#fef2f2", "ALERT"),
}


def send_email(subject: str, body: str, level: str = "info", to_addr: str | None = None) -> bool:
    host = os.environ.get("SMTP_HOST", "").strip()
    port = int(os.environ.get("SMTP_PORT", "465").strip() or "465")
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "")
    from_addr = os.environ.get("SMTP_FROM_EMAIL", user).strip() or user
    recipient = (to_addr or os.environ.get("NOTIFY_TO", "")).strip()

    if not (host and user and password and recipient):
        print("[EMAIL] SKIP missing SMTP_HOST/SMTP_USER/SMTP_PASSWORD/NOTIFY_TO")
        return False

    accent, bg, badge = LEVEL_COLORS.get(level, LEVEL_COLORS["info"])
    escaped_subject = html.escape(subject)
    escaped_body = html.escape(body).replace("\n", "<br>")

    html_content = f"""<!doctype html>
<html>
  <body style="margin:0;padding:24px;background:#0f172a;font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#e2e8f0;">
    <div style="max-width:600px;margin:0 auto;background:#1e293b;border-radius:14px;overflow:hidden;border:1px solid #334155;">
      <div style="padding:18px 24px;border-bottom:1px solid #334155;background:#0b1120;">
        <span style="display:inline-block;padding:4px 10px;border-radius:999px;background:{bg};color:{accent};font-size:11px;font-weight:700;letter-spacing:.06em;">{badge}</span>
        <h2 style="margin:10px 0 0;font-size:18px;line-height:1.35;color:#f8fafc;">{escaped_subject}</h2>
      </div>
      <div style="padding:20px 24px;font-size:14px;line-height:1.65;color:#cbd5e1;">
        {escaped_body}
      </div>
      <div style="padding:12px 24px;background:#0b1120;border-top:1px solid #334155;font-size:12px;color:#64748b;">
        Sent automatically by open-reels-engine via {html.escape(from_addr)}
      </div>
    </div>
  </body>
</html>"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Open Reels Engine <{from_addr}>"
    msg["To"] = recipient
    msg.attach(MIMEText(body, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=20) as smtp:
            smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=20) as smtp:
            smtp.starttls(context=ctx)
            smtp.login(user, password)
            smtp.send_message(msg)

    print(f"EMAIL_SENT_OK to={recipient} subject={subject!r}")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description="Send SMTP notification email")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body", default=None)
    ap.add_argument("--body-file", type=Path, default=None)
    ap.add_argument("--level", choices=list(LEVEL_COLORS.keys()), default="info")
    ap.add_argument("--to", default=None)
    args = ap.parse_args()

    if args.body_file:
        text = args.body_file.read_text(encoding="utf-8")
    elif args.body is not None:
        text = args.body
    else:
        raise SystemExit("Provide --body or --body-file")

    ok = send_email(args.subject, text, level=args.level, to_addr=args.to)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
