import hashlib
import json
import time
import urllib.error
import urllib.request
import uuid

from extensions import config, log
from libs.ResponseLib import ApiError

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/avif", "image/gif"}
MAX_BYTES = 10 * 1024 * 1024


class CloudinaryFileUpload:
    def _signature(self, params: dict) -> str:
        joined = "&".join(f"{k}={params[k]}" for k in sorted(params))
        return hashlib.sha1((joined + config.CLOUDINARY_API_SECRET).encode("utf-8")).hexdigest()

    def _multipart(self, fields: dict, file_name: str, content_type: str, data: bytes) -> tuple[bytes, str]:
        boundary = uuid.uuid4().hex
        parts = []
        for key, value in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode("utf-8"))
        safe_name = "".join(ch for ch in file_name if ch.isalnum() or ch in "._-")[:80] or "image"
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{safe_name}"\r\n'
                     f"Content-Type: {content_type}\r\n\r\n".encode("utf-8") + data + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        return b"".join(parts), f"multipart/form-data; boundary={boundary}"

    def is_configured(self) -> bool:
        return bool(config.CLOUDINARY_CLOUD_NAME and config.CLOUDINARY_API_KEY and config.CLOUDINARY_API_SECRET)

    def upload(self, file_name: str, content_type: str, data: bytes) -> dict:
        if not self.is_configured():
            raise ApiError(503, "Picture uploads aren't set up yet. Add the Cloudinary keys to the API's .env file.")
        if content_type not in ALLOWED_TYPES:
            raise ApiError(400, "Upload a JPEG, PNG, WebP, AVIF or GIF picture.", {"file": "That file type isn't allowed."})
        if not data:
            raise ApiError(400, "The file is empty.", {"file": "Pick a picture."})
        if len(data) > MAX_BYTES:
            raise ApiError(413, "Pictures can be up to 10 MB.", {"file": "That picture is too large."})
        params = {"timestamp": str(int(time.time()))}
        if config.CLOUDINARY_FOLDER:
            params["folder"] = config.CLOUDINARY_FOLDER
        fields = {**params, "api_key": config.CLOUDINARY_API_KEY, "signature": self._signature(params)}
        payload, header = self._multipart(fields, file_name, content_type, data)
        req = urllib.request.Request(
            f"https://api.cloudinary.com/v1_1/{config.CLOUDINARY_CLOUD_NAME}/image/upload",
            data=payload, method="POST", headers={"Content-Type": header})
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                answer = json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            log.warning("Cloudinary refused an upload: %s %s", e.code, e.read()[:300])
            raise ApiError(502, "Cloudinary didn't accept that picture. Check the keys in .env and try again.")
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            log.warning("Cloudinary upload failed: %s", e)
            raise ApiError(502, "The picture couldn't be uploaded right now. Please try again.")
        url = answer.get("secure_url")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise ApiError(502, "Cloudinary didn't send back a picture address.")
        return {"url": url, "width": answer.get("width"), "height": answer.get("height")}
