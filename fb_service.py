
import threading
import time
import re
import requests
import json
import os
import random
import logging

from datetime import datetime
from typing import Optional, Dict, Union, List

logger = logging.getLogger(__name__)

UA_KIWI = [
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.6422.113 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Samsung Galaxy S23) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.179 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; OnePlus 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.6422.76 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Xiaomi 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.171 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Samsung Galaxy S24) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.6422.72 Mobile Safari/537.36",
]

UA_VIA = [
    "Mozilla/5.0 (Linux; Android 12; Redmi Note 11) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0.6099.230 Mobile Safari/537.36 Via/5.3.1",
    "Mozilla/5.0 (Linux; Android 13; Samsung Galaxy A34) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/121.0.6167.164 Mobile Safari/537.36 Via/5.4.0",
    "Mozilla/5.0 (Linux; Android 14; Poco X6 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/122.0.6261.119 Mobile Safari/537.36 Via/5.5.0",
    "Mozilla/5.0 (Linux; Android 13; Vivo V29) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/121.0.6167.178 Mobile Safari/537.36 Via/5.4.2",
    "Mozilla/5.0 (Linux; Android 14; Realme GT 5) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/122.0.6261.112 Mobile Safari/537.36 Via/5.5.1",
]

USER_AGENTS = UA_KIWI + UA_VIA

class Messenger:
    def __init__(self, cookie: str):
        self.cookie = cookie
        self.user_id = self._extract_uid()
        self.user_agent = random.choice(USER_AGENTS)
        self.fb_dtsg: Optional[str] = None
        self.init_params()

    def _extract_uid(self) -> str:
        m = re.search(r"c_user=(\d+)", self.cookie)
        if not m:
            raise ValueError("Cookie không hợp lệ (thiếu c_user)")
        return m.group(1)

    def init_params(self):
        headers = {
            "Cookie": self.cookie,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        }
        match = None
        try:
            r = requests.get("https://www.facebook.com", headers=headers, timeout=15)
            match = re.search(r'"token":"(.*?)"', r.text)

            if not match:
                r = requests.get("https://mbasic.facebook.com", headers=headers, timeout=15)
                match = re.search(r'name="fb_dtsg" value="(.*?)"', r.text)

            if not match:
                r = requests.get("https://m.facebook.com", headers=headers, timeout=15)
                match = re.search(r'name="fb_dtsg" value="(.*?)"', r.text)

        except Exception as e:
            raise ConnectionError(f"Lỗi kết nối Facebook: {e}")

        if match:
            self.fb_dtsg = match.group(1)
        else:
            raise RuntimeError("Không lấy được fb_dtsg – Cookie có thể đã die hoặc bị checkpoint")

    def gui_tn(self, recipient_id: str, message: str, max_retries: int = 3) -> dict:
        """Gửi tin nhắn – port y chang method gui_tn trong bot.py."""
        for attempt in range(max_retries):
            timestamp = int(time.time() * 1000)
            data = {
                "thread_fbid": recipient_id,
                "action_type": "ma-type:user-generated-message",
                "body": message,
                "client": "mercury",
                "author": f"fbid:{self.user_id}",
                "timestamp": timestamp,
                "source": "source:chat:web",
                "offline_threading_id": str(timestamp),
                "message_id": str(timestamp),
                "ephemeral_ttl_mode": "",
                "__user": self.user_id,
                "__a": "1",
                "__req": "1b",
                "__rev": "1015919737",
                "fb_dtsg": self.fb_dtsg,
            }
            headers = {
                "Cookie": self.cookie,
                "User-Agent": self.user_agent,
                "Accept": "*/*",
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": "https://www.facebook.com",
                "Referer": f"https://www.facebook.com/messages/t/{recipient_id}",
                "Host": "www.facebook.com",
                "Sec-Fetch-Site": "same-origin",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Dest": "empty",
            }
            try:
                res = requests.post(
                    "https://www.facebook.com/messaging/send/",
                    data=data,
                    headers=headers,
                    timeout=20,
                )
                if res.status_code != 200:
                    return {"success": False, "error": f"HTTP {res.status_code}"}

                # Xử lý response dạng FB (có prefix "for (;;);")
                if "for (;;);" in res.text:
                    clean = res.text.replace("for (;;);", "")
                    try:
                        result = json.loads(clean)
                        if "error" in result:
                            return {
                                "success": False,
                                "error": result.get("error"),
                                "error_description": result.get("errorDescription", ""),
                            }
                        return {"success": True, "message_id": str(timestamp)}
                    except json.JSONDecodeError:
                        pass

                return {"success": True, "message_id": str(timestamp)}

            except Exception as e:
                logger.warning(f"gui_tn attempt {attempt+1} failed: {e}")
                time.sleep(2)

        return {"success": False, "error": "MAX_RETRIES", "error_description": "Hết retry"}


class FBTaskService:
    def __init__(
        self,
        user_id: str,
        idbox: str,
        cookie: Union[str, list],
        delay: int,
        mode: str,
        content: Optional[str] = None,
        file_path: Optional[str] = None,
    ):
        self.user_id = user_id
        self.idbox = idbox
        self.cookies = [cookie] if isinstance(cookie, str) else cookie
        self.delay = max(1, int(delay))
        self.mode = mode
        self.content = content
        self.file_path = file_path

        self.is_running = False
        self.should_stop = False
        self.thread: Optional[threading.Thread] = None
        self.created_at = datetime.now()
        self.messages_sent = 0
        self.last_error: Optional[str] = None
        self.main_uid = self._extract_first_uid()
        
    def _extract_first_uid(self) -> Optional[str]:
        if not self.cookies: return None
        m = re.search(r"c_user=(\d+)", self.cookies[0])
        return m.group(1) if m else None

    def _load_messages(self) -> list:
        if self.mode == "text":
            return [self.content] if self.content else ["..."]

        # file / codelag: đọc từ đường dẫn được truyền vào
        path = self.file_path
        if self.mode == "codelag" and (not path or not os.path.exists(path)):
            default_paths = ["fb/codelag.txt", "codelag.txt"]
            for dp in default_paths:
                if os.path.exists(dp):
                    path = dp
                    break

        if path and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f if l.strip()]
                if lines:
                    return lines
            except Exception as e:
                self.last_error = f"Lỗi đọc file: {e}"

        if self.mode == "codelag":
            return ["𝔻𝔼𝔸𝔻𝕃𝕐 ℂ𝕆𝔻𝔼𝕃𝔸𝔾 💀" * 15]

        self.last_error = "File không tồn tại"
        return ["[no content]"]

    def _run_loop(self):
        self.is_running = True
        logger.info(f"Task [{self.mode}] started: user={self.user_id} idbox={self.idbox} with {len(self.cookies)} cookies")

        if not self.cookies:
            self.last_error = "Không có cookie để chạy!"
            self.is_running = False
            return

        messages = self._load_messages()
        msg_idx = 0
        cookie_idx = 0
        
        messengers_cache = {}

        while not self.should_stop:
            if not self.cookies:
                self.last_error = "Toàn bộ cookie đã chết hoặc bị xoá."
                break
                
            ck = self.cookies[cookie_idx % len(self.cookies)]
            
            if ck not in messengers_cache:
                try:
                    messengers_cache[ck] = Messenger(ck)
                except Exception as e:
                    logger.warning(f"Init messenger failed for a cookie: {e}")
                    self.cookies.remove(ck)
                    continue
            
            msgr = messengers_cache[ck]
            msg = messages[msg_idx % len(messages)]
            
            result = msgr.gui_tn(self.idbox, msg)

            if result.get("success"):
                self.messages_sent += 1
                self.last_error = None
            else:
                err = result.get("error_description") or result.get("error", "Unknown")
                self.last_error = f"Lỗi ({(msgr.user_id or '')[:5]}): {err}"
                logger.warning(f"Send failed: {err}")
                time.sleep(min(self.delay * 2, 60))

            msg_idx += 1
            cookie_idx += 1

            for _ in range(self.delay):
                if self.should_stop:
                    break
                time.sleep(1)

        self.is_running = False
        logger.info(f"Task [{self.mode}] stopped: sent={self.messages_sent}")

    def start(self):
        if self.is_running:
            return
        self.should_stop = False
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.should_stop = True

    def get_status(self) -> dict:
        uid_text = f"{self.main_uid} (+{len(self.cookies)-1} acc)" if len(self.cookies) > 1 else self.main_uid
        avatar_url = None
        if self.main_uid:
            avatar_url = (
                f"https://graph.facebook.com/{self.main_uid}/picture"
                f"?height=720&width=720"
                f"&access_token=6628568379|c1e620fa708a1d5696fb991c1bde5662"
            )

        uptime = int((datetime.now() - self.created_at).total_seconds())
        return {
            "is_running": self.is_running,
            "mode": self.mode,
            "idbox": self.idbox,
            "fb_uid": uid_text,
            "messages_sent": self.messages_sent,
            "last_error": self.last_error,
            "avatar_url": avatar_url,
            "uptime": uptime,
        }


class FBServiceManager:
    def __init__(self):
        self.tasks: Dict[str, FBTaskService] = {}

    def start_task(
        self,
        user_id: str,
        idbox: str,
        cookie: str,
        delay: int,
        mode: str,
        content: str = None,
        file_path: str = None,
    ):
        key = f"{user_id}_{idbox}_{mode}"
        if key in self.tasks and self.tasks[key].is_running:
            return False, "Task này cho ID Box này đang chạy rồi"

        task = FBTaskService(user_id, idbox, cookie, delay, mode, content, file_path)
        task.start()
        self.tasks[key] = task
        return True, "Đã bắt đầu task"

    def stop_task(self, user_id: str, idbox: str, mode: str) -> bool:
        key = f"{user_id}_{idbox}_{mode}"
        if key in self.tasks:
            self.tasks[key].stop()
            del self.tasks[key]
            return True
        return False

    def get_user_tasks(self, user_id: str) -> List[dict]:
        results = []
        to_clean = []
        for key, task in self.tasks.items():
            if not key.startswith(f"{user_id}_"):
                continue
            if not task.is_running and (datetime.now() - task.created_at).total_seconds() > 300:
                to_clean.append(key)
                continue
            results.append(task.get_status())

        for k in to_clean:
            del self.tasks[k]

        return results


fb_service = FBServiceManager()
