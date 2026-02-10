"""KAIST 도서관 프록시 세션 관리

KAIST 도서관(library.kaist.ac.kr) 로그인 후 EZProxy 세션을 유지하여
IEEE Xplore 등 구독 데이터베이스에 접근합니다.

로그인 방식:
1. httpx 직접 폼 로그인 (1차 시도, 가볍고 빠름)
2. Playwright 헤드리스 브라우저 (2차 폴백, JS/SSO 대응)

세션 유지 전략:
- 쿠키 디스크 영속화 (서버 재시작 시 복원)
- 주기적 health check
- 자동 재인증 (지수 백오프)
"""

import json
import logging
import os
import re
import stat
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Union

import httpx

logger = logging.getLogger("paper-writer-mcp")

# 기본 쿠키 저장 경로
DEFAULT_COOKIE_PATH = Path.home() / ".config" / "paper_writer" / "kaist_cookies.json"

# KAIST 도서관 URL
KAIST_LOGIN_URL = "https://library.kaist.ac.kr/cert/login.do"
KAIST_LIBRARY_BASE = "https://library.kaist.ac.kr"

# EZProxy 기반 IEEE Xplore URL
IEEE_PROXY_BASE = "https://ieeexplore-ieee-org.libra.kaist.ac.kr"
IEEE_PROXY_HOME = f"{IEEE_PROXY_BASE}/Xplore/home.jsp"


class KAISTAuthenticationError(Exception):
    """KAIST 도서관 인증 실패"""


class KAISTSessionExpiredError(Exception):
    """KAIST 도서관 세션 만료"""


class PlaywrightNotInstalledError(Exception):
    """Playwright 미설치"""


class KAISTSessionManager:
    """KAIST 도서관 프록시 세션 관리자

    httpx 기반 폼 로그인을 1차로 시도하고,
    실패 시 Playwright 헤드리스 브라우저를 폴백으로 사용합니다.
    """

    def __init__(
        self,
        username: str,
        password: str,
        cookie_path: Optional[str] = None,
        session_max_age_hours: int = 12,
    ):
        self.username = username
        self.password = password
        self.cookie_path = Path(cookie_path) if cookie_path else DEFAULT_COOKIE_PATH
        self.session_max_age = timedelta(hours=session_max_age_hours)

        # 현재 세션의 httpx 클라이언트 (쿠키 포함)
        self._client: Optional[httpx.Client] = None
        self._login_attempts = 0
        self._max_login_attempts = 3
        self._lock = threading.Lock()

    def ensure_session(self) -> httpx.Client:
        """유효한 세션이 있는 httpx.Client를 반환합니다.

        1. 기존 클라이언트가 있고 유효하면 그대로 반환
        2. 디스크에서 쿠키 복원 시도
        3. 실패 시 새로 로그인

        Returns:
            인증된 httpx.Client

        Raises:
            KAISTAuthenticationError: 인증 실패 시
        """
        with self._lock:
            # 기존 클라이언트가 유효하면 바로 반환
            if self._client and self.is_session_valid():
                return self._client

            # 디스크에서 쿠키 복원 시도
            cookies = self._load_cookies()
            if cookies is not None:
                self._client = self._create_client_with_cookies(cookies)
                if self.is_session_valid():
                    logger.info("KAIST 세션 복원 성공 (디스크 쿠키)")
                    return self._client
                logger.info("디스크 쿠키가 만료됨, 재로그인 필요")

            # 새로 로그인
            self._login_with_retry()
            return self._client

    def login(self) -> bool:
        """KAIST 도서관에 로그인합니다.

        1차: httpx 직접 폼 로그인
        2차: Playwright 헤드리스 브라우저 (1차 실패 시)

        Returns:
            로그인 성공 여부
        """
        # 1차: httpx 직접 로그인
        logger.info("KAIST 로그인 시도 (httpx)")
        if self._login_httpx():
            logger.info("KAIST httpx 로그인 성공")
            return True

        # 2차: Playwright 폴백
        logger.info("httpx 로그인 실패, Playwright 폴백 시도")
        if self._login_playwright():
            logger.info("KAIST Playwright 로그인 성공")
            return True

        return False

    def is_session_valid(self) -> bool:
        """현재 세션이 유효한지 health check합니다.

        IEEE Xplore 프록시 페이지에 접근하여 로그인 상태를 확인합니다.
        """
        if not self._client:
            return False

        try:
            response = self._client.get(
                IEEE_PROXY_HOME,
                follow_redirects=False,
                timeout=15.0,
            )

            # 200이면 유효, 3xx 리다이렉트(로그인 페이지)면 무효
            if response.status_code == 200:
                return True

            # 리다이렉트가 로그인 페이지가 아닌 경우 (정상적인 리다이렉트)
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location", "")
                # 로그인 페이지로의 리다이렉트는 세션 만료
                if "login" in location.lower() or "cert" in location.lower():
                    return False
                # IEEE Xplore 내부 리다이렉트는 정상
                if "ieeexplore" in location.lower() or "libra.kaist" in location.lower():
                    return True

            return False
        except (httpx.HTTPError, httpx.TimeoutException):
            return False

    def invalidate(self):
        """세션을 무효화하고 쿠키를 삭제합니다."""
        if self._client:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

        # 디스크 쿠키 삭제
        if self.cookie_path.exists():
            try:
                self.cookie_path.unlink()
            except OSError:
                pass

        logger.info("KAIST 세션 무효화 완료")

    def import_cookies_from_browser(
        self,
        cookie_string: Optional[str] = None,
        cookie_file: Optional[str] = None,
    ) -> bool:
        """브라우저에서 복사한 쿠키를 수동 임포트.

        자동 로그인이 실패하는 경우(CAPTCHA, MFA, 페이지 구조 변경) 복구 방법으로 사용.

        사용법 1: 브라우저 DevTools > Application > Cookies 에서 Cookie 헤더 복사
        사용법 2: 'EditThisCookie' 등 확장으로 JSON 내보내기

        Args:
            cookie_string: "name1=val1; name2=val2" 형식의 Cookie 헤더 문자열
            cookie_file: JSON 쿠키 파일 경로 (리스트 형식)

        Returns:
            임포트 성공 여부
        """
        rich_cookies: list[dict] = []

        if cookie_string:
            # "name1=val1; name2=val2" 형식 파싱
            for pair in cookie_string.split(";"):
                pair = pair.strip()
                if "=" not in pair:
                    continue
                name, value = pair.split("=", 1)
                rich_cookies.append({
                    "name": name.strip(),
                    "value": value.strip(),
                    "domain": ".kaist.ac.kr",
                    "path": "/",
                    "secure": True,
                })

        elif cookie_file:
            file_path = Path(cookie_file)
            if not file_path.exists():
                logger.warning(f"쿠키 파일을 찾을 수 없음: {cookie_file}")
                return False
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    # EditThisCookie JSON 형식 등
                    for c in data:
                        if isinstance(c, dict) and "name" in c and "value" in c:
                            rich_cookies.append({
                                "name": c["name"],
                                "value": c["value"],
                                "domain": c.get("domain", ".kaist.ac.kr"),
                                "path": c.get("path", "/"),
                                "secure": c.get("secure", False),
                                "httpOnly": c.get("httpOnly", False),
                            })
                elif isinstance(data, dict):
                    # flat dict 형식 {"name": "value", ...}
                    for name, value in data.items():
                        rich_cookies.append({
                            "name": name,
                            "value": str(value),
                            "domain": ".kaist.ac.kr",
                            "path": "/",
                            "secure": True,
                        })
            except Exception as e:
                logger.warning(f"쿠키 파일 파싱 실패: {type(e).__name__}")
                logger.debug(f"쿠키 파일 파싱 상세 오류: {e}")
                return False
        else:
            logger.warning("cookie_string 또는 cookie_file 중 하나를 지정해야 합니다")
            return False

        if not rich_cookies:
            logger.warning("임포트할 쿠키가 없습니다")
            return False

        self._save_cookies(rich_cookies)
        self._client = self._create_client_with_cookies(rich_cookies)
        logger.info(f"쿠키 수동 임포트 완료: {len(rich_cookies)}개")
        return True

    def _login_with_retry(self):
        """지수 백오프로 로그인을 재시도합니다."""
        backoff_times = [1, 3, 9]

        for attempt in range(self._max_login_attempts):
            if self.login():
                self._login_attempts = 0
                return

            if attempt < self._max_login_attempts - 1:
                wait = backoff_times[attempt]
                logger.warning(f"KAIST 로그인 실패 ({attempt + 1}/{self._max_login_attempts}), {wait}초 후 재시도")
                time.sleep(wait)

        raise KAISTAuthenticationError(
            f"KAIST 도서관 로그인 {self._max_login_attempts}회 실패. "
            "자격증명을 확인하세요 (config.yaml의 kaist.username/password 또는 "
            "환경변수 KAIST_USERNAME/KAIST_PASSWORD)"
        )

    # ──────────────────────────────────────────────
    # httpx 기반 폼 로그인
    # ──────────────────────────────────────────────

    def _login_httpx(self) -> bool:
        """httpx로 직접 폼 로그인을 시도합니다."""
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            logger.warning("beautifulsoup4 미설치, httpx 로그인 건너뜀")
            return False

        client = None
        try:
            client = httpx.Client(
                timeout=30.0,
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                },
            )

            # 1. 로그인 페이지 GET → 폼 구조 파싱
            login_page = client.get(KAIST_LOGIN_URL)
            login_page.raise_for_status()

            soup = BeautifulSoup(login_page.text, "html.parser")

            # 로그인 폼 탐색: id/class 기반 → password 필드 기반 → 첫 번째 폼
            form = (
                soup.find("form", {"id": re.compile(r"login", re.I)})
                or soup.find("form", {"class": re.compile(r"login", re.I)})
                or soup.find("form", {"action": re.compile(r"login", re.I)})
            )
            if not form:
                for f in soup.find_all("form"):
                    if f.find("input", {"type": "password"}):
                        form = f
                        break
            if not form:
                form = soup.find("form")
            if not form:
                logger.warning("로그인 폼을 찾을 수 없음")
                return False

            # form action URL 추출
            action = form.get("action", "")
            if action and not action.startswith("http"):
                action = f"{KAIST_LIBRARY_BASE}{action}" if action.startswith("/") else f"{KAIST_LOGIN_URL}/{action}"

            if not action:
                action = KAIST_LOGIN_URL

            # 2. hidden 필드 + 사용자 입력 수집
            form_data = {}
            for inp in form.find_all("input"):
                name = inp.get("name")
                if not name:
                    continue
                input_type = inp.get("type", "text").lower()
                value = inp.get("value", "")

                if input_type == "hidden":
                    form_data[name] = value
                elif input_type == "password":
                    form_data[name] = self.password
                elif input_type in ("text", "email"):
                    # 사용자 ID 필드 추정
                    form_data[name] = self.username

            # 사용자명/비밀번호 필드를 못 찾은 경우 일반적인 필드명 시도
            common_user_fields = ["userId", "username", "id", "loginId", "user_id", "uid"]
            common_pass_fields = ["password", "passwd", "pwd", "userPw", "pw"]

            has_user = any(f in form_data and form_data[f] == self.username for f in form_data)
            has_pass = any(f in form_data and form_data[f] == self.password for f in form_data)

            if not has_user:
                for field_name in common_user_fields:
                    form_data[field_name] = self.username
                    break

            if not has_pass:
                for field_name in common_pass_fields:
                    form_data[field_name] = self.password
                    break

            # 3. POST 로그인 (Referer/Origin 헤더 포함)
            initial_cookies = dict(client.cookies)
            response = client.post(
                action,
                data=form_data,
                headers={"Referer": KAIST_LOGIN_URL, "Origin": KAIST_LIBRARY_BASE},
            )

            # 4. 로그인 성공 판정 — 다중 신호 종합
            final_url = str(response.url)
            signals = []
            signals.append("login" not in final_url.lower().split("?")[0])     # URL 변경
            signals.append(response.status_code == 200)                         # 200 OK
            signals.append("error" not in final_url.lower())                    # 에러 없음
            signals.append(len(dict(client.cookies)) > len(initial_cookies))    # 새 쿠키 발급
            # 응답 본문에서 실패 키워드 부재
            body_lower = response.text[:2000].lower()
            signals.append(not any(kw in body_lower for kw in ["실패", "fail", "invalid", "incorrect"]))

            login_success = sum(signals) >= 3

            if not login_success:
                logger.warning("KAIST 로그인 실패 (인증 오류)")
                return False

            # 5. EZProxy 세션 확보 — IEEE 프록시 페이지 접근
            proxy_response = client.get(IEEE_PROXY_HOME)
            if proxy_response.status_code not in (200, 301, 302):
                logger.warning(f"EZProxy 세션 확보 실패: HTTP {proxy_response.status_code}")
                return False

            # 프록시 쿠키 존재 확인
            proxy_cookie_names = dict(client.cookies)
            has_proxy_cookie = any(
                "ezproxy" in name.lower() or "libra" in name.lower() or "proxy" in name.lower()
                for name in proxy_cookie_names
            )
            if not has_proxy_cookie:
                logger.warning("EZProxy 세션 쿠키를 확인할 수 없음 (계속 진행)")

            # 쿠키를 속성 포함 리스트로 추출
            rich_cookies = []
            for cookie in client.cookies.jar:
                rich_cookies.append({
                    "name": cookie.name,
                    "value": cookie.value,
                    "domain": cookie.domain,
                    "path": cookie.path,
                    "secure": cookie.secure,
                })

            if rich_cookies:
                self._save_cookies(rich_cookies)
                self._client = client
                client = None  # 소유권 이전, finally에서 닫지 않음
                return True

            return False

        except Exception as e:
            logger.warning(f"httpx 로그인 중 오류: {type(e).__name__}")
            logger.debug(f"httpx 로그인 상세 오류: {e}")
            return False
        finally:
            if client is not None:
                client.close()

    # ──────────────────────────────────────────────
    # Playwright 기반 브라우저 로그인
    # ──────────────────────────────────────────────

    def _login_playwright(self) -> bool:
        """Playwright 헤드리스 브라우저로 로그인합니다."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            logger.warning(
                "Playwright 미설치. 설치 방법: "
                "pip install playwright && playwright install chromium"
            )
            return False

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                )
                page = context.new_page()

                # 1. 로그인 페이지 이동
                page.goto(KAIST_LOGIN_URL, wait_until="networkidle", timeout=30000)

                # 2. 사용자명 입력 — 여러 셀렉터 전략
                user_selectors = [
                    'input[name="userId"]',
                    'input[name="username"]',
                    'input[name="id"]',
                    'input[name="loginId"]',
                    'input[name="user_id"]',
                    'input[type="text"]:not([type="hidden"])',
                    'input[type="email"]',
                ]
                user_filled = False
                for sel in user_selectors:
                    try:
                        el = page.query_selector(sel)
                        if el and el.is_visible():
                            el.fill(self.username)
                            user_filled = True
                            break
                    except Exception:
                        continue

                if not user_filled:
                    logger.warning("사용자명 입력 필드를 찾을 수 없음")
                    browser.close()
                    return False

                # 3. 비밀번호 입력
                pass_selectors = [
                    'input[name="password"]',
                    'input[name="passwd"]',
                    'input[name="pwd"]',
                    'input[name="userPw"]',
                    'input[type="password"]',
                ]
                pass_filled = False
                for sel in pass_selectors:
                    try:
                        el = page.query_selector(sel)
                        if el and el.is_visible():
                            el.fill(self.password)
                            pass_filled = True
                            break
                    except Exception:
                        continue

                if not pass_filled:
                    logger.warning("비밀번호 입력 필드를 찾을 수 없음")
                    browser.close()
                    return False

                # 4. 폼 제출
                submit_selectors = [
                    'button[type="submit"]',
                    'input[type="submit"]',
                    'button:has-text("로그인")',
                    'button:has-text("Login")',
                    'a:has-text("로그인")',
                    '.btn-login',
                    '#loginBtn',
                ]
                submitted = False
                for sel in submit_selectors:
                    try:
                        el = page.query_selector(sel)
                        if el and el.is_visible():
                            el.click()
                            submitted = True
                            break
                    except Exception:
                        continue

                if not submitted:
                    # Enter 키로 제출 시도
                    page.keyboard.press("Enter")

                # 5. 네비게이션 완료 대기
                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    # 타임아웃이어도 계속 진행
                    pass

                # 6. 로그인 성공 확인
                current_url = page.url
                if "login" in current_url.lower() and "cert" in current_url.lower():
                    # 아직 로그인 페이지에 있으면 실패
                    logger.warning("Playwright 로그인 실패: 로그인 페이지에서 벗어나지 못함")
                    browser.close()
                    return False

                # 7. IEEE 프록시 페이지 접근하여 EZProxy 쿠키 확보
                try:
                    page.goto(IEEE_PROXY_HOME, wait_until="networkidle", timeout=30000)
                except Exception as e:
                    logger.warning(f"EZProxy 페이지 접근 실패: {type(e).__name__}")
                    # 로그인 자체는 성공했으므로 계속 진행 (쿠키가 이미 있을 수 있음)

                # 8. 쿠키 추출 — 속성 완전 보존
                pw_cookies = context.cookies()
                if not pw_cookies:
                    logger.warning("쿠키를 추출할 수 없음")
                    browser.close()
                    return False

                rich_cookies = []
                for c in pw_cookies:
                    rich_cookies.append({
                        "name": c["name"],
                        "value": c["value"],
                        "domain": c.get("domain", ""),
                        "path": c.get("path", "/"),
                        "secure": c.get("secure", False),
                        "httpOnly": c.get("httpOnly", False),
                        "sameSite": c.get("sameSite", "Lax"),
                        "expires": c.get("expires", -1),
                    })

                # 쿠키 저장
                self._save_cookies(rich_cookies)

                # httpx 클라이언트 생성
                self._client = self._create_client_with_cookies(rich_cookies)

                browser.close()
                return True

        except Exception as e:
            logger.warning(f"Playwright 로그인 중 오류: {type(e).__name__}")
            logger.debug(f"Playwright 로그인 상세 오류: {e}")
            return False

    # ──────────────────────────────────────────────
    # 쿠키 영속화
    # ──────────────────────────────────────────────

    def _save_cookies(self, cookies: Union[list[dict], dict]):
        """쿠키를 디스크에 저장합니다.

        Args:
            cookies: 속성 포함 쿠키 리스트 또는 레거시 flat dict
        """
        try:
            self.cookie_path.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(self.cookie_path.parent, stat.S_IRWXU)  # 0700

            data = {
                "saved_at": datetime.now().isoformat(),
                "format": "rich",
                "cookies": cookies,
            }
            self.cookie_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.chmod(self.cookie_path, stat.S_IRUSR | stat.S_IWUSR)  # 0600

            logger.info(f"KAIST 쿠키 저장: {self.cookie_path}")
        except Exception as e:
            logger.warning(f"쿠키 저장 실패: {type(e).__name__}")
            logger.debug(f"쿠키 저장 상세 오류: {e}")

    def _load_cookies(self) -> Optional[list[dict]]:
        """디스크에서 쿠키를 로드합니다.

        Returns:
            속성 포함 쿠키 리스트, 또는 None (만료/미존재)
        """
        if not self.cookie_path.exists():
            return None

        try:
            data = json.loads(self.cookie_path.read_text(encoding="utf-8"))
            saved_at = datetime.fromisoformat(data["saved_at"])

            # 만료 확인
            if datetime.now() - saved_at > self.session_max_age:
                logger.info(f"쿠키 만료 ({self.session_max_age} 초과)")
                return None

            cookies = data.get("cookies")
            if not cookies:
                return None

            # 하위 호환: 기존 flat dict 형식 → rich 형식으로 마이그레이션
            if isinstance(cookies, dict):
                logger.info("레거시 쿠키 형식 감지, 마이그레이션 수행")
                rich_cookies = []
                for name, value in cookies.items():
                    rich_cookies.append({
                        "name": name,
                        "value": str(value),
                        "domain": ".kaist.ac.kr",
                        "path": "/",
                        "secure": True,
                    })
                return rich_cookies

            return cookies
        except Exception as e:
            logger.warning(f"쿠키 로드 실패: {type(e).__name__}")
            logger.debug(f"쿠키 로드 상세 오류: {e}")
            return None

    def _create_client_with_cookies(self, cookies: Union[list[dict], dict]) -> httpx.Client:
        """쿠키가 설정된 httpx.Client를 생성합니다.

        Args:
            cookies: 속성 포함 쿠키 리스트 또는 레거시 flat dict
        """
        client = httpx.Client(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
        )

        if isinstance(cookies, list):
            for c in cookies:
                client.cookies.set(
                    c["name"],
                    c["value"],
                    domain=c.get("domain", ""),
                    path=c.get("path", "/"),
                )
        else:
            # 레거시 flat dict 폴백
            for name, value in cookies.items():
                client.cookies.set(name, value)

        return client

    def __del__(self):
        """클라이언트 정리"""
        if self._client:
            try:
                self._client.close()
            except Exception:
                pass
