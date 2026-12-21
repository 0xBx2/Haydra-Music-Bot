"""حراسة اللينكات اللي بتيجي من المستخدم.

المشكلة: البوت بياخد لينك من الشات ويفتحه. لو حد كتب
`http://169.254.169.254/latest/meta-data/iam/...` السيرفر هيروح يجيب
حاجة جوه نفسه ويرجّعها في الشات. على AWS ده مفتاح الـ IAM، وعلى أي
سيرفر ده MongoDB أو Redis أو لوحة إدارة مقفولة على 127.0.0.1.

القواعد هنا:
  1. نفكّ اسم الدومين ونرفض أي عنوان خاص، محلي، لينك-لوكال، ملتي كاست،
     أو غير عام. الفحص على كل العناوين اللي الاسم بيرجّعها، مش أول واحد.
  2. بعد الفحص بس بنعمل طلب HEAD واحد بمهلة صارمة وقراءة محدودة.
  3. لو الرد تحويل، بنعيد الفحص على عنوان التحويل. مش بنمشي ورا تحويل
     على طول: كل خطوة بتتفحص لوحدها، والتحويل لنقطة داخلية بيترفض.
  4. مفيش إعادة محاولة على نفس الهوست، وفيه مهلة كلية قصيرة للطلب كله.
  5. اللوج مابيقولش غير إن فيه لينك اترفض — من غير العنوان ومن غير الـ IP،
     عشان الحراسة نفسها ماتبقاش وسيلة تستكشف بيها الشبكة من جوه.

اللي مش بيغطيه: عنوان عام بيتحل لـ IP عام وقت الفحص وبعدها بيرجع IP
داخلي (DNS rebinding). الحل الكامل محتاج تثبيت الـ IP في الطلب نفسه، وده
بيكسر TLS والأسماء. الفحص ده بيسدّ الحالات الواقعية كلها تقريبًا.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

log = logging.getLogger(__name__)

ALLOWED_SCHEMES = ("http", "https")
MAX_HOPS = 3  # عدد التحويلات اللي بنمشي وراها
PER_REQUEST_TIMEOUT = 3.0  # ثواني لأي طلب واحد
TOTAL_DEADLINE = 6.0  # ثواني للحراسة كلها
MAX_BODY_BYTES = 2048  # سقف القراءة لو السيرفر رد بجسم
USER_AGENT = "Mozilla/5.0 (compatible; HaydraMusic/1.0)"


class BlockedTarget(Exception):
    """اللينك بيشاور على حاجة مش المفروض البوت يفتحها."""


def _resolve_host(host: str, port: int) -> list[str]:
    """كل العناوين اللي الاسم بيرجّعها. منفصلة عشان الاختبارات تحطها."""
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


def _head(url: str, deadline: float) -> str | None:
    """طلب HEAD واحد. بيرجّع عنوان التحويل لو فيه، أو None.

    أي فشل شبكة هنا معناه «مش عارف»، وبنعدّيه: النداء الحقيقي (yt-dlp أو
    ffmpeg) هيفشل ويقول للمستخدم. المهم إننا مانمرّرش تحويل لعنوان داخلي.
    """
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None

    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=min(PER_REQUEST_TIMEOUT, remaining)) as response:
            response.read(MAX_BODY_BYTES)
        return None
    except urllib.error.HTTPError as exc:
        if exc.code in (301, 302, 303, 307, 308):
            return exc.headers.get("Location")
        return None
    except Exception:
        return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """بنمنع urllib من إتباع التحويلات لوحده، عشان نفحص كل خطوة."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _is_public(address: str) -> bool:
    """العنوان ده على النت العام فعلًا؟"""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast:
        return False
    if ip.is_reserved or ip.is_unspecified or getattr(ip, "is_site_local", False):
        return False
    return ip.is_global


def _normalise(url: str) -> str:
    text = (url or "").strip()
    parts = urlsplit(text)
    if parts.scheme.lower() not in ALLOWED_SCHEMES or not parts.hostname:
        raise BlockedTarget()
    return text


def _host_and_port(url: str) -> tuple[str, int]:
    parts = urlsplit(url)
    host = (parts.hostname or "").strip("[]")
    if not host:
        raise BlockedTarget()
    try:
        port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
    except ValueError:
        raise BlockedTarget() from None
    return host, port


def _require_public(host: str, port: int) -> None:
    """نرفض الاسم لو أي عنوان من عناوينه مش عام."""
    try:
        addresses = [str(ipaddress.ip_address(host))]
    except ValueError:
        try:
            addresses = _resolve_host(host, port)
        except OSError:
            raise BlockedTarget() from None
    if not addresses:
        raise BlockedTarget()
    for address in addresses:
        if not _is_public(address):
            raise BlockedTarget()


def check_url_sync(url: str, *, probe: bool = True) -> str:
    """بلوكينج: يرمي BlockedTarget لو اللينك مش أمان.

    بيرجّع اللينك النهائي بعد التحويلات (لو probe). probe=False معناها فحص
    العنوان بس من غير طلب شبكة — للاستخدام في حاجات مش بتتحكم في الطلب.
    """
    target = _normalise(url)
    deadline = time.monotonic() + TOTAL_DEADLINE
    seen: set[str] = set()

    for _ in range(MAX_HOPS + 1):
        host, port = _host_and_port(target)
        if host in seen:
            return target  # نفس الهوست تاني: مفيش نداء تاني عليه
        seen.add(host)
        _require_public(host, port)
        if not probe:
            return target
        location = _head(target, deadline)
        if not location:
            return target
        target = _normalise(urljoin(target, location))

    raise BlockedTarget()


async def check_url(url: str, *, probe: bool = True) -> str:
    """نسخة async من غير ما نوقف حلقة الأحداث."""
    return await asyncio.to_thread(check_url_sync, url, probe=probe)
