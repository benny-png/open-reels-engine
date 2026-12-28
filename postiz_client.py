#!/usr/bin/env python3
"""Postiz Public API client for scheduling Reels and fetching Reel analytics.

Environment variables:
  POSTIZ_BASE_URL  e.g. https://postiz.yourdomain.com (or http://127.0.0.1:4007)
  POSTIZ_API_KEY   API key from Postiz -> Settings -> Public API
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests


class PostizClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self.base_url = (base_url or os.environ.get("POSTIZ_BASE_URL", "http://127.0.0.1:4007")).rstrip("/")
        self.api_key = api_key or os.environ.get("POSTIZ_API_KEY", "")
        if not self.api_key:
            raise ValueError("Missing POSTIZ_API_KEY environment variable.")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": self.api_key,
                "User-Agent": "PostizClient/1.0",
            }
        )

    def _url(self, path: str) -> str:
        return f"{self.base_url}/api/public/v1{path}"

    def list_integrations(self) -> list[dict[str, Any]]:
        r = self.session.get(self._url("/integrations"), timeout=30)
        r.raise_for_status()
        return r.json()

    def upload_media(self, file_path: Path) -> dict[str, Any]:
        mime = "video/mp4" if file_path.suffix.lower() == ".mp4" else "application/octet-stream"
        with file_path.open("rb") as f:
            r = self.session.post(
                self._url("/upload"),
                files={"file": (file_path.name, f, mime)},
                timeout=300,
            )
        r.raise_for_status()
        return r.json()

    def schedule_post(
        self,
        integration_id: str,
        video_path: Path,
        caption: str,
        provider: str = "instagram",
        title: str | None = None,
        visibility: str = "public",
        publish_at_iso: str | None = None,
        post_type: str = "schedule",
        tiktok_method: str = "UPLOAD",
    ) -> dict[str, Any]:
        uploaded = self.upload_media(video_path)
        media_id = uploaded.get("id")
        media_path = uploaded.get("path")
        if not media_id or not media_path:
            raise RuntimeError(f"Unexpected upload response: {uploaded}")

        if provider == "youtube":
            safe_title = (title or caption.splitlines()[0]).strip()[:100]
            if not safe_title:
                safe_title = "AI Build Short"
            settings: dict[str, Any] = {
                "__type": "youtube",
                "title": safe_title,
                "type": visibility,
                "selfDeclaredMadeForKids": "no",
            }
        elif provider == "instagram":
            settings = {"__type": "instagram", "post_type": "post"}
        elif provider == "tiktok":
            privacy_map = {
                "public": "PUBLIC_TO_EVERYONE",
                "private": "SELF_ONLY",
                "unlisted": "SELF_ONLY",
            }
            safe_title = (title or caption.splitlines()[0]).strip()[:90]
            settings = {
                "__type": "tiktok",
                "title": safe_title,
                "privacy_level": privacy_map.get(visibility, "SELF_ONLY"),
                "duet": True,
                "stitch": True,
                "comment": True,
                "autoAddMusic": "no",
                "brand_content_toggle": False,
                "brand_organic_toggle": False,
                "content_posting_method": tiktok_method,
            }
        else:
            settings = {"__type": provider}

        when = publish_at_iso or (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        payload = {
            "type": post_type,  # "now" | "schedule" | "draft"
            "date": when,
            "shortLink": False,
            "tags": [],
            "posts": [
                {
                    "integration": {"id": integration_id},
                    "value": [
                        {
                            "content": caption,
                            "image": [{"id": media_id, "path": media_path}],
                        }
                    ],
                    "settings": settings,
                }
            ],
        }
        r = self.session.post(self._url("/posts"), json=payload, timeout=60)
        if not r.ok:
            raise RuntimeError(f"Postiz API error {r.status_code}: {r.text}")
        return r.json()

    def schedule_instagram_reel(
        self,
        integration_id: str,
        video_path: Path,
        caption: str,
        publish_at_iso: str | None = None,
        post_type: str = "schedule",
    ) -> dict[str, Any]:
        return self.schedule_post(
            integration_id=integration_id,
            video_path=video_path,
            caption=caption,
            provider="instagram",
            publish_at_iso=publish_at_iso,
            post_type=post_type,
        )

    def list_posts(self, start_iso: str, end_iso: str) -> Any:
        r = self.session.get(
            self._url("/posts"),
            params={"startDate": start_iso, "endDate": end_iso},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()

    def get_integration_analytics(self, integration_id: str, days: int = 7) -> Any:
        r = self.session.get(
            self._url(f"/analytics/{integration_id}"),
            params={"date": days},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()


def main() -> None:
    ap = argparse.ArgumentParser(description="Postiz Public API CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("integrations", help="List connected social channels")

    p_sched = sub.add_parser("schedule", help="Upload and schedule a video post")
    p_sched.add_argument("--integration-id", required=True)
    p_sched.add_argument("--video", type=Path, required=True)
    p_sched.add_argument("--caption-file", type=Path, required=True)
    p_sched.add_argument("--provider", choices=["instagram", "youtube", "tiktok"], default="instagram")
    p_sched.add_argument("--title", default=None, help="Title (required for YouTube, <=100 chars)")
    p_sched.add_argument("--visibility", choices=["public", "private", "unlisted"], default="unlisted")
    p_sched.add_argument("--date", default=None, help="ISO-8601 UTC timestamp")
    p_sched.add_argument("--mode", choices=["now", "schedule", "draft"], default="draft")
    p_sched.add_argument(
        "--tiktok-method",
        choices=["UPLOAD", "DIRECT_POST"],
        default="UPLOAD",
        help="TikTok posting method (UPLOAD sends draft to app inbox; DIRECT_POST needs app audit)",
    )

    p_posts = sub.add_parser("posts", help="List scheduled/draft posts")
    p_posts.add_argument("--days-back", type=int, default=7)
    p_posts.add_argument("--days-ahead", type=int, default=30)

    p_ana = sub.add_parser("analytics", help="Fetch analytics for an integration")
    p_ana.add_argument("--integration-id", required=True)
    p_ana.add_argument("--days", type=int, default=7)

    args = ap.parse_args()
    client = PostizClient()

    if args.cmd == "integrations":
        print(json.dumps(client.list_integrations(), indent=2))
    elif args.cmd == "schedule":
        caption = args.caption_file.read_text(encoding="utf-8").strip()
        res = client.schedule_post(
            integration_id=args.integration_id,
            video_path=args.video,
            caption=caption,
            provider=args.provider,
            title=args.title,
            visibility=args.visibility,
            publish_at_iso=args.date,
            post_type=args.mode,
            tiktok_method=args.tiktok_method,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "posts":
        now = datetime.now(timezone.utc)
        start = (now - timedelta(days=args.days_back)).isoformat()
        end = (now + timedelta(days=args.days_ahead)).isoformat()
        print(json.dumps(client.list_posts(start, end), indent=2))
    elif args.cmd == "analytics":
        print(json.dumps(client.get_integration_analytics(args.integration_id, args.days), indent=2))


if __name__ == "__main__":
    main()
