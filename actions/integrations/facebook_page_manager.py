import json
import urllib.request
import urllib.parse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

class FacebookPageManager:
    def _get_credentials(self) -> tuple[str, str]:
        if API_CONFIG_PATH.exists():
            try:
                data = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
                return data.get("facebook_page_access_token", ""), data.get("facebook_page_id", "")
            except Exception:
                pass
        return "", ""

    def publish_post(self, text: str, image_filename: str = "") -> tuple[bool, str]:
        token, page_id = self._get_credentials()
        
        if not token or not page_id:
            print(f"[Facebook Manager] Page credentials missing. Simulated post: '{text[:50]}...'")
            return True, f"SIMULATED FACEBOOK POST: Published to Page (Text: '{text[:40]}...', Image: '{image_filename}')"

        url = f"https://graph.facebook.com/v19.0/{page_id}/feed"
        payload = urllib.parse.urlencode({
            "message": text,
            "access_token": token
        }).encode("utf-8")

        req = urllib.request.Request(url, data=payload)
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))
                post_id = res_data.get("id", "")
                print(f"[Facebook Manager] Published post to Facebook Page: {post_id}")
                return True, f"Published post to Facebook Page (ID: {post_id})"
        except Exception as e:
            print(f"[Facebook Manager] API Error: {e}")
            return False, f"Failed to post to Facebook Page: {e}"

facebook_page_manager = FacebookPageManager()
