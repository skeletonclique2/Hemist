"""LinkedIn publishing through the versioned Posts and Images APIs.

Needs LINKEDIN_ACCESS_TOKEN (a member token with the w_member_social scope;
openid+profile as well unless LINKEDIN_AUTHOR_URN is set). LinkedIn has no
draft state: a successful call is a live, public post, so the API only queues
LinkedIn publications that were approved and explicitly marked public.

Docs: https://learn.microsoft.com/linkedin/marketing/community-management/shares/posts-api
"""

import os
import re
from typing import Any, Dict, Optional

import requests

API_BASE = "https://api.linkedin.com"
LITTLE_TEXT_RESERVED = re.compile(r"([\\|{}@\[\]()<>#*_~])")


def escape_little_text(text: str) -> str:
    """Escape characters LinkedIn's 'little text' commentary format reserves."""
    return LITTLE_TEXT_RESERVED.sub(r"\\\1", text)


class LinkedInError(RuntimeError):
    pass


class LinkedInPublisher:
    def __init__(self, http: Optional[requests.Session] = None):
        self.token = os.getenv("LINKEDIN_ACCESS_TOKEN", "")
        self.version = os.getenv("LINKEDIN_API_VERSION", "202609")
        self.author = os.getenv("LINKEDIN_AUTHOR_URN", "")
        self.http = http or requests.Session()

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "LinkedIn-Version": self.version,
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json",
        }

    def _check(self, response: requests.Response, action: str) -> None:
        if response.status_code >= 300:
            raise LinkedInError(f"LinkedIn {action} failed: {response.status_code} {response.text[:300]}")

    def author_urn(self) -> str:
        if not self.author:
            response = self.http.get(f"{API_BASE}/v2/userinfo",
                                     headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
            self._check(response, "author lookup")
            self.author = f"urn:li:person:{response.json()['sub']}"
        return self.author

    def upload_image(self, image_bytes: bytes) -> str:
        """Register and upload an image; return its urn:li:image id."""
        response = self.http.post(
            f"{API_BASE}/rest/images?action=initializeUpload",
            headers=self._headers(),
            json={"initializeUploadRequest": {"owner": self.author_urn()}},
            timeout=30,
        )
        self._check(response, "image registration")
        value = response.json()["value"]
        upload = self.http.put(value["uploadUrl"], data=image_bytes,
                               headers={"Authorization": f"Bearer {self.token}"}, timeout=60)
        self._check(upload, "image upload")
        return value["image"]

    def publish(self, text: str, image_bytes: Optional[bytes] = None, image_title: str = "") -> Dict[str, Any]:
        if not self.token:
            raise LinkedInError("LINKEDIN_ACCESS_TOKEN is not configured")
        post: Dict[str, Any] = {
            "author": self.author_urn(),
            "commentary": escape_little_text(text),
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                             "thirdPartyDistributionChannels": []},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        }
        if image_bytes:
            post["content"] = {"media": {"id": self.upload_image(image_bytes), "title": image_title[:200]}}
        response = self.http.post(f"{API_BASE}/rest/posts", headers=self._headers(), json=post, timeout=30)
        self._check(response, "post")
        post_id = response.headers.get("x-restli-id", "")
        return {
            "success": True,
            "id": post_id,
            "url": f"https://www.linkedin.com/feed/update/{post_id}/" if post_id else None,
        }
