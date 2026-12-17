# -*- coding: utf-8 -*-
"""
냥멍 데스크톱 (NyangMeong Desktop) - 바탕화면 위를 돌아다니는 고양이·강아지 다마고치

  - 펫은 '바탕화면 층'에만 산다: 다른 창을 열면 그 뒤로 가려지고, 바탕화면이 보일 때만 보임
  - 고양이: 바탕화면 아이콘 위에 올라앉고, 아이콘을 앞발로 쳐서 떨어뜨리고, 높은 데서 뛰어내림,
            커서 사냥, 매달리기, 화면 긁기, 헤어볼, 메모장 키보드 밟기, 상자, 새 보며 채터링
  - 강아지: 아이콘을 물고 흔들다 던지기, 물어뜯기, 땅에 파묻기, 커서 물고 도망,
            화면 핥기(침 닦기), 휴지 풀기, 꼬리 잡기, 짖기, 우다다
  - 말은 안 함: 멍/냥 같은 소리와 이모지만
  - 돌봄과 설정: 바탕화면의 🐾 설정 버튼(또는 트레이 아이콘, 또는 exe 한 번 더 실행) → 설정 창
  - 아이콘은 '위치'만 바꿈(파일은 절대 건드리지 않음), 원래 자리 백업 → 설정 창에서 언제든 되돌리기

그림: sprites/<cat|dog>/<동작>_<번호>.png  (예: walk_1.png). %APPDATA%\\NyangMeong\\sprites 에 넣으면 그걸 우선 사용.
실행:  pip install PySide6  후  pythonw nyangmeong_desktop.py   (또는 build.bat 로 exe 만들기)
"""
import ctypes
import glob
import json
import math
import os
import random
import re
import subprocess
import sys
import time

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QAction, QActionGroup, QColor, QCursor, QFont, QFontMetrics,
                           QGuiApplication, QIcon, QImage, QPainter, QPainterPath,
                           QPen, QPixmap, QTransform)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QMenu, QProgressBar, QPushButton, QSlider,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

IS_WIN = sys.platform.startswith("win")
APP_NAME = "NyangMeong"


def config_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return d


def res_path(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)




# ----------------------------------------------------------------------------
# Windows 전용 도우미 (아이콘 위치, 창 제목, 쉬는 시간)
# ----------------------------------------------------------------------------
if IS_WIN:
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
    user32.FindWindowW.restype = wt.HWND
    user32.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
    user32.FindWindowExW.restype = wt.HWND
    user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.PostMessageW.restype = wt.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    user32.GetWindowThreadProcessId.restype = wt.DWORD
    user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
    user32.ScreenToClient.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
    user32.GetForegroundWindow.restype = wt.HWND
    user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
    kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.VirtualAllocEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD]
    kernel32.VirtualAllocEx.restype = ctypes.c_void_p
    kernel32.VirtualFreeEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD]
    kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]

    class LVITEMW(ctypes.Structure):
        _fields_ = [("mask", wt.UINT), ("iItem", ctypes.c_int), ("iSubItem", ctypes.c_int),
                    ("state", wt.UINT), ("stateMask", wt.UINT), ("pszText", ctypes.c_void_p),
                    ("cchTextMax", ctypes.c_int), ("iImage", ctypes.c_int), ("lParam", ctypes.c_ssize_t),
                    ("iIndent", ctypes.c_int), ("iGroupId", ctypes.c_int), ("cColumns", wt.UINT),
                    ("puColumns", ctypes.c_void_p), ("piColFmt", ctypes.c_void_p), ("iGroup", ctypes.c_int)]

LVM_GETITEMCOUNT = 0x1004
LVM_GETITEMRECT = 0x100E
LVM_SETITEMPOSITION = 0x100F
LVM_GETITEMPOSITION = 0x1010
LVM_GETITEMTEXTW = 0x1073


def idle_seconds():
    if not IS_WIN:
        return 0.0
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(li)
    if not user32.GetLastInputInfo(ctypes.byref(li)):
        return 0.0
    return ((kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000.0


def foreground_title():
    if not IS_WIN:
        return ""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


class DesktopIcons:
    """바탕화면 아이콘 '위치'만 읽고 바꾼다. 파일은 절대 건드리지 않는다.
    처음 옮기기 전 원래 위치를 icons_backup.json 에 저장해서 언제든 되돌릴 수 있다."""

    def __init__(self):
        self.backup_path = os.path.join(config_dir(), "icons_backup.json")
        self.backup = []
        try:
            with open(self.backup_path, encoding="utf-8") as f:
                self.backup = json.load(f) or []
        except Exception:
            self.backup = []
        self.hwnd = self._find_listview() if IS_WIN else None

    # -- 찾기 --
    def _find_listview(self):
        progman = user32.FindWindowW("Progman", None)
        defview = user32.FindWindowExW(progman, None, "SHELLDLL_DefView", None) if progman else None
        if not defview:
            found = []

            def cb(hwnd, _):
                dv = user32.FindWindowExW(hwnd, None, "SHELLDLL_DefView", None)
                if dv:
                    found.append(dv)
                    return False
                return True
            user32.EnumWindows(WNDENUMPROC(cb), 0)
            defview = found[0] if found else None
        if not defview:
            return None
        return user32.FindWindowExW(defview, None, "SysListView32", None)

    @property
    def ok(self):
        if not IS_WIN:
            return False
        if not self.hwnd or not user32.IsWindow(self.hwnd):
            self.hwnd = self._find_listview()
        return bool(self.hwnd)

    def count(self):
        if not self.ok:
            return 0
        return int(user32.SendMessageW(self.hwnd, LVM_GETITEMCOUNT, 0, 0))

    # -- 탐색기 프로세스 메모리를 빌려서 정보 읽기 --
    def _remote(self, fn):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(self.hwnd, ctypes.byref(pid))
        hproc = kernel32.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid.value)
        if not hproc:
            return None
        mem = kernel32.VirtualAllocEx(hproc, None, 4096, 0x3000, 0x04)
        try:
            if not mem:
                return None
            return fn(hproc, mem)
        finally:
            if mem:
                kernel32.VirtualFreeEx(hproc, mem, 0, 0x8000)
            kernel32.CloseHandle(hproc)

    def info(self, idx):
        """(이름, 위치(x,y), 사각형(l,t,r,b)) - 리스트뷰 클라이언트 좌표, 물리 픽셀"""
        def work(hproc, mem):
            n = ctypes.c_size_t()
            # 위치
            user32.SendMessageW(self.hwnd, LVM_GETITEMPOSITION, idx, mem)
            pt = wt.POINT()
            kernel32.ReadProcessMemory(hproc, mem, ctypes.byref(pt), ctypes.sizeof(pt), ctypes.byref(n))
            # 사각형 (LVIR_BOUNDS = 0)
            rc = wt.RECT(0, 0, 0, 0)
            kernel32.WriteProcessMemory(hproc, mem, ctypes.byref(rc), ctypes.sizeof(rc), ctypes.byref(n))
            user32.SendMessageW(self.hwnd, LVM_GETITEMRECT, idx, mem)
            kernel32.ReadProcessMemory(hproc, mem, ctypes.byref(rc), ctypes.sizeof(rc), ctypes.byref(n))
            # 이름
            item = LVITEMW()
            item.iSubItem = 0
            item.pszText = mem + 1024
            item.cchTextMax = 512
            kernel32.WriteProcessMemory(hproc, mem, ctypes.byref(item), ctypes.sizeof(item), ctypes.byref(n))
            user32.SendMessageW(self.hwnd, LVM_GETITEMTEXTW, idx, mem)
            buf = ctypes.create_unicode_buffer(512)
            kernel32.ReadProcessMemory(hproc, mem + 1024, buf, 1024, ctypes.byref(n))
            return buf.value, (pt.x, pt.y), (rc.left, rc.top, rc.right, rc.bottom)
        return self._remote(work)

    def client_to_screen(self, x, y):
        p = wt.POINT(int(x), int(y))
        user32.ClientToScreen(self.hwnd, ctypes.byref(p))
        return p.x, p.y

    def screen_to_client(self, x, y):
        p = wt.POINT(int(x), int(y))
        user32.ScreenToClient(self.hwnd, ctypes.byref(p))
        return p.x, p.y

    def set_pos(self, idx, x, y):
        x = max(0, min(32000, int(x)))
        y = max(0, min(32000, int(y)))
        user32.PostMessageW(self.hwnd, LVM_SETITEMPOSITION, idx, (y << 16) | (x & 0xFFFF))

    def all_positions(self):
        """바탕화면 모든 아이콘의 [(이름, x, y)] (탐색기 메모리 한 번만 빌려서 읽음)"""
        n = self.count()

        def work(hproc, mem):
            out = []
            nread = ctypes.c_size_t()
            for idx in range(n):
                user32.SendMessageW(self.hwnd, LVM_GETITEMPOSITION, idx, mem)
                pt = wt.POINT()
                kernel32.ReadProcessMemory(hproc, mem, ctypes.byref(pt), ctypes.sizeof(pt), ctypes.byref(nread))
                item = LVITEMW()
                item.pszText = mem + 1024
                item.cchTextMax = 512
                kernel32.WriteProcessMemory(hproc, mem, ctypes.byref(item), ctypes.sizeof(item), ctypes.byref(nread))
                user32.SendMessageW(self.hwnd, LVM_GETITEMTEXTW, idx, mem)
                buf = ctypes.create_unicode_buffer(512)
                kernel32.ReadProcessMemory(hproc, mem + 1024, buf, 1024, ctypes.byref(nread))
                out.append((buf.value, pt.x, pt.y))
            return out
        return self._remote(work) or []

    def icon_rects(self):
        """모든 아이콘 그림 부분의 사각형 [(idx, l, t, r, b)] (리스트뷰 클라이언트 좌표, 물리 픽셀)"""
        n = self.count()

        def work(hproc, mem):
            out = []
            nread = ctypes.c_size_t()
            for idx in range(min(n, 200)):
                rc = wt.RECT(1, 0, 0, 0)          # left = LVIR_ICON (그림 부분만)
                kernel32.WriteProcessMemory(hproc, mem, ctypes.byref(rc), ctypes.sizeof(rc), ctypes.byref(nread))
                user32.SendMessageW(self.hwnd, LVM_GETITEMRECT, idx, mem)
                kernel32.ReadProcessMemory(hproc, mem, ctypes.byref(rc), ctypes.sizeof(rc), ctypes.byref(nread))
                if rc.right > rc.left:
                    out.append((idx, rc.left, rc.top, rc.right, rc.bottom))
            return out
        return self._remote(work) or []

    def remember(self, name=None, pos=None):
        """처음 옮기기 전에 '모든' 아이콘 위치를 저장 (옆 아이콘이 밀려나도 전부 되돌릴 수 있게)"""
        if self.backup:
            return
        snap = self.all_positions()
        if snap:
            self.backup = [list(x) for x in snap]
            self._save()

    def _save(self):
        try:
            with open(self.backup_path, "w", encoding="utf-8") as f:
                json.dump(self.backup, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def restore_all(self):
        """저장해 둔 전체 배치로 되돌림. 되돌린 개수 반환."""
        if not self.backup or not self.ok:
            return 0
        if isinstance(self.backup, dict):     # 예전 형식 호환
            self.backup = [[k, v[0], v[1]] for k, v in self.backup.items()]
        restored = 0
        for _ in range(2):   # 두 번: 자리가 겹쳐서 밀린 아이콘까지 정리
            idx_by_name = {}
            for i, (name, _x, _y) in enumerate(self.all_positions()):
                idx_by_name.setdefault(name, []).append(i)
            restored = 0
            for name, x, y in self.backup:
                lst = idx_by_name.get(name)
                if lst:
                    i = lst.pop(0)
                    x = max(0, min(32000, int(x)))
                    y = max(0, min(32000, int(y)))
                    user32.SendMessageW(self.hwnd, LVM_SETITEMPOSITION, i, (y << 16) | (x & 0xFFFF))
                    restored += 1
        self.backup = []
        self._save()
        return restored



# ----------------------------------------------------------------------------
# Windows: 키 입력 '타이밍' 감지, 키 보내기, 창 흔들기
# ----------------------------------------------------------------------------
if IS_WIN:
    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class _INPUTU(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", _INPUTU)]

    user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
    user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    user32.IsZoomed.argtypes = [wt.HWND]
    user32.IsIconic.argtypes = [wt.HWND]
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short


def last_input_tick():
    if not IS_WIN:
        return 0
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(li)
    user32.GetLastInputInfo(ctypes.byref(li))
    return li.dwTime


def mouse_buttons_down():
    if not IS_WIN:
        return False
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x01, 0x02, 0x04))


def send_keys(events):
    """events: [(vk, scan, flags)]"""
    if not IS_WIN or not events:
        return
    arr = (INPUT * len(events))()
    for i, (vk, scan, flags) in enumerate(events):
        arr[i].type = 1
        arr[i].u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    user32.SendInput(len(events), arr, ctypes.sizeof(INPUT))


def send_backspaces(n):
    ev = []
    for _ in range(n):
        ev += [(0x08, 0, 0), (0x08, 0, 2)]
    send_keys(ev)


def send_text(text):
    ev = []
    for ch in text:
        ev += [(0, ord(ch), 4), (0, ord(ch), 4 | 2)]
    send_keys(ev)


def window_class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


BROWSER_WORDS = ("chrome", "edge", "whale", "웨일", "firefox", "opera", "brave", "naver")


def foreground_browser():
    """지금 앞에 있는 창이 브라우저면 hwnd, 아니면 None"""
    if not IS_WIN:
        return None
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    cls = window_class(hwnd)
    title = foreground_title().lower()
    if cls in ("Chrome_WidgetWin_1", "MozillaWindowClass") and any(w in title for w in BROWSER_WORDS):
        return hwnd
    return None


def shakeable_window():
    """흔들어도 되는 앞쪽 창 (hwnd, (l,t,r,b)) - 최대화/최소화/바탕화면/작업표시줄/졸라맨 자신은 제외"""
    if not IS_WIN:
        return None
    hwnd = user32.GetForegroundWindow()
    if not hwnd or user32.IsZoomed(hwnd) or user32.IsIconic(hwnd):
        return None
    if window_class(hwnd) in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return None
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None
    rc = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rc))
    if rc.right - rc.left < 100:
        return None
    return hwnd, (rc.left, rc.top, rc.right, rc.bottom)


def move_window(hwnd, x, y):
    user32.SetWindowPos(hwnd, None, int(x), int(y), 0, 0, 0x0001 | 0x0004 | 0x0010)




# ----------------------------------------------------------------------------
# 창 꼭대기(고양이가 올라갈 수 있는 곳) 찾기
# ----------------------------------------------------------------------------
if IS_WIN:
    user32.IsWindowVisible.argtypes = [wt.HWND]
    user32.IsWindow.argtypes = [wt.HWND]
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    try:
        dwmapi = ctypes.WinDLL("dwmapi")
        dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
    except Exception:
        dwmapi = None

SKIP_CLASSES = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland")


def win_rect(hwnd):
    """보이는 창의 실제 테두리 (물리 픽셀). 없으면 None"""
    if not IS_WIN or not hwnd or not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return None
    rc = wt.RECT()
    ok = False
    if dwmapi:
        try:
            ok = dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rc), ctypes.sizeof(rc)) == 0
        except Exception:
            ok = False
    if not ok:
        user32.GetWindowRect(hwnd, ctypes.byref(rc))
    return rc.left, rc.top, rc.right, rc.bottom


def is_cloaked(hwnd):
    if not dwmapi:
        return False
    v = ctypes.c_int(0)
    try:
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:
        return False
    return v.value != 0


def window_tops(dpr):
    """위에서부터 보이는 창들의 윗변 중 가려지지 않은 구간 → [dict(id, x1, x2, y)] (논리 좌표)"""
    if not IS_WIN:
        return []
    out, covered, me = [], [], os.getpid()

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or is_cloaked(hwnd):
            return True
        if window_class(hwnd) in SKIP_CLASSES:
            return True
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == me:
            return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        if not buf.value:
            return True
        r = win_rect(hwnd)
        if not r:
            return True
        l, t, rr, b = r
        if rr - l < 200 or b - t < 120:
            return True
        if user32.IsZoomed(hwnd):
            covered.append(r)
            return False       # 최대화 창 뒤는 안 보임
        segs = [(l + 12, rr - 12)]
        for (cl, ct, cr, cb_) in covered:
            if ct - 2 <= t <= cb_:
                ns = []
                for a, z in segs:
                    if cr <= a or cl >= z:
                        ns.append((a, z))
                    else:
                        if cl > a:
                            ns.append((a, cl))
                        if cr < z:
                            ns.append((cr, z))
                segs = ns
        for a, z in segs:
            if z - a >= 90 and t > 40:
                out.append(dict(id=int(hwnd), x1=a / dpr, x2=z / dpr, y=t / dpr))
        covered.append(r)
        return len(covered) < 14
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


# ----------------------------------------------------------------------------
# 바탕화면 층: 우리 창들을 '바탕화면 바로 위'에 끼워 넣어서 다른 창을 열면 그 뒤로 가려지게
# ----------------------------------------------------------------------------
if IS_WIN:
    user32.GetWindow.argtypes = [wt.HWND, wt.UINT]
    user32.GetWindow.restype = wt.HWND
    user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
    user32.GetAncestor.restype = wt.HWND
    user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]


def desktop_root(icons):
    """바탕화면 아이콘이 들어 있는 최상위 창 (Progman 또는 WorkerW)"""
    if not IS_WIN:
        return None
    lv = icons.hwnd if (icons and icons.ok) else None
    if lv:
        r = user32.GetAncestor(lv, 2)      # GA_ROOT
        if r:
            return r
    return user32.FindWindowW("Progman", None)


def pin_above_desktop(hwnds, desk):
    """hwnds(위→아래 순서)를 바탕화면 바로 위에 순서대로 끼워 넣음. 이미 그 자리면 아무것도 안 함."""
    if not (IS_WIN and desk and hwnds):
        return
    mine = set(hwnds)
    # 바탕화면 바로 위가 이미 우리 창들(아래→위 순서)이면 통과
    chain, h = [], user32.GetWindow(desk, 3)          # GW_HWNDPREV = 바로 위 창
    while h and int(h) in mine and len(chain) < len(hwnds) + 2:
        chain.append(int(h))
        h = user32.GetWindow(h, 3)
    if chain == list(reversed(hwnds)):
        return
    # 바탕화면 위에서 처음 만나는 '남의' 창 바로 뒤에 넣기 (항상 위 창이면 맨 위로)
    h = user32.GetWindow(desk, 3)
    after = None
    while h:
        if int(h) not in mine:
            if not (user32.GetWindowLongW(h, -20) & 0x8):      # WS_EX_TOPMOST 아님
                after = h
            break
        h = user32.GetWindow(h, 3)
    flags = 0x0001 | 0x0002 | 0x0010 | 0x0200       # NOSIZE NOMOVE NOACTIVATE NOOWNERZORDER
    prev = after if after else wt.HWND(0)          # HWND_TOP
    for w in hwnds:
        user32.SetWindowPos(w, prev, 0, 0, 0, 0, flags)
        prev = w


def set_autostart(on):
    """윈도우 켤 때 자동 실행 (HKCU Run)"""
    if not IS_WIN:
        return
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    try:
        if on:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}"'
            else:
                pyw = sys.executable.replace("python.exe", "pythonw.exe")
                cmd = f'"{pyw}" "{os.path.abspath(__file__)}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)


# ----------------------------------------------------------------------------
# 설정 / 저장
# ----------------------------------------------------------------------------
DEFAULTS = {
    "pets": [["cat", "보리"], ["dog", "콩떡"]],
    "stats": {},
    "saved_at": 0,
    "activity": 0.7,          # 장난 빈도
    "speed": 0.5,             # 움직이는 속도 (1.0 = 예전 속도)
    "scale": 1.0,             # 캐릭터 크기
    "icons": True,            # 바탕화면 아이콘 건드리기 (위치만) + 고양이가 아이콘 위에 올라앉기
    "windows": False,         # 강아지가 창 물고 흔들기 (바탕화면 밖이라 기본은 끔)
    "show_button": True,      # 바탕화면에 🐾 설정 버튼
    "btn_pos": None,
    "autostart": False,
    "first_run": True,
    "coins": 500,             # 상점 코인
    "decor": {},              # 산 배경 물건 {id: {"on": bool, "x": float}}
    "shop_pos": None,
    "cursor": True,           # 커서 사냥 / 커서 물고 도망
    "notepad": True,          # 고양이가 메모장 열고 키보드 밟기
    "sound": True,
    "restore_on_exit": True,
    "bigevent": True,         # 가끔 화면 꽉 채우는 깜짝 이벤트 (강아지 핥기, 고양이 할퀴기)
}


SETTINGS_VER = 2


def load_settings():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        with open(os.path.join(config_dir(), "settings.json"), encoding="utf-8") as f:
            old = json.load(f)
        if int(old.get("ver", 1)) < 2:        # 예전 버전 설정: 너무 빠르고 창 위에 올라가던 값은 새 기본값으로
            for k in ("windows", "activity", "speed", "first_run"):
                old.pop(k, None)
        s.update(old)
    except Exception:
        pass
    s["ver"] = SETTINGS_VER
    return s


def save_settings(s):
    try:
        with open(os.path.join(config_dir(), "settings.json"), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


# ----------------------------------------------------------------------------
# 효과음 (wav 를 직접 만들어 씀)
# ----------------------------------------------------------------------------
SOUNDS = ("meow", "mew", "bark", "yelp", "crash", "thud", "pop", "tap", "chomp", "purr", "hiss", "plop", "scratch", "slurp", "ding")


def make_sounds(d):
    import struct
    import wave
    sr = 22050

    def save(name, samples):
        path = os.path.join(d, name + ".wav")
        if os.path.exists(path):
            return
        data = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 28000)) for v in samples)
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(data)

    def tone(f0, f1, dur, decay=3.0, vib=0.0, amp=0.6, wave_="sin"):
        n = int(sr * dur)
        out, ph = [], 0.0
        for i in range(n):
            k = i / n
            f = f0 + (f1 - f0) * k + vib * math.sin(i / sr * 2 * math.pi * 7)
            ph += 2 * math.pi * f / sr
            v = math.sin(ph)
            if wave_ == "tri":
                v = 2 / math.pi * math.asin(v)
            elif wave_ == "saw":
                v = ((ph / math.pi) % 2) - 1
            env = min(1.0, i / (sr * 0.01)) * math.exp(-decay * k)
            out.append(v * env * amp)
        return out

    def noise(dur, decay=5.0, smooth=1, amp=0.6):
        n = int(sr * dur)
        out, acc = [], 0.0
        for i in range(n):
            acc += (random.uniform(-1, 1) - acc) / smooth
            out.append(acc * math.exp(-decay * i / n) * amp * (smooth ** 0.5))
        return out

    def mix(a, b):
        n = max(len(a), len(b))
        a = a + [0.0] * (n - len(a))
        b = b + [0.0] * (n - len(b))
        return [x + y for x, y in zip(a, b)]

    sil = lambda t: [0.0] * int(sr * t)
    save("meow", tone(620, 900, 0.12, 1, 6, 0.5, "tri") + tone(900, 500, 0.38, 2.5, 10, 0.5, "tri"))
    save("mew", tone(900, 1250, 0.09, 1, 0, 0.4, "tri") + tone(1250, 800, 0.15, 3, 0, 0.4, "tri"))
    b1 = mix(tone(460, 220, 0.14, 4, 0, 0.45, "saw"), noise(0.1, 6, 3, 0.5))
    save("bark", b1 + sil(0.06) + b1)
    save("yelp", tone(1300, 650, 0.25, 3, 30, 0.4, "tri"))
    save("crash", mix(noise(0.5, 6, 1, 0.6), tone(2600, 1800, 0.4, 7, 0, 0.25)))
    save("thud", tone(140, 45, 0.22, 5, 0, 0.9))
    save("pop", tone(500, 1100, 0.07, 3))
    save("tap", noise(0.03, 8, 1, 0.35))
    save("chomp", noise(0.06, 6, 4, 0.6) + sil(0.05) + noise(0.06, 6, 4, 0.6))
    save("purr", sum((noise(0.07, 2, 30, 0.9) + sil(0.03) for _ in range(6)), []))
    save("hiss", noise(0.6, 2, 1, 0.35))
    save("plop", tone(220, 70, 0.22, 3, 0, 0.5, "tri"))
    save("scratch", sum((noise(0.06, 5, 1, 0.4) + sil(0.04) for _ in range(4)), []))
    save("slurp", mix(tone(300, 700, 0.25, 2, 20, 0.3), noise(0.25, 3, 6, 0.3)))
    save("ding", tone(880, 880, 0.12, 3) + tone(1320, 1320, 0.25, 3))


class Sounds:
    def __init__(self, settings):
        self.settings = settings
        self.fx = {}
        self.dir = os.path.join(config_dir(), "sounds")
        try:
            os.makedirs(self.dir, exist_ok=True)
            make_sounds(self.dir)
        except Exception as e:
            print("sound disabled:", e)
        if IS_WIN:
            return
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect
            for name in SOUNDS:
                e = QSoundEffect()
                e.setSource(QUrl.fromLocalFile(os.path.join(self.dir, name + ".wav")))
                self.fx[name] = e
        except Exception:
            pass

    def play(self, name):
        if not self.settings.get("sound", True):
            return
        if IS_WIN:
            try:
                import winsound
                winsound.PlaySound(os.path.join(self.dir, name + ".wav"),
                                   winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            except Exception:
                pass
            return
        e = self.fx.get(name)
        if e is not None:
            try:
                e.play()
            except Exception:
                pass


# ----------------------------------------------------------------------------
# 그림 (스프라이트) 불러오기
# ----------------------------------------------------------------------------
# 그림이 없는 동작은 왼쪽부터 있는 걸로 대신 씀
FALLBACK = {"run": ["walk"], "sit": ["idle"], "sleep": ["sit"], "jump": ["idle"], "fall": ["held", "jump"],
            "held": ["fall", "jump"], "eat": ["sit"], "happy": ["sit"], "poop": ["sit"], "paw": ["sit"],
            "hang": ["held", "fall"], "scratch": ["jump"], "loaf": ["sleep"], "hiss": ["idle"],
            "chew": ["happy", "eat"], "carry": ["walk"], "dig": ["run", "walk"], "bark": ["sit", "happy"],
            "spin": ["run"], "walk": ["idle"], "idle": []}
MOVE_ACTS = ("walk", "run", "carry", "spin", "dig")
# 밥 먹는 그림 안에 밥그릇이 같이 그려진 펫 (먹는 동안 진짜 밥그릇은 숨김)
BOWL_IN_EAT = {"dog", "cat", "momo"}
# 먹는 그림 속 밥그릇: (그릇 가운데가 그림 가운데에서 떨어진 거리, 그릇 폭) — 캔버스 폭 150 기준
EAT_BOWL = {"dog": (21, 52), "cat": (34.3, 51.4), "momo": (18.5, 21)}
FPS = {"walk": 8, "run": 12, "carry": 9, "idle": 1.5, "sleep": 1.2, "sit": 1, "eat": 5, "chew": 7, "dig": 9,
       "bark": 5, "spin": 10, "happy": 3, "scratch": 8, "paw": 3, "jump": 0, "hang": 3, "fly": 7, "angry": 7, "choco": 2.5}


class Sprites:
    def __init__(self, kind, height):
        raw = {}
        dirs = [res_path("sprites", kind), os.path.join(config_dir(), "sprites", kind)]
        for d in dirs:      # 뒤에 오는 폴더(사용자 폴더)가 덮어씀
            found = {}
            for f in glob.glob(os.path.join(d, "*.png")) + glob.glob(os.path.join(d, "*.gif")):
                m = re.match(r"([a-zA-Z]+)(?:[_\- ]?(\d+))?$", os.path.splitext(os.path.basename(f))[0])
                if not m:
                    continue
                found.setdefault(m.group(1).lower(), []).append((int(m.group(2) or 0), f))
            for act, lst in found.items():
                frames = []
                for _, f in sorted(lst):
                    img = QImage(f)
                    if img.isNull():
                        continue
                    w, h = img.width(), img.height()
                    if len(lst) == 1 and w >= 2 * h and w % h == 0:      # 가로로 이어 붙인 스프라이트 시트
                        frames += [img.copy(i * h, 0, h, h) for i in range(w // h)]
                    else:
                        frames.append(img)
                if frames:
                    raw[act] = frames
        if not raw:
            img = QImage(64, 64, QImage.Format_ARGB32)
            img.fill(QColor(240, 170, 90))
            raw["idle"] = [img]
        base = (raw.get("idle") or next(iter(raw.values())))[0]
        # 발 위치(아래쪽 불투명 픽셀) 찾기 → 바닥에 딱 붙게
        bottom = base.height() - 1
        for yy in range(base.height() - 1, -1, -1):
            if any(QColor.fromRgba(base.pixel(xx, yy)).alpha() > 40 for xx in range(0, base.width(), 2)):
                bottom = yy
                break
        self.k = height / max(1, base.height())
        self.pad = (base.height() - 1 - bottom) * self.k
        self.frames = {a: [QPixmap.fromImage(i.scaled(int(i.width() * self.k), int(i.height() * self.k),
                                                      Qt.KeepAspectRatio, Qt.FastTransformation if max(i.width(), i.height()) <= 96 else Qt.SmoothTransformation))
                           for i in fr] for a, fr in raw.items()}
        self.flip = {a: [p.transformed(QTransform().scale(-1, 1)) for p in fr] for a, fr in self.frames.items()}
        self.w = max(p.width() for fr in self.frames.values() for p in fr)
        self.h = max(p.height() for fr in self.frames.values() for p in fr)

    def resolve(self, act):
        seen, todo = set(), [act]
        while todo:
            a = todo.pop(0)
            if a in self.frames:
                return a
            if a in seen:
                continue
            seen.add(a)
            todo += FALLBACK.get(a, [])
        return "idle" if "idle" in self.frames else next(iter(self.frames))

    def get(self, act, t, face):
        a = self.resolve(act)
        fr = (self.frames if face > 0 else self.flip)[a]
        fps = FPS.get(act, 4)
        i = int(t * fps) % len(fr) if fps else min(len(fr) - 1, int(t > 0.22))
        return fr[i]


# ----------------------------------------------------------------------------
# 말풍선 / 효과 오버레이 / 엉망(똥 등) / 밥그릇
# ----------------------------------------------------------------------------
# 항상 위(StaysOnTop)를 쓰지 않음: App.pin() 이 바탕화면 바로 위에 붙여 둠 → 다른 창을 열면 그 뒤로 가려짐
TOP_FLAGS = Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
if not IS_WIN:
    TOP_FLAGS |= Qt.WindowStaysOnTopHint
EMOJI_FONT = "Segoe UI Emoji" if IS_WIN else "Noto Color Emoji"
TEXT_FONT = "Malgun Gothic" if IS_WIN else "Noto Sans CJK KR"


_UI_PIX = {}


def ui_pix(name):
    """ui/<name>.png (없으면 None)"""
    if name not in _UI_PIX:
        pm = QPixmap(res_path("ui", name + ".png"))
        _UI_PIX[name] = None if pm.isNull() else pm
    return _UI_PIX[name]


def emoji(p, x, y, size, ch, alpha=1.0):
    f = QFont(EMOJI_FONT)
    f.setPixelSize(max(6, int(size)))
    p.setFont(f)
    p.setOpacity(alpha)
    p.drawText(QRectF(x - size, y - size, size * 2, size * 2), Qt.AlignCenter, ch)
    p.setOpacity(1.0)


_DESK_CLASSES = ("Progman", "WorkerW")


def desktop_showing():
    """바탕화면(또는 냥멍 창)을 보고 있을 때만 True. 다른 프로그램을 쓰는 중이면 False"""
    if not IS_WIN:
        return True
    try:
        fg = user32.GetForegroundWindow()
        if not fg:
            return True
        if window_class(fg) in _DESK_CLASSES:
            return True
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return True


class Bubble(QWidget):
    def __init__(self):
        super().__init__(None, TOP_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.font_ = QFont(TEXT_FONT, 10)
        self.text, self.until, self.tail_x = "", 0.0, 30

    def sound_style(self):
        self.font_ = QFont(TEXT_FONT, 11)
        self.font_.setBold(True)

    def say(self, text, secs=None):
        if not desktop_showing():
            self.hide()
            return
        self.text = text
        br = QFontMetrics(self.font_).boundingRect(QRect(0, 0, 220, 1000), Qt.TextWordWrap, text)
        self.box = QRect(0, 0, br.width() + 24, br.height() + 14)
        self.resize(self.box.width() + 2, self.box.height() + 14)
        self.until = time.time() + (secs or 2.0 + 0.08 * len(text))
        self.show()
        if _APP is not None:
            _APP.pin()          # 새로 뜬 창이 맨 위로 튀어나오지 않게 바로 바탕화면 층으로
        self.update()

    def place(self, hx, top, scr):
        if not self.isVisible():
            return
        if time.time() > self.until or not desktop_showing():
            self.hide()
            return
        x = max(scr.left() + 2, min(scr.right() - self.width() - 2, int(hx - self.width() / 2)))
        y = max(scr.top() + 2, int(top - self.height()))
        self.tail_x = max(14, min(self.width() - 14, int(hx - x)))
        self.move(x, y)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        b = QRectF(self.box).adjusted(1, 1, 1, 1)
        path = QPainterPath()
        path.addRoundedRect(b, 12, 12)
        tail = QPainterPath()
        tail.moveTo(self.tail_x - 7, b.bottom() - 1)
        tail.lineTo(self.tail_x, b.bottom() + 10)
        tail.lineTo(self.tail_x + 7, b.bottom() - 1)
        tail.closeSubpath()
        p.setPen(QPen(QColor(59, 42, 32), 2))
        p.setBrush(QColor(255, 253, 248, 245))
        p.drawPath(path.united(tail))
        p.setFont(self.font_)
        p.drawText(b.adjusted(12, 7, -12, -7), Qt.TextWordWrap, self.text)


class Overlay(QWidget):
    """화면 전체를 덮는 투명 창 (클릭은 통과). 하트, 먼지, 파편, 깃털 장난감, 새 등을 그림"""

    def __init__(self, geo):
        super().__init__(None, TOP_FLAGS | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(geo)
        self.parts = []
        self.toy = None       # (x, y) 깃털 장난감
        self.birds = []
        self.show()

    def add(self, **kw):
        d = dict(vx=0.0, vy=0.0, g=0.0, life=1.0, size=18, ch="💗", col=None, rot=0.0)
        d.update(kw)
        d["max"] = d["life"]
        self.parts.append(d)

    def burst(self, x, y, n=8, col=QColor(225, 210, 190), spd=160, g=500, size=5, life=0.7):
        for _ in range(n):
            self.add(x=x, y=y, vx=random.uniform(-spd, spd), vy=random.uniform(-spd * 1.4, -spd * 0.2), g=g,
                     ch=None, col=col, size=random.uniform(size * 0.6, size * 1.3), life=random.uniform(life * 0.6, life))

    def step(self, dt):
        for q in self.parts:
            q["vy"] += q["g"] * dt
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            q["life"] -= dt
        self.parts = [q for q in self.parts if q["life"] > 0]
        for b in self.birds:
            b["x"] += b["vx"] * dt
            b["y"] += math.sin(time.time() * 6 + b["x"] * 0.01) * 0.8
        g = self.geometry()
        self.birds = [b for b in self.birds if -80 < b["x"] - g.left() < g.width() + 80]
        if self.parts or self.toy or self.birds or getattr(self, "_dirty", False):
            self._dirty = bool(self.parts or self.toy or self.birds)
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        o = self.geometry().topLeft()
        for q in self.parts:
            a = max(0.0, min(1.0, q["life"] / q["max"] * 1.5))
            x, y = q["x"] - o.x(), q["y"] - o.y()
            if q.get("txt"):
                p.setOpacity(a)
                otext(p, QRectF(x - 60, y - 14, 120, 28), q["txt"], q["size"], QColor(255, 214, 64), align=Qt.AlignCenter)
                p.setOpacity(1.0)
            elif q["ch"]:
                emoji(p, x, y, q["size"], q["ch"], a)
            else:
                c = QColor(q["col"])
                c.setAlphaF(a)
                p.setPen(Qt.NoPen)
                p.setBrush(c)
                p.drawEllipse(QPointF(x, y), q["size"] / 2, q["size"] / 2)
        if self.toy:
            tx, ty = self.toy[0] - o.x(), self.toy[1] - o.y()
            p.setPen(QPen(QColor(90, 58, 34), 1.5))
            p.drawLine(QPointF(tx + 70, ty - 160), QPointF(tx, ty - 6))
            emoji(p, tx, ty + 10, 30, "🪶")
        for b in self.birds:
            emoji(p, b["x"] - o.x(), b["y"] - o.y(), 26, b["ch"])


class Thing(QWidget):
    """클릭할 수 있는 작은 물건: 똥, 헤어볼, 침, 할퀸 자국, 휴지, 흙, 밥그릇, 화장실, 상자, 공"""

    def __init__(self, app, kind, x, y, w=48, h=48, **kw):
        super().__init__(None, TOP_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.app, self.kind, self.x, self.y = app, kind, float(x), float(y)
        self.born = time.time()
        self.food = 0.0
        self.count = 0
        self.r = kw.pop("r", 60)
        self.pts = kw.pop("pts", None)
        self.ch = kw.pop("ch", None)
        self.key = kw.pop("key", None)
        self.icon = kw.pop("icon", None)
        self.pet = kw.pop("pet", None)
        self.dragx = None
        self.vx = self.vy = 0.0
        self.air = False
        self.held = False
        self.resize(int(w), int(h))
        self.place()
        self.show()
        self.setCursor(Qt.PointingHandCursor)

    def ui_name(self):
        if self.kind == "bowl":
            return f"bowl_{self.ch or 'cat'}" + ("" if self.food > 0 else "_empty")
        return self.kind

    def place(self):
        if self.kind == "paper":
            self.move(int(self.x), int(self.y))
        else:
            self.move(int(self.x - self.width() / 2), int(self.y - self.height()))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.kind == "decor":          # 배경 물건은 끌어서 옮김
            self.dragx = (QCursor.pos().x(), self.x)
            return
        self.app.click_thing(self)

    def mouseReleaseEvent(self, e):
        if self.kind == "decor" and self.dragx is not None:
            self.dragx = None
            self.app.decor_moved(self)

    def mouseMoveEvent(self, e):
        if self.kind == "decor" and self.dragx is not None:
            scr = self.app.scr()
            self.x = max(scr.left() + self.width() / 2, min(scr.right() - self.width() / 2, self.dragx[1] + QCursor.pos().x() - self.dragx[0]))
            self.place()
            return
        if self.kind == "slob" and e.buttons() & Qt.LeftButton:
            self.app.click_thing(self, wipe=True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        k = self.kind
        if k == "poop":
            age = time.time() - self.born
            emoji(p, w / 2, h - 16, 26, "💩")
            if age > 8:
                p.setPen(QPen(QColor(120, 140, 60, 150), 2))
                for i in range(3):
                    ox = w / 2 - 8 + i * 8
                    path = QPainterPath(QPointF(ox, h - 30))
                    path.cubicTo(ox - 5, h - 38, ox + 5, h - 44, ox, h - 52 + math.sin(time.time() * 3 + i) * 2)
                    p.drawPath(path)
            if age > 15:
                emoji(p, w / 2 + math.cos(time.time() * 4) * 14, 14 + math.sin(time.time() * 7) * 6, 12, "🪰")
        elif k == "slob":
            from PySide6.QtGui import QRadialGradient
            g = QRadialGradient(w * 0.4, h * 0.4, max(4, self.r))
            g.setColorAt(0, QColor(255, 255, 255, 150))
            g.setColorAt(0.6, QColor(205, 235, 255, 90))
            g.setColorAt(1, QColor(205, 235, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(w / 2, h / 2), self.r, self.r * 0.75)
        elif k == "scratch":
            p.setPen(QPen(QColor(60, 40, 30, 200), 3, Qt.SolidLine, Qt.RoundCap))
            for i in range(4):
                p.drawLine(QPointF(10 + i * 11, 8), QPointF(22 + i * 11, h - 8))
            p.setPen(QPen(QColor(255, 255, 255, 160), 1))
            for i in range(4):
                p.drawLine(QPointF(12 + i * 11, 8), QPointF(24 + i * 11, h - 8))
        elif k == "paper":
            if self.pts and len(self.pts) > 1:
                path = QPainterPath(QPointF(*self.pts[0]))
                for q in self.pts[1:]:
                    path.lineTo(QPointF(*q))
                p.setPen(QPen(QColor(220, 214, 200), 11, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(path)
                p.setPen(QPen(QColor(255, 255, 255), 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(path)
        elif k in ("bowl", "litter", "ball") and ui_pix(self.ui_name()) is not None:
            src = ui_pix(self.ui_name())
            kk = min((w - 4) / src.width(), (h - 2) / src.height())
            dw, dh = src.width() * kk, src.height() * kk
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF((w - dw) / 2, h - 1 - dh, dw, dh), src, QRectF(src.rect()))
            if k == "litter":
                for i in range(self.count):
                    emoji(p, w * 0.32 + i * 15, h - dh * 0.62, 14, "💩")
        elif k == "bowl":
            p.setPen(QPen(QColor(90, 58, 34), 2))
            if self.food > 0:
                p.setBrush(QColor(168, 104, 58))
                p.drawEllipse(QRectF(w / 2 - 18, h - 26 - self.food / 25, 36, 10 + self.food / 25))
            p.setBrush(QColor(255, 143, 107) if self.ch == "cat" else QColor(106, 127, 219))
            path = QPainterPath(QPointF(w / 2 - 24, h - 20))
            path.lineTo(w / 2 + 24, h - 20)
            path.lineTo(w / 2 + 18, h - 2)
            path.lineTo(w / 2 - 18, h - 2)
            path.closeSubpath()
            p.drawPath(path)
        elif k == "litter":
            p.setPen(QPen(QColor(79, 107, 128), 2))
            p.setBrush(QColor(216, 207, 192))
            p.drawEllipse(QRectF(6, h - 32, w - 12, 12))
            for i in range(self.count):
                emoji(p, 22 + i * 14, h - 30, 14, "💩")
            p.setBrush(QColor(143, 180, 207))
            path = QPainterPath(QPointF(2, h - 24))
            path.lineTo(w - 2, h - 24)
            path.lineTo(w - 8, h - 2)
            path.lineTo(8, h - 2)
            path.closeSubpath()
            p.drawPath(path)
        elif k == "box":
            p.setPen(QPen(QColor(122, 82, 48), 2))
            p.setBrush(QColor(217, 160, 102))
            p.drawRect(QRectF(6, h - 46, w - 12, 44))
            p.setBrush(QColor(196, 139, 82))
            p.drawPolygon([QPointF(6, h - 46), QPointF(-4 + 6, h - 62), QPointF(30, h - 56)])
            p.drawPolygon([QPointF(w - 6, h - 46), QPointF(w + 4 - 6, h - 62), QPointF(w - 30, h - 56)])
            p.fillRect(QRectF(w / 2 - 9, h - 46, 18, 44), QColor(233, 199, 155))
        elif k in ("item", "decor"):
            ic = self.icon or ""
            if ic == "draw:tower":
                draw_tower(p, w, h)
            elif ic.startswith("e:"):
                emoji(p, w / 2, h - min(w, h) * 0.45, min(w, h) * 0.8, ic[2:])
            else:
                pm = shop_icon(ic, 128)
                img = QPixmap(res_path("ui", ic + ".png"))
                src = img if not img.isNull() else pm
                kk = min((w - 8) / src.width(), (h - 6) / src.height())
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.drawPixmap(QRectF((w - src.width() * kk) / 2, h - 2 - src.height() * kk, src.width() * kk, src.height() * kk), src, QRectF(src.rect()))
        else:
            emoji(p, w / 2, h / 2, min(w, h) * 0.6, self.ch or "❓")


# ----------------------------------------------------------------------------
# 펫
# ----------------------------------------------------------------------------
LINES = {
    "cat": dict(tap=["냥?", "뭐냥", "(천천히 눈 깜빡 = 사랑해)", "만지지 마라냥... 아니 만져라냥"],
                hungry="배고프다냥...", bored="심심하다냥", eat="잘 먹었다냥", hi="냥!"),
    "dog": dict(tap=["멍?", "(갸우뚱)", "놀아줄 거야?!", "나 착하지?"],
                hungry="배고파 멍...", bored="놀아줘 멍!!", eat="꺼억! 또 없어?", hi="멍!"),
    "momo": dict(tap=["찍?", "(갸우뚱)", "나 귀엽지?", "뭐야!"],
                 hungry="배고파...", bored="놀아줘!!", eat="맛있다!", hi="찍!"),
}
PET_EMOJI = {"cat": "🐱", "dog": "🐶", "momo": "🐿️"}
PET_DEFAULT_NAME = {"cat": "나비", "dog": "초코", "momo": "모몽"}


# 펫은 말을 안 한다: 대사를 소리(멍/냥)나 이모지로 바꿈
SOUND_WORDS = {
    "dog": dict(hurt=["깨갱!", "깽!"], angry=["크르릉", "으르릉 왈!"], sleepy=["zZ"], ask=["멍?", "낑?"],
                sad=["끼잉...", "낑낑..."], loud=["멍!", "왈!", "멍멍!", "왈왈!"], happy=["헥헥", "멍~"], calm=["멍", "킁킁"]),
    "cat": dict(hurt=["냐앗!", "캬!"], angry=["하악!", "캬악!"], sleepy=["zZ"], ask=["냥?", "냐?"],
                sad=["냐아앙...", "먀아..."], loud=["냥!", "야옹!", "냐앙!"], happy=["골골골", "냥~"], calm=["냥", "...!"]),
    "momo": dict(hurt=["찍!!", "끼익!"], angry=["찍찍찍!!", "끼이잇!"], sleepy=["zZ"], ask=["찍?", "끼?"],
                 sad=["찌잉...", "끼잉..."], loud=["찍!", "찌익!"], happy=["찍찍~", "끼~"], calm=["찍", "..."]),
}
SOUND_EMOJI = (("빤히", "👀"), ("쳐다", "👀"), ("내려다", "👀"), ("꼬리", "〰️"), ("기지개", "🥱"), ("발버둥", "💦"),
               ("빙글", "💫"), ("어지러", "💫"), ("갸우뚱", "❓"), ("눈 깜빡", "😌"), ("씰룩", "✨"), ("흔들", "💥"),
               ("집 지켰", "😤"), ("냠냠", "🦴"), ("맛있", "😋"), ("잘 먹", "😋"), ("밥", "🍚"), ("휴지", "🧻"),
               ("새 이름", "💕"), ("깍깍", "깍깍깍..."), ("켁", "켁 켁..."), ("벅벅", "벅벅벅"), ("우다다", "💨💨"))


def voice(kind, text):
    t = text or ""
    w = SOUND_WORDS.get(kind, SOUND_WORDS["dog"])
    for k, e in SOUND_EMOJI:
        if k in t:
            return e
    if t.strip(". ") == "":
        return "..."
    if any(k in t for k in ("깨갱", "으앗", "앗", "냥!?", "뺏겼")):
        return random.choice(w["hurt"])
    if any(k in t for k in ("하악", "앙!", "으르", "와앙", "수상", "누구")):
        return random.choice(w["angry"])
    if "zZ" in t or "잠" in t:
        return "zZ"
    if any(k in t for k in ("배고", "심심", "힝", "졌다", "재미없", "...", "도와")):
        return random.choice(w["sad"])
    if "?" in t:
        return random.choice(w["ask"])
    if any(k in t for k in ("좋", "또 해", "사랑", "헥헥", "착")):
        return random.choice(w["happy"])
    if "!" in t:
        return random.choice(w["loud"])
    return random.choice(w["calm"])


def josa(n, a="이", b="가"):
    c = ord(n[-1]) if n else 0
    if not (0xAC00 <= c <= 0xD7A3):
        return n + a
    return n + (a if (c - 0xAC00) % 28 else b)


class Pet(QWidget):
    def __init__(self, app, kind, name, stats=None):
        super().__init__(None, TOP_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.app, self.kind, self.name = app, kind, name
        self.spr = Sprites(kind, int(110 * app.settings.get("scale", 1.0)))
        self.bubble = Bubble()
        self.bubble.sound_style()
        self.setCursor(Qt.OpenHandCursor)
        self.stats = dict(full=75.0, happy=75.0, energy=85.0)
        self.stats.update(stats or {})
        scr = app.scr()
        self.x = random.uniform(scr.left() + 200, scr.right() - 200)
        self.y = float(scr.top() + 60)
        self.vx = self.vy = 0.0
        self.face = 1
        self.act = "fall"
        self.at = 0.0          # 현재 동작 시간 (애니메이션용)
        self.surf = None       # None = 공중
        self.gen = None
        self.pending = None
        self.big = 1.0
        self.squash = 0.0
        self.sleeping = False
        self.petting = False
        self.held = None       # 입에 문 것: dict(kind='icon'|'cursor'|'thing', ...)
        self.poop_t = random.uniform(60, 120)
        self.drag = None
        self.tapn = 0
        self.zoom = False
        self.resize(self.spr.w + 20, self.spr.h + 10)
        self.show()
        self.set_gen(self.b_fall())

    # ---------- 기본 ----------
    @property
    def dt(self):
        return self.app.dt

    def say(self, t, secs=None):
        self.bubble.say(voice(self.kind, t), min(1.6, secs or 1.2))

    @property
    def spd(self):
        return max(0.2, min(1.5, float(self.app.settings.get("speed", 0.5))))

    def line(self, key):
        v = LINES[self.kind][key]
        return random.choice(v) if isinstance(v, list) else v

    def other(self):
        for q in self.app.pets:
            if q is not self:
                return q
        return None

    def set_act(self, a):
        if a != self.act:
            self.act = a
            self.at = 0.0

    def set_gen(self, g):
        if self.surf is None and self.gen is not None and self.act in ("jump",):
            self.pending = g
            return
        if self.kind == "momo" and self.surf is None and not self.drag and g is not None:
            g = self._land_then(g)       # 날던 중에 다른 행동이 오면 먼저 내려앉고 나서 함
        self.cleanup()
        self.gen = g

    def _land_then(self, g):
        yield from self.fly_to(self.floor(), self.x, apex=self.y)
        yield from g

    def cleanup(self):
        if self.held:
            self.drop_held()
        self.zoom = False
        self.petting = False
        self.big = 1.0
        self.sleeping = False
        if self.app.fetch_wait is self:
            self.app.fetch_wait = None
        self.inbox = False
        self.lift = 0.0

    def mouth(self):
        sc = self.big
        return QPointF(self.x + self.face * self.spr.w * 0.38 * sc, self.y - self.spr.h * 0.38 * sc)

    def drop_held(self, vx=0.0, vy=-200.0):
        h, self.held = self.held, None
        if not h:
            return
        if h["kind"] == "icon":
            self.app.fling_icon(h, self.mouth(), vx, vy, self)
        elif h["kind"] == "thing":
            t = h["thing"]
            t.held = False
            t.air, t.vx, t.vy = True, vx, vy

    def floor(self):
        return dict(id="floor", x1=self.app.scr().left() + 20, x2=self.app.scr().right() - 20, y=float(self.app.scr().bottom()))

    def surf_now(self):
        """서 있는 곳이 아직 유효하면 갱신된 dict, 아니면 None"""
        s = self.surf
        if s is None:
            return None
        if s["id"] == "floor":
            return self.floor()
        if isinstance(s["id"], str) and s["id"].startswith("ic"):
            ns = self.app.surface_like(s, self.x)
            if not ns:
                return None
            self.x += ns.get("dx", 0.0)
            self.y = ns["y"]
            return ns
        if not isinstance(s["id"], int):
            return s
        r = win_rect(s["id"])
        if not r or user32.IsZoomed(s["id"]):
            return None
        d = self.app.dpr()
        ns = dict(id=s["id"], x1=(r[0] + 12) / d, x2=(r[2] - 12) / d, y=r[1] / d)
        # 창이 움직이면 같이 타고 감
        self.x += ns["x1"] - s["x1"]
        self.y = ns["y"]
        return ns

    # ---------- 이동 제너레이터 ----------
    def wait(self, secs, act=None):
        if act:
            self.set_act(act)
        t = 0.0
        while t < secs:
            t += self.dt
            yield

    def walk_to(self, x, spd=90, act=None):
        s = self.surf or self.floor()
        x = max(s["x1"] + 8, min(s["x2"] - 8, x))
        self.set_act(act or ("run" if spd > 170 else "walk"))
        spd = spd * self.spd
        while abs(self.x - x) > 2:
            if self.surf is None:
                return
            self.face = 1 if x > self.x else -1
            self.x += self.face * min(spd * self.dt, abs(x - self.x))
            yield
        self.set_act("idle")

    def jump_to(self, surf, x, crouch=0.28):
        if self.kind == "momo":          # 모몽가는 점프 대신 날아감
            yield from self.fly_to(surf, x)
            return
        x = max(surf["x1"] + 10, min(surf["x2"] - 10, x))
        if abs(x - self.x) > 4:
            self.face = 1 if x > self.x else -1
        self.set_act("jump")
        self.at = 0.0
        t = 0.0
        while t < crouch:
            t += self.dt
            self.at = 0.0
            yield
        self.app.snd.play("tap")
        x0, y0, y1 = self.x, self.y, surf["y"]
        dx = x - x0
        dur = max(0.35, min(1.0, 0.32 + abs(dx) / 1400 + abs(y1 - y0) / 1600)) / max(0.6, self.spd ** 0.5)
        apex = min(y0, y1) - 50 - abs(dx) * 0.08
        c = 2 * apex - (y0 + y1) / 2
        self.surf = None
        t = 0.0
        self.at = 0.5
        while t < dur:
            t += self.dt
            u = min(1.0, t / dur)
            if isinstance(surf["id"], int):
                ns = win_rect(surf["id"])
                if ns:
                    y1 = ns[1] / self.app.dpr()
            self.x = x0 + dx * u
            self.y = (1 - u) ** 2 * y0 + 2 * u * (1 - u) * c + u * u * y1
            yield
        self.land(surf, y1 - y0)
        if self.pending:
            g, self.pending = self.pending, None
            self.cleanup()
            self.gen = g

    def fly_to(self, surf, x, apex=None):
        """모몽가: 날개(피막)를 펴고 둥실둥실 날아서 surf 위 x 에 착지"""
        x = max(surf["x1"] + 10, min(surf["x2"] - 10, x))
        self.face = 1 if x > self.x else -1
        self.set_act("fly")
        self.app.snd.play("pop")
        x0, y0 = self.x, self.y
        y1 = surf["y"]
        dx = x - x0
        if apex is None:
            apex = min(y0, y1) - 60 - abs(dx) * 0.12
        apex = max(self.app.scr().top() + self.spr.h + 10, apex)
        c = 2 * apex - (y0 + y1) / 2
        dist = abs(dx) + abs(y1 - y0)
        dur = max(0.8, dist / (230 * max(0.6, self.spd ** 0.5)))
        self.surf = None
        t = 0.0
        while t < dur:
            t += self.dt
            u = min(1.0, t / dur)
            if isinstance(surf["id"], str) and surf["id"].startswith("ic"):
                ns = self.app.surface_like(surf, x)
                if ns:
                    y1 = ns["y"]
            self.x = x0 + dx * u
            self.y = (1 - u) ** 2 * y0 + 2 * u * (1 - u) * c + u * u * y1 + math.sin(t * 7) * 6 * (1 - abs(2 * u - 1))
            yield
        self.land(surf, 0)
        if self.pending:
            g, self.pending = self.pending, None
            self.cleanup()
            self.gen = g

    def land(self, surf, drop):
        self.surf = dict(surf)
        self.y = surf["y"]
        self.surf["y"] = surf["y"]
        self.squash = 1.0
        self.set_act("idle")
        if drop > 150:
            self.app.fx.burst(self.x, self.y, 12)
            self.app.snd.play("thud")
            o = self.other()
            if o and o.surf and o.surf["id"] == surf["id"] and abs(o.x - self.x) < 60:
                o.squash = 1.0
                o.say("깨갱!" if o.kind == "dog" else "냥!?", 1.2)
                self.app.snd.play("yelp" if o.kind == "dog" else "meow")

    def b_fall(self):
        """자유 낙하 (던져졌거나 밟고 있던 창이 사라졌을 때)"""
        self.surf = None
        self.set_act("fall")
        while True:
            py = self.y
            self.vy = min(1800, self.vy + 1600 * self.dt)
            self.vx *= 0.995
            self.x += self.vx * self.dt
            self.y += self.vy * self.dt
            scr = self.app.scr()
            if self.x < scr.left() + 30:
                self.x, self.vx = scr.left() + 30, abs(self.vx) * 0.5
            if self.x > scr.right() - 30:
                self.x, self.vx = scr.right() - 30, -abs(self.vx) * 0.5
            if self.y < scr.top() + 40 and self.vy < 0:
                self.vy = abs(self.vy) * 0.3
            if self.vy > 0:
                cands = ([s for s in self.app.surfaces if s["id"] != "floor"] if self.kind in ("cat", "momo") else []) + [self.floor()]
                for s in cands:
                    if py <= s["y"] + 1 and self.y >= s["y"] and s["x1"] <= self.x <= s["x2"]:
                        imp = self.vy
                        self.vx = self.vy = 0.0
                        self.land(s, 200 if imp > 900 else 0)
                        if imp > 900:
                            self.say(random.choice(["어지러워...", "착지 성공!", "(빙글빙글)"]) if self.kind == "dog" else random.choice(["고양이는 항상 발로 착지한다냥", "흥.", "10점 만점에 10점"]), 1.6)
                        yield from self.wait(0.4)
                        return
            yield

    def surfaces_for_me(self):
        return [s for s in self.app.surfaces if s["id"] != "floor"] if self.kind in ("cat", "momo") else []

    def go_to(self, surf, x, spd=100):
        """다른 곳(창 꼭대기 등)으로 이동. 고양이는 바로 점프, 강아지는 바닥만"""
        cur = self.surf or self.floor()
        if cur["id"] == surf["id"]:
            yield from self.walk_to(x, spd)
            return
        land = max(surf["x1"] + 14, min(surf["x2"] - 14, x))
        off = max(cur["x1"] + 10, min(cur["x2"] - 10, land))
        if abs(off - land) < 30 and surf["y"] < cur["y"]:
            off = max(cur["x1"] + 10, min(cur["x2"] - 10, land + (-90 if land > self.app.scr().center().x() else 90)))
        if abs(self.x - off) > 300 and surf["id"] != "floor":
            yield from self.walk_to(off, spd)
        else:
            yield from self.walk_to(off, spd)
        yield from self.jump_to(surf, land, 0.08 if self.zoom else 0.28)
        yield from self.walk_to(x, spd)

    def to_floor(self):
        if self.surf and self.surf["id"] != "floor":
            yield from self.jump_to(self.floor(), self.x + self.face * 80, 0.15)

    # ---------- 매 프레임 ----------
    def tick(self):
        dt = self.dt
        self.at += dt
        self.squash = max(0.0, self.squash - dt * 4)
        if self.surf is not None and not self.drag:
            ns = self.surf_now()
            if ns is None or not (ns["x1"] - 30 <= self.x <= ns["x2"] + 30):
                self.surf = None
                self.set_gen(self.b_fall())
            else:
                self.surf = ns
                self.y = ns["y"]
        s = self.stats
        sl = self.sleeping
        s["full"] = max(0.0, s["full"] - dt * (0.05 if sl else 0.1))
        s["energy"] = max(0.0, min(100.0, s["energy"] + dt * (1.2 if sl else (-0.25 if self.zoom else -0.06))))
        dirty = sum(1 for t in self.app.things if t.kind == "poop" and time.time() - t.born > 20)
        s["happy"] = max(0.0, min(100.0, s["happy"] - dt * (0.05 + (0.1 if s["full"] < 20 else 0) + 0.05 * dirty)))
        if not sl:
            self.poop_t -= dt * (1.0 if s["full"] > 50 else 0.6)
        if self.drag:
            pass
        else:
            if self.gen is None:
                self.gen = self.app.choose(self)
            try:
                next(self.gen)
            except StopIteration:
                self.gen = None
        if self.held:
            m = self.mouth()
            if self.held["kind"] == "icon":
                self.app.place_icon(self.held, m.x() + random.uniform(-3, 3) * (self.act in ("chew", "dig")), m.y() + 10)
            elif self.held["kind"] == "cursor":
                cur = QCursor.pos()
                lx, ly = self.held["last"]
                if abs(cur.x() - lx) + abs(cur.y() - ly) > 60:      # 사용자가 세게 흔들면 뺏어옴
                    self.held = None
                    self.say("뺏겼다...", 1.4)
                else:
                    if IS_WIN:
                        d = self.app.dpr()
                        user32.SetCursorPos(int(m.x() * d), int(m.y() * d))
                    self.held["last"] = (int(m.x()), int(m.y()))
            elif self.held["kind"] == "thing":
                t = self.held["thing"]
                t.x, t.y = m.x(), m.y() + t.height() * 0.5
                t.place()
            elif self.held["kind"] == "paper":
                pts = self.held["thing"].pts
                lp = pts[-1]
                mx, my = m.x() - self.held["thing"].x, self.y - 4 - self.held["thing"].y
                if math.hypot(mx - lp[0], my - lp[1]) > 14:
                    pts.append((mx, my + math.sin(len(pts)) * 3))
                    self.held["thing"].update()
        if self.sleeping and random.random() < dt * 0.8:
            self.app.fx.add(x=self.x + self.face * 20, y=self.y - self.spr.h * 0.6, vy=-25, vx=8, ch="💤", size=16, life=1.6)
        self.place()

    def place(self):
        sc = self.big
        w, h = int((self.spr.w + 20) * sc), int((self.spr.h + 10) * sc)
        if self.width() != w or self.height() != h:
            self.resize(w, h)
        self.move(int(self.x - w / 2), int(self.y - h + self.spr.pad * sc + 2 - getattr(self, "lift", 0.0)))
        self.bubble.place(self.x, self.y - (self.spr.h - self.spr.pad) * sc - 4, self.app.scr())
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.big != 1.0)
        bow = self.act == "eat" and "eat" not in self.spr.frames      # 먹는 그림 없음 → 선 자세로 고개 숙이기
        if bow:
            pm = self.spr.get("walk", 0, self.face)
        else:
            pm = self.spr.get(self.act, self.at * (self.spd if self.act in MOVE_ACTS else 1.0), self.face)
        sc = self.big
        sq = self.squash * 0.15
        w, h = pm.width() * sc * (1 + sq), pm.height() * sc * (1 - sq)
        rot = 0.0
        if self.act == "spin":
            rot = math.sin(self.at * 20) * 8
        px = self.width() / 2
        if bow:      # 뒷발을 축으로 앞으로 숙이고 냠냠 끄덕
            rot = self.face * (18 + 4 * math.sin(self.at * 11))
            px -= self.face * w * 0.3
            p.translate(px, self.height() - 2)
            p.rotate(rot)
            p.drawPixmap(QRectF(-w / 2 + self.face * w * 0.3, -h, w, h), pm, QRectF(pm.rect()))
            return
        p.translate(px, self.height() - 2)
        p.rotate(rot)
        p.drawPixmap(QRectF(-w / 2, -h, w, h), pm, QRectF(pm.rect()))
        if self.held and self.held["kind"] == "emoji":
            m = self.mouth()
            emoji(p, m.x() - self.x, m.y() - self.y + 4, 24, self.held["ch"])

    # ---------- 마우스: 문지르기 = 쓰다듬기, 꾹 누르고 끌기 = 들기 (설정은 🐾 버튼에서) ----------
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self.drag = None
        self.press = dict(t=time.time(), pos=QCursor.pos(), moved=0.0, rub=0.0, last=QCursor.pos(), hist=[])
        self.app.snd_unlock = True
        pr = self.press
        QTimer.singleShot(350, lambda: self.try_grab(pr))

    def try_grab(self, pr):
        """누른 채로 0.35초 가만히 있으면 들어 올림 (그다음 끌고 다니기)"""
        if self.press is not pr or self.drag or pr["moved"] >= 25:
            return
        self.drag = True
        self.cleanup()
        self.surf = None
        self.gen = None
        self.set_act("held")
        self.setCursor(Qt.ClosedHandCursor)
        self.app.snd.play("yelp" if self.kind == "dog" else "mew")
        cur = QCursor.pos()
        self.x, self.y = cur.x(), cur.y() + self.spr.h * 0.35
        self.place()
        self.say(random.choice(["어딜 데려가!", "내려줘...", "높다!"]), 1.2)

    def mouseMoveEvent(self, e):
        pr = getattr(self, "press", None)
        if not pr:
            return
        cur = QCursor.pos()
        d = math.hypot(cur.x() - pr["last"].x(), cur.y() - pr["last"].y())
        pr["last"] = cur
        pr["moved"] += d
        pr["hist"] = (pr["hist"] + [(time.time(), cur)])[-6:]
        if self.drag:
            self.x, self.y = cur.x(), cur.y() + self.spr.h * 0.35
            self.place()
            return
        if time.time() - pr["t"] > 0.45 and pr["moved"] < 25:
            # 꾹 누르고 있다가 끌기 → 들어올림
            self.drag = True
            self.cleanup()
            self.surf = None
            self.gen = None
            self.set_act("held")
            self.say(random.choice(["어딜 데려가!", "내려줘...", "높다!"]), 1.2)
            return
        if pr["moved"] > 20:
            if not self.petting:
                self.tapn += 1
                if not (self.held and self.held.get("keep")):
                    self.set_gen(self.b_petted())
            pr["rub"] += d
            self.rub_t = time.time()
            self.stats["happy"] = min(100.0, self.stats["happy"] + d * 0.015)
            if pr["rub"] > 70:
                pr["rub"] = 0
                if time.time() - getattr(self, "coin_rub", 0) > 0.8:
                    self.coin_rub = time.time()
                    self.app.add_coins(1, cur.x(), cur.y() - 34)
                self.app.fx.add(x=cur.x() + random.uniform(-10, 10), y=cur.y() - 10, vy=-50, ch=random.choice("💗💕💖"), size=20, life=1.1)
                if self.kind == "cat":
                    self.app.snd.play("purr")

    def mouseReleaseEvent(self, e):
        pr = getattr(self, "press", None)
        self.press = None
        if self.drag:
            self.drag = None
            h = (pr or {}).get("hist") or []
            if len(h) >= 2:
                (t0, p0), (t1, p1) = h[0], h[-1]
                dtt = max(0.01, t1 - t0)
                self.vx, self.vy = (p1.x() - p0.x()) / dtt * 0.6, (p1.y() - p0.y()) / dtt * 0.6
            self.gen = self.b_fall()
            return
        self.setCursor(Qt.OpenHandCursor)
        if pr and pr["moved"] <= 20:
            self.tapn += 1
            if not (self.held and self.held.get("keep")):
                self.set_gen(self.b_tap())

    def mouseDoubleClickEvent(self, e):
        self.set_gen(self.b_tap())

    # =====================================================================
    # 돌봄 행동
    # =====================================================================
    def b_tap(self):
        if self.sleeping or self.act == "sleep":
            self.say("zZ... 깨우지 마", 1.4)
            yield from self.wait(1.2, "sleep")
            return
        self.say(self.line("tap"), 1.6)
        self.app.snd.play("mew" if self.kind in ("cat", "momo") else "bark")
        yield from self.wait(1.5, "sit" if self.kind == "cat" else "angry" if self.kind == "momo" else "happy")

    def b_petted(self):
        self.petting = True
        if self.kind == "momo":          # 모몽가는 쓰다듬으면 화냄 (그래도 기분은 좋아짐)
            self.set_act("angry")
            self.app.snd.play("mew")
            self.rub_t = time.time()
            nxt = 0.0
            while time.time() - getattr(self, "rub_t", 0) < 0.6:
                nxt -= self.dt
                if nxt <= 0:
                    nxt = random.uniform(0.6, 1.1)
                    self.squash = 0.6
                    self.app.fx.add(x=self.x + random.uniform(-30, 30), y=self.y - self.spr.h * 0.8, vy=-40, ch="💢", size=22, life=0.8)
                    self.app.snd.play(random.choice(["mew", "hiss"]))
                yield
            self.petting = False
            self.say("흥!", 1.0)
            yield from self.wait(1.2, "angry")
            yield from self.wait(0.8, "sit")
            return
        self.set_act("happy")
        over, lim = 0.0, random.uniform(4, 8)
        self.rub_t = time.time()
        warned = False
        while time.time() - getattr(self, "rub_t", 0) < 0.6:
            over += self.dt
            if self.kind == "cat" and over > lim - 1.3 and not warned:
                warned = True
                self.say("(꼬리 탁탁...)", 1.2)
            if self.kind == "cat" and over > lim:
                self.set_act("hiss")
                self.app.snd.play("hiss")
                self.say("앙!", 1.0)
                c = QCursor.pos()
                self.app.fx.add(x=c.x(), y=c.y(), vy=-30, ch="💢", size=28, life=1.0)
                self.app.toast(f"{josa(self.name)} 물었다! 고양이는 너무 오래 만지면 싫어해요")
                self.press = None
                self.petting = False
                yield from self.wait(0.5)
                yield from self.walk_to(self.x + (220 if self.x < self.app.scr().center().x() else -220), 260)
                return
            yield
        self.petting = False
        if self.kind == "dog":
            self.say("또 해줘!", 1.2)
        yield from self.wait(0.6, "sit")

    def b_eat(self):
        bowl = self.app.bowl(self.kind)
        if not bowl:
            return
        yield from self.to_floor()
        inbowl = self.kind in BOWL_IN_EAT and "eat" in self.spr.frames
        # 먹는 그림이 없으면 선 자세로 고개를 숙여 그릇에 얼굴을 박고 먹음 (머리가 그릇 위에 오게 가까이)
        gap = self.spr.w * EAT_BOWL[self.kind][0] / 150 if inbowl else (self.spr.w * self.big * 0.27 if "eat" not in self.spr.frames else 40)
        yield from self.walk_to(bowl.x + (-gap if self.x < bowl.x else gap), 130 if self.kind == "cat" else 180)
        self.face = 1 if bowl.x > self.x else -1
        self.x = bowl.x - self.face * gap
        self.set_act("eat")
        if inbowl:
            bowl.hide()
        t = 0.0
        while bowl.food > 0 and t < 6 and bowl in self.app.things:
            t += self.dt
            bowl.food = max(0.0, bowl.food - 20 * self.dt)
            self.stats["full"] = min(100.0, self.stats["full"] + 9 * self.dt)
            if random.random() < self.dt * 3:
                self.app.snd.play("chomp")
            bowl.update()
            yield
        if inbowl and bowl in self.app.things:
            bowl.show()
        self.poop_t = min(self.poop_t, random.uniform(15, 30))
        self.stats["happy"] = min(100.0, self.stats["happy"] + 5)
        self.say(self.line("eat"), 1.4)
        yield from self.wait(1.0, "sit")
        if bowl.food <= 0:
            self.app.remove_thing(bowl)
        if self.kind == "dog":
            cb = self.app.bowl("cat")
            if cb and cb.food > 10 and self.stats["full"] < 98:
                yield from self.d_steal_food()

    def b_poop(self):
        yield from self.to_floor()
        if self.kind == "cat":
            lb = self.app.litter()
            if lb.count >= 2:
                yield from self.walk_to(lb.x - 90, 110)
                self.set_act("poop")
                self.say("화장실이 더러워서 여기 쌀 거냥", 2)
                yield from self.wait(2)
                self.app.add_thing("poop", self.x - self.face * self.spr.w * 0.28, self.y, 56, 64)
                self.app.toast(f"{josa(self.name)} 화장실 옆에 똥을 쌌다! 모래 좀 치워줘요")
            else:
                yield from self.walk_to(lb.x, 110)
                self.set_act("poop")
                yield from self.wait(2.2)
                lb.count += 1
                lb.update()
                self.set_act("dig")
                for _ in range(12):
                    self.app.fx.burst(lb.x, lb.y - 16, 1, QColor(189, 180, 164), 180, 900, 4)
                    yield from self.wait(0.1)
        else:
            for _ in range(3):
                self.face = -self.face
                yield from self.wait(0.35, "walk")
            self.set_act("poop")
            yield from self.wait(2)
            self.app.add_thing("poop", self.x - self.face * self.spr.w * 0.28, self.y, 56, 64)
            self.app.toast(f"{josa(self.name)} 똥을 쌌다 💩 클릭해서 치워주세요")
            self.set_act("dig")
            for _ in range(8):
                self.app.fx.burst(self.x - self.face * 20, self.y, 1)
                yield from self.wait(0.12)
        self.app.snd.play("plop")
        self.poop_t = random.uniform(90, 160)
        if random.random() < 0.55:
            self.zoom = True
            self.say("똥 싸고 우다다!", 1.2)
            scr = self.app.scr()
            for i in range(3):
                yield from self.walk_to(random.uniform(scr.left() + 50, scr.center().x()) if i % 2 else random.uniform(scr.center().x(), scr.right() - 50), 420)
            self.zoom = False

    def b_sleep(self):
        bed = self.app.decor_thing("bed")
        if bed and (self.kind == "dog" or random.random() < 0.5):
            yield from self.to_floor()
            yield from self.walk_to(bed.x, 90)
            self.lift = bed.height() * 0.22      # 방석 안에 쏙 들어가 눕기
        elif self.kind in ("cat", "momo"):
            tops = self.surfaces_for_me()
            if tops and random.random() < 0.6:
                s = random.choice(tops)
                yield from self.go_to(s, random.uniform(s["x1"] + 20, s["x2"] - 20))
        else:
            yield from self.to_floor()
            for _ in range(2):
                self.face = -self.face
                yield from self.wait(0.3, "walk")
        self.set_act("sleep")
        self.sleeping = True
        while self.stats["energy"] < 99 or self.app.night:
            if not self.app.night and self.stats["energy"] >= 99:
                break
            yield
        self.sleeping = False
        self.say("(기지개~)" if self.kind == "cat" else "잘 잤다멍!", 1.3)
        yield from self.wait(1, "idle")

    def b_treat(self, t):
        """상점에서 산 간식: 가서 물고 와작와작"""
        yield from self.to_floor()
        if t not in self.app.things:
            return
        if self.kind == "momo" and t.key == "choco" and "choco" in self.spr.frames:
            # 모몽가 초콜릿: 주워서 두 손으로 들고 먹기 (그림에 초콜릿이 같이 있음)
            self.say("!!", 0.8)
            yield from self.walk_to(t.x, 200, "walk")
            if t not in self.app.things:
                return
            self.app.remove_thing(t)
            self.set_act("choco")
            tt = 0.0
            while tt < 5.0:
                tt += self.dt
                if random.random() < self.dt * 3:
                    self.app.snd.play("chomp")
                if random.random() < self.dt * 1.5:
                    self.app.fx.add(x=self.x + random.uniform(-30, 30), y=self.y - self.spr.h * 0.9, vy=-30, ch="✨", size=16, life=0.9)
                yield
            self.stats["full"] = min(100.0, self.stats["full"] + 20)
            self.stats["happy"] = min(100.0, self.stats["happy"] + 25)
            self.app.fx.add(x=self.x, y=self.y - self.spr.h * 0.8, vy=-40, ch="💕", size=22)
            self.say("맛있다!", 1.2)
            yield from self.wait(1.2, "sit")
            return
        self.say("!!", 0.8)
        yield from self.walk_to(t.x - (1 if t.x > self.x else -1) * 26, 240, "run")
        if t not in self.app.things:
            return
        self.face = 1 if t.x > self.x else -1
        t.held = True
        self.held = dict(kind="thing", thing=t, keep=True)
        self.set_act("chew" if self.kind == "dog" else "eat")
        tt = 0.0
        while tt < (5.0 if t.key == "bone" else 3.0):
            tt += self.dt
            if random.random() < self.dt * 4:
                self.app.snd.play("chomp")
                m = self.mouth()
                self.app.fx.burst(m.x(), m.y(), 2, QColor(214, 170, 110), 80, 300, 4)
            yield
        self.held = None
        self.app.remove_thing(t)
        self.stats["full"] = min(100.0, self.stats["full"] + (35 if t.key == "can" else 15))
        self.stats["happy"] = min(100.0, self.stats["happy"] + 15)
        self.app.fx.add(x=self.x, y=self.y - self.spr.h * 0.8, vy=-40, ch="💕", size=22)
        self.say("좋아!", 1.2)
        yield from self.wait(1.2, "happy")

    def b_toy(self, t, rounds=5):
        """상점에서 산 장난감: 고양이는 앞발로 툭툭, 강아지는 물고 흔들다 던짐"""
        yield from self.to_floor()
        for _ in range(rounds):
            if t not in self.app.things:
                return
            while t.air and t in self.app.things:
                yield from self.walk_to(t.x, 300, "run")
                yield
            yield from self.walk_to(t.x - (1 if t.x > self.x else -1) * 30, 260, "run")
            self.face = 1 if t.x > self.x else -1
            if self.kind == "cat":
                self.set_act("paw")
                yield from self.wait(0.35)
                self.app.snd.play("tap")
                t.air, t.vx, t.vy = True, self.face * random.uniform(180, 360), -random.uniform(150, 380)
            else:
                t.held = True
                self.held = dict(kind="thing", thing=t, keep=True)
                self.set_act("chew")
                for _ in range(3):
                    self.app.snd.play("pop" if t.key == "duck" else "chomp")
                    yield from self.wait(0.35)
                self.drop_held(self.face * random.uniform(200, 420), -random.uniform(500, 800))
            self.stats["happy"] = min(100.0, self.stats["happy"] + 5)
            self.stats["energy"] = max(0.0, self.stats["energy"] - 1.5)
            yield from self.wait(0.4, "happy")
        yield from self.wait(1.0, "sit")

    def b_wander(self):
        s = self.surf or self.floor()
        tx = random.uniform(s["x1"] + 10, s["x2"] - 10)
        if abs(tx - self.x) > 500:
            tx = self.x + math.copysign(random.uniform(150, 500), tx - self.x)
        yield from self.walk_to(tx, 70)
        yield from self.wait(random.uniform(2.5, 6), random.choice(["sit", "idle", "sit", "idle"]))

    # ---------- 모몽가 ----------
    def air_point(self):
        scr = self.app.scr()
        return random.uniform(scr.left() + 80, scr.right() - 80), random.uniform(scr.top() + 160, scr.bottom() - 220)

    def fly_path(self, pts, spd=230):
        """공중 지점들을 차례로 둥실둥실 날아감 (착지 안 함)"""
        self.surf = None
        self.set_act("fly")
        t = 0.0
        for tx, ty in pts:
            x0, y0 = self.x, self.y
            d = math.hypot(tx - x0, ty - y0)
            dur = max(0.5, d / (spd * max(0.6, self.spd ** 0.5)))
            self.face = 1 if tx > x0 else -1
            k = 0.0
            while k < dur:
                k += self.dt
                t += self.dt
                u = min(1.0, k / dur)
                e = u * u * (3 - 2 * u)
                self.x = x0 + (tx - x0) * e
                self.y = y0 + (ty - y0) * e + math.sin(t * 6) * 5
                yield

    def land_somewhere(self):
        tops = self.surfaces_for_me()
        if tops and random.random() < 0.55:
            s = random.choice(tops)
            yield from self.fly_to(s, random.uniform(s["x1"] + 15, s["x2"] - 15), apex=self.y)
        else:
            yield from self.fly_to(self.floor(), self.x + self.face * random.uniform(60, 220), apex=self.y)

    def m_fly(self):
        self.say(random.choice(["찍!", "날아라~", "(둥실)"]), 1.2)
        yield from self.wait(0.3, "jump")
        pts = [self.air_point() for _ in range(random.randint(2, 4))]
        yield from self.fly_path(pts)
        yield from self.land_somewhere()
        yield from self.wait(random.uniform(1.5, 3), "sit")

    def m_glide(self):
        """제일 높은 아이콘에 올라가서 반대편 바닥까지 길게 활공"""
        tops = self.surfaces_for_me()
        if tops:
            s = min(tops, key=lambda q: q["y"])
            yield from self.go_to(s, (s["x1"] + s["x2"]) / 2, 110)
        else:
            yield from self.fly_path([self.air_point()])
        yield from self.wait(1.0, "idle")
        self.say("간다~!", 1)
        scr = self.app.scr()
        tx = scr.right() - 100 if self.x < scr.center().x() else scr.left() + 100
        self.surf = None
        self.set_act("fall")          # 피막 활짝 편 자세
        self.face = 1 if tx > self.x else -1
        x0, y0, y1 = self.x, self.y, float(scr.bottom())
        dur = max(1.6, abs(tx - x0) / 260)
        t = 0.0
        while t < dur:
            t += self.dt
            u = min(1.0, t / dur)
            self.x = x0 + (tx - x0) * u
            self.y = y0 + (y1 - y0) * (u ** 1.6) + math.sin(t * 5) * 8 * (1 - u)
            yield
        self.land(self.floor(), 0)
        yield from self.wait(1.2, "sit")

    def m_tantrum(self):
        yield from self.to_floor()
        self.say("찍찍찍!!", 1.4)
        t, nxt = 0.0, 0.0
        self.set_act("angry")
        while t < random.uniform(2.5, 4):
            t += self.dt
            nxt -= self.dt
            if nxt <= 0:
                nxt = 0.45
                self.squash = 0.8
                self.app.fx.burst(self.x, self.y, 4, size=4)
                self.app.snd.play("tap")
                if random.random() < 0.4:
                    self.app.fx.add(x=self.x + random.uniform(-30, 30), y=self.y - self.spr.h * 0.8, vy=-40, ch="💢", size=22, life=0.8)
            yield
        yield from self.wait(1.5, "sit")

    def m_follow(self):
        """커서 근처를 따라 날아다니기"""
        self.say("찍?", 1)
        t = 0.0
        while t < random.uniform(5, 8):
            c = QCursor.pos()
            tx, ty = c.x() - self.face * 70, c.y() + 40
            scr = self.app.scr()
            ty = min(ty, scr.bottom() - 60)
            yield from self.fly_path([(tx, ty)], 300)
            t += 0.6
            yield from self.wait(0.25, "fly")
            t += 0.25
        yield from self.land_somewhere()

    def b_beg(self):
        b = self.app.bowl(self.kind)
        yield from self.to_floor()
        self.say(self.line("hungry"), 2.2)
        yield from self.wait(2.5, "sit")

    def b_chase_toy(self):
        while self.app.toy_until > time.time():
            c = QCursor.pos()
            tx, ty = c.x(), c.y()
            if abs(tx - self.x) > 70:
                yield from self.walk_to(tx - self.face * 40, 320)
                if self.surf is None:
                    return
            else:
                self.face = 1 if tx > self.x else -1
                yield from self.wait(0.3, "jump")
                if self.app.toy_until <= time.time():
                    break
                if ty < self.y - 30:
                    target = dict(id="floor", x1=tx - 1, x2=tx + 1, y=self.y)
                    # 제자리 높이 점프
                    x0, y0 = self.x, self.y
                    hgt = min(self.y - ty, 420)
                    t, dur = 0.0, 0.6
                    self.surf_backup = self.surf
                    self.set_act("jump")
                    self.at = 0.5
                    while t < dur:
                        t += self.dt
                        u = t / dur
                        self.x = x0 + (tx - x0) * u
                        self.y = y0 - 4 * hgt * u * (1 - u)
                        yield
                    self.x, self.y = tx, y0
                    self.squash = 0.8
                self.set_act("paw")
                self.app.snd.play("mew")
                self.stats["happy"] = min(100.0, self.stats["happy"] + 4)
                self.stats["energy"] = max(0.0, self.stats["energy"] - 1)
                self.app.fx.add(x=self.x, y=self.y - self.spr.h * 0.7, vy=-40, ch="💕", size=20)
                yield from self.wait(0.35)
            yield

    # =====================================================================
    # 고양이 장난
    # =====================================================================
    def c_knock_icon(self):
        ic = self.app.pick_icon()
        if not ic:
            return (yield from self.c_climb())
        gx, gy = ic["cx"], ic["bottom"]
        dirn = 1 if gx > self.app.scr().center().x() else -1      # 가까운 화면 가장자리 반대쪽에서 밀기... 대신 화면 바깥쪽으로 밀어냄
        dirn = -1 if gx < self.app.scr().center().x() else 1
        top = gy - ic["h"] / self.app.dpr() + 6          # 아이콘 윗변 (그 위에 올라섬)
        stand = dict(id="icon", x1=gx - 30, x2=gx + 30, y=top)
        yield from self.to_floor()
        yield from self.walk_to(gx - dirn * 160, 140)
        self.say(random.choice(["저거...", "(빤히)", "..."]), 1.2)
        yield from self.wait(0.6, "sit")
        # 아이콘 옆으로 점프해서 착지 (아이콘 줄 위에 '서' 있는 것처럼)
        yield from self.jump_to(stand, gx - dirn * 6, 0.35)
        self.surf = None
        self.face = dirn
        self.set_act("sit")
        self.say("...", 1.0)
        t = 0.0
        while t < 1.0:
            t += self.dt
            yield
        for i in range(3):
            self.set_act("paw")
            self.app.snd.play("tap")
            ic["cx"] += dirn * 6
            self.app.place_icon(ic, ic["cx"], ic["bottom"])
            yield from self.wait_air(0.25)
            self.set_act("sit")
            yield from self.wait_air(0.35)
            if i == 1:
                self.say("(나 쳐다보면서 툭)", 1.2)
        self.set_act("paw")
        self.app.fling_icon(ic, QPointF(ic["cx"], ic["bottom"]), dirn * random.uniform(160, 300), -random.uniform(150, 300), self)
        self.app.snd.play("tap")
        yield from self.wait_air(0.6)
        self.say(random.choice(["냥.", "그래서?", "중력 실험 완료", "방금 뭐 떨어졌어?"]), 1.8)
        self.stats["happy"] = min(100.0, self.stats["happy"] + 6)
        yield from self.wait_air(1.2, "sit")
        yield from self.c_leap_down()

    def wait_air(self, secs, act=None):
        """공중(아이콘 줄 위)에서 버티며 기다리기"""
        if act:
            self.set_act(act)
        t = 0.0
        while t < secs:
            t += self.dt
            yield

    def c_leap_down(self):
        if self.surf and self.surf["id"] == "floor":
            return
        scr = self.app.scr()
        o = self.other()
        tx = random.uniform(scr.left() + 80, scr.right() - 80)
        if o and o.surf and o.surf["id"] == "floor" and random.random() < 0.5:
            tx = o.x
            self.say("기습!", 1)
        else:
            self.say(random.choice(["간다!", "슈퍼캣!", "야옹~!"]), 1)
        self.set_act("jump")
        yield from self.wait_air(0.7, "jump")
        self.app.snd.play("meow")
        if self.surf is None:
            self.surf = dict(id="air", x1=self.x - 1, x2=self.x + 1, y=self.y)
        yield from self.jump_to(self.floor(), tx, 0.02)

    def c_climb(self):
        tops = self.surfaces_for_me()
        if not tops:
            return (yield from self.c_zoom())
        s = random.choice(tops)
        yield from self.go_to(s, random.uniform(s["x1"] + 20, s["x2"] - 20), 120)
        if not self.surf or self.surf["id"] != s["id"]:
            return
        yield from self.wait(random.uniform(1.5, 3), "loaf")
        self.say(random.choice(["(내려다보는 중)", "냥~", "..."]), 1.6)
        yield from self.wait(random.uniform(3, 6), "loaf")
        if random.random() < 0.6:
            yield from self.c_leap_down()

    def c_hang(self):
        tops = self.surfaces_for_me()
        if not tops:
            return (yield from self.c_zoom())
        s = random.choice(tops)
        x = random.uniform(s["x1"] + 30, s["x2"] - 30)
        yield from self.to_floor()
        yield from self.walk_to(x, 140)
        self.set_act("jump")
        yield from self.wait(0.3)
        # 살짝 모자란 점프 → 가장자리에 매달림
        y0 = self.y
        target = s["y"] + self.spr.h * 0.55
        t, dur = 0.0, 0.45
        self.surf = None
        while t < dur:
            t += self.dt
            u = min(1, t / dur)
            self.y = y0 + (target - y0) * (1 - (1 - u) ** 2)
            yield
        self.set_act("hang")
        self.say(random.choice(["으으... 미끄러진다냥", "도와줘!", "(발버둥)"]), 1.8)
        t = 0.0
        while t < random.uniform(2.5, 4):
            t += self.dt
            ns = self.app.surface_like(s, self.x)
            if not ns:
                break
            self.y = ns["y"] + self.spr.h * 0.55
            yield
        ns = self.app.surface_like(s, self.x)
        if random.random() < 0.5 and ns:
            self.say("영차!", 1)
            yield from self.jump_to(ns, self.x, 0.05)
            yield from self.wait(2, "loaf")
        else:
            self.say("으앗!", 1)
            self.vx, self.vy = 0.0, 0.0
            yield from self.b_fall()

    def c_zoom(self):
        self.zoom = True
        self.say("우다다다다!", 1.4)
        self.app.snd.play("mew")
        scr = self.app.scr()
        for i in range(6):
            tops = self.surfaces_for_me()
            if tops and random.random() < 0.35:
                s = random.choice(tops)
                yield from self.go_to(s, random.uniform(s["x1"] + 14, s["x2"] - 14), 420)
            else:
                if self.surf and self.surf["id"] != "floor":
                    yield from self.jump_to(self.floor(), self.x + self.face * 140, 0.05)
                yield from self.walk_to(random.uniform(scr.left() + 40, scr.right() - 40), 460)
        self.zoom = False
        self.say("헥헥", 1)
        yield from self.wait(1.2, "sit")

    def c_pounce(self):
        if not self.app.settings.get("cursor", True):
            return (yield from self.c_zoom())
        yield from self.to_floor()
        c = QCursor.pos()
        yield from self.walk_to(c.x() - self.face * 150, 180)
        c = QCursor.pos()
        self.face = 1 if c.x() > self.x else -1
        self.say("(엉덩이 씰룩씰룩)", 1.2)
        self.set_act("jump")
        t = 0.0
        while t < 1.0:
            t += self.dt
            self.at = 0
            self.x += math.sin(t * 40) * 0.6
            yield
        c = QCursor.pos()
        x0, y0 = self.x, self.y
        tx, ty = c.x(), min(self.y - 10, c.y() + self.spr.h * 0.5)
        self.surf = None
        t, dur = 0.0, 0.5
        self.app.snd.play("mew")
        while t < dur:
            t += self.dt
            u = min(1.0, t / dur)
            self.x = x0 + (tx - x0) * u
            self.y = y0 + (ty - y0) * u - math.sin(math.pi * u) * 60
            yield
        cc = QCursor.pos()
        if math.hypot(cc.x() - tx, cc.y() - (ty - self.spr.h * 0.5)) < 120:
            self.say("잡았다!", 1.2)
            if IS_WIN:
                d = self.app.dpr()
                for k in range(8):
                    user32.SetCursorPos(int(cc.x() * d), int((cc.y() + k * 6) * d))
                    yield
        else:
            self.say("놓쳤다냥...", 1.2)
        self.vx, self.vy = 0.0, 0.0
        yield from self.b_fall()

    def c_bird(self):
        tops = self.surfaces_for_me()
        if tops:
            s = min(tops, key=lambda q: q["y"])
            yield from self.go_to(s, (s["x1"] + s["x2"]) / 2, 120)
        scr = self.app.scr()
        fromL = random.random() < 0.5
        self.app.fx.birds.append(dict(ch=random.choice(["🐦", "🐤", "🕊️"]), x=scr.left() - 40 if fromL else scr.right() + 40,
                                      y=scr.top() + random.uniform(60, 160), vx=140 if fromL else -140))
        self.set_act("sit")
        self.say("깍깍깍깍...", 2.4)
        t = 0.0
        while t < 3:
            t += self.dt
            if self.app.fx.birds:
                self.face = 1 if self.app.fx.birds[-1]["x"] > self.x else -1
            yield
        self.say("(꼬리 탁탁)", 1.3)
        yield from self.wait(1.2, "sit")

    def c_box(self):
        scr = self.app.scr()
        box = self.app.find("box")
        if not box:
            box = self.app.add_thing("box", random.uniform(scr.left() + 150, scr.right() - 150), scr.bottom(), 90, 70)
            self.app.toast("📦 택배 상자가 도착했다")
            self.app.snd.play("pop")
        yield from self.to_floor()
        yield from self.walk_to(box.x - self.face * 120, 110)
        self.face = 1 if box.x > self.x else -1
        self.say("맞으면 들어간다", 1.4)
        yield from self.wait(1, "sit")
        yield from self.jump_to(self.floor(), box.x, 0.25)
        box.raise_()
        self.inbox = True
        self.y = scr.bottom() - 18
        yield from self.wait(random.uniform(5, 9), "loaf")
        self.inbox = False
        self.y = scr.bottom()
        yield from self.walk_to(box.x + random.choice([-140, 140]), 80)

    def c_scratch(self):
        yield from self.to_floor()
        scr = self.app.scr()
        yield from self.walk_to(random.uniform(scr.left() + 120, scr.right() - 120), 100)
        self.set_act("scratch")
        self.say("벅벅벅", 1.6)
        for _ in range(5):
            self.app.snd.play("scratch")
            yield from self.wait(0.45)
        self.app.add_thing("scratch", self.x + self.face * 30, self.y - self.spr.h * 0.35, 62, 70)
        self.app.toast(f"{josa(self.name)} 화면을 긁어놨다 (클릭하면 지워져요)")
        yield from self.wait(0.8, "sit")

    def c_hairball(self):
        self.set_act("hiss")
        self.say("켁... 켁...", 2)
        for _ in range(4):
            self.app.snd.play("hiss")
            self.squash = 0.5
            yield from self.wait(0.45)
        m = self.mouth()
        self.app.add_thing("hair", m.x(), self.y, 40, 34, ch="🧶")
        self.app.snd.play("plop")
        self.app.toast(f"{josa(self.name)} 헤어볼을 토했다")
        self.say("개운하다", 1.2)
        yield from self.wait(1, "sit")
        yield from self.walk_to(self.x - self.face * 160, 80)

    def c_notepad(self):
        if not (IS_WIN and self.app.settings.get("notepad", True)):
            return (yield from self.c_zoom())
        self.say("따뜻한 키보드 어디 있냥", 1.5)
        try:
            subprocess.Popen(["notepad.exe"])
        except Exception:
            return
        hwnd = None
        t = 0.0
        while t < 4 and not hwnd:
            t += self.dt
            h = user32.GetForegroundWindow()
            if h and (window_class(h) == "Notepad" or any(k in foreground_title() for k in ("메모장", "Notepad", "제목 없음", "Untitled"))):
                hwnd = h
            yield
        if not hwnd:
            return
        r = win_rect(hwnd)
        d = self.app.dpr()
        if r:
            s = dict(id=int(hwnd), x1=(r[0] + 12) / d, x2=(r[2] - 12) / d, y=r[1] / d)
            yield from self.go_to(s, (s["x1"] + s["x2"]) / 2, 160)
        self.set_act("loaf")
        self.say("여기 따뜻하다냥", 1.4)
        gib = "ㅁㄴㅇㄹㅁㄴㅇㄹ;;;;;;ㅋㅋㅋㅋ ㅂㅈㄷㄱ 0000000ㅣㅣㅣㅣ ㅠㅠㅠ 냥냥냥 ]]]]]"
        t = 0.0
        while t < random.uniform(5, 8):
            t += self.dt
            if random.random() < self.dt * 6 and user32.GetForegroundWindow() == hwnd:
                send_text(random.choice(gib))
            yield
        self.app.toast(f"{josa(self.name)} 메모장에 아무말 대잔치를 남겼다 (저장 안 하고 닫아도 돼요)")
        yield from self.c_leap_down()

    def c_ambush(self):
        o = self.other()
        tops = self.surfaces_for_me()
        if not o or not tops:
            return (yield from self.c_climb())
        s = random.choice(tops)
        yield from self.go_to(s, random.uniform(s["x1"] + 20, s["x2"] - 20), 140)
        yield from self.wait(2, "loaf")
        yield from self.c_leap_down()

    def c_hiss(self):
        self.set_act("hiss")
        self.app.snd.play("hiss")
        self.say("하악!", 1.2)
        yield from self.wait(1)
        tops = self.surfaces_for_me()
        if tops:
            s = random.choice(tops)
            yield from self.go_to(s, random.uniform(s["x1"] + 16, s["x2"] - 16), 300)
        yield from self.wait(2, "loaf")

    # =====================================================================
    # 강아지 장난
    # =====================================================================
    def d_grab_icon(self):
        """아이콘 밑에 가서 점프 → 물고 내려옴"""
        ic = self.app.pick_icon()
        if not ic:
            return None
        yield from self.to_floor()
        yield from self.walk_to(ic["cx"] - 40 * (1 if ic["cx"] > self.x else -1), 200)
        self.face = 1 if ic["cx"] > self.x else -1
        self.set_act("bark")
        self.app.snd.play("bark")
        self.say(random.choice(["저거 내 거!", "왈!", "물어올게!"]), 1.2)
        yield from self.wait(0.8)
        y0, x0 = self.y, self.x
        top = ic["bottom"] + self.spr.h * 0.35
        self.surf = None
        self.set_act("jump")
        self.at = 0.5
        t, dur = 0.0, 0.45
        while t < dur:
            t += self.dt
            u = min(1.0, t / dur)
            self.y = y0 + (top - y0) * (1 - (1 - u) ** 2)
            self.x = x0 + (ic["cx"] - self.face * self.spr.w * 0.38 - x0) * u
            yield
        ic["kind"] = "icon"
        self.held = ic
        self.app.snd.play("chomp")
        self.vx, self.vy = 0.0, 0.0
        yield from self.b_fall()
        return ic

    def d_toss_icon(self):
        if not self.app.settings.get("icons", True) or not self.app.icons:
            return (yield from self.d_zoom())
        ic = yield from self.d_grab_icon()
        if not ic:
            return (yield from self.d_zoom())
        scr = self.app.scr()
        yield from self.walk_to(random.uniform(scr.left() + 100, scr.right() - 100), 300, "carry")
        self.set_act("chew")
        self.say("부르르르 (흔들흔들)", 1.2)
        self.app.snd.play("chomp")
        yield from self.wait(1.2)
        self.say("휙!", 1)
        self.app.snd.play("pop")
        self.drop_held(random.uniform(-1, 1) * random.uniform(200, 400), -random.uniform(700, 1000))
        yield from self.wait(1.2, "happy")

    def d_chew_icon(self):
        if not self.app.settings.get("icons", True) or not self.app.icons:
            return (yield from self.d_tp())
        ic = yield from self.d_grab_icon()
        if not ic:
            return (yield from self.d_tp())
        self.set_act("chew")
        self.say("와앙 냠냠냠", 1.6)
        t = 0.0
        while t < 3:
            t += self.dt
            if random.random() < self.dt * 5:
                self.app.snd.play("chomp")
                m = self.mouth()
                self.app.fx.burst(m.x(), m.y(), 2, QColor(255, 255, 255), 80, 300, 4)
            yield
        self.app.toast(f"{josa(self.name)} 아이콘을 물어뜯었다 (아이콘은 멀쩡해요)")
        if random.random() < 0.5:
            yield from self.d_bury_held()
        else:
            self.drop_held(0, -150)
            yield from self.wait(1, "sit")

    def d_bury_held(self):
        scr = self.app.scr()
        yield from self.walk_to(random.uniform(scr.left() + 100, scr.right() - 100), 220, "carry")
        self.set_act("dig")
        self.say("숨겨놔야지", 1.4)
        for _ in range(20):
            self.app.fx.burst(self.x + self.face * 30, self.y, 2, QColor(107, 74, 46), 200, 900, 6)
            yield from self.wait(0.12)
        ic = self.held
        self.held = None
        if ic and ic.get("kind") == "icon":
            self.app.place_icon(ic, self.x + self.face * 40, scr.bottom() - 4)
        self.app.add_thing("dirt", self.x + self.face * 40, scr.bottom(), 90, 34, ch="🟫")
        self.app.toast(f"{josa(self.name)} 아이콘을 화면 바닥에 파묻었다")
        yield from self.wait(1, "happy")

    def d_shake_window(self):
        if not (IS_WIN and self.app.settings.get("windows", True)):
            return (yield from self.d_spin())
        w = shakeable_window()
        if not w:
            return (yield from self.d_bark())
        hwnd, (l, t_, r, b) = w
        d = self.app.dpr()
        yield from self.to_floor()
        cx = (l + r) / 2 / d
        yield from self.walk_to(cx, 220)
        self.set_act("bark")
        self.say("이 창 수상해! 왈왈!", 1.4)
        self.app.snd.play("bark")
        yield from self.wait(1)
        # 창 아래 모서리로 점프해서 물고 흔들기
        y0 = self.y
        bottom = b / d + self.spr.h * 0.45
        if bottom < y0 - 30:
            self.surf = None
            self.set_act("jump")
            self.at = 0.5
            tt = 0.0
            while tt < 0.4:
                tt += self.dt
                self.y = y0 + (bottom - y0) * min(1, tt / 0.4)
                yield
        self.set_act("chew")
        self.say("으르르릉 와앙!", 1.6)
        tt = 0.0
        while tt < 2.2:
            tt += self.dt
            off = int(math.sin(tt * 40) * 14)
            move_window(hwnd, l + off, t_ + int(abs(math.sin(tt * 25)) * 8))
            self.x = cx + off / d
            yield
        move_window(hwnd, l, t_)      # 원래 자리로
        self.app.toast(f"{josa(self.name)} 창을 물고 흔들었다 (창은 원래 자리로 돌아왔어요)")
        self.vx = self.vy = 0.0
        yield from self.b_fall()
        yield from self.wait(1, "happy")

    def d_steal_cursor(self):
        if not (IS_WIN and self.app.settings.get("cursor", True)):
            return (yield from self.d_zoom())
        yield from self.to_floor()
        c = QCursor.pos()
        yield from self.walk_to(c.x(), 260)
        self.set_act("jump")
        y0 = self.y
        ty = min(y0, c.y() + self.spr.h * 0.45)
        self.surf = None
        tt = 0.0
        while tt < 0.4:
            tt += self.dt
            self.y = y0 + (ty - y0) * min(1, tt / 0.4)
            self.x += (QCursor.pos().x() - self.x) * 0.2
            yield
        self.held = dict(kind="cursor", last=(QCursor.pos().x(), QCursor.pos().y()))
        self.say("커서 득템! 잡아봐라~", 1.6)
        self.vx = self.vy = 0.0
        yield from self.b_fall()
        scr = self.app.scr()
        tt = 0.0
        while tt < 6 and self.held:
            yield from self.walk_to(random.uniform(scr.left() + 80, scr.right() - 80), 280, "carry")
            tt += 1.5
        if self.held:
            self.held = None
            self.say("돌려줄게 멍", 1.2)
        yield from self.wait(0.8, "sit")

    def d_lick(self):
        yield from self.to_floor()
        scr = self.app.scr()
        yield from self.walk_to(scr.center().x(), 180)
        self.say("화면에 뭐가 있다!", 1.2)
        yield from self.wait(0.6, "sit")
        t = 0.0
        while t < 1:
            t += self.dt
            self.big = 1 + t * 2.2
            yield
        self.set_act("happy")
        for _ in range(5):
            self.app.snd.play("slurp")
            r = random.uniform(60, 110)
            self.app.add_thing("slob", scr.center().x() + random.uniform(-scr.width() * 0.3, scr.width() * 0.3),
                               scr.top() + random.uniform(scr.height() * 0.2, scr.height() * 0.8), r * 2.2, r * 1.8, r=r)
            yield from self.wait(0.5)
        self.app.toast(f"{josa(self.name)} 화면을 핥았다! 침 자국을 클릭하거나 문질러서 닦아주세요")
        t = 0.0
        while t < 0.8:
            t += self.dt
            self.big = max(1.0, 3.2 - t * 2.8)
            yield
        self.big = 1.0
        yield from self.wait(0.8, "sit")

    def d_tp(self):
        yield from self.to_floor()
        scr = self.app.scr()
        sx = self.x
        paper = self.app.add_thing("paper", scr.left(), scr.bottom() - 30, scr.width(), 34, pts=[(sx - scr.left(), 26)])
        paper.x, paper.y = scr.left(), scr.bottom() - 30
        paper.place()
        self.held = dict(kind="paper", thing=paper)
        self.say("휴지 산책~", 1.4)
        for k in range(3):
            yield from self.walk_to(random.uniform(scr.left() + 40, scr.center().x()) if k % 2 else random.uniform(scr.center().x(), scr.right() - 40), 300, "carry")
        self.held = None
        self.app.toast(f"{josa(self.name)} 휴지를 화면 바닥에 풀어놨다 🧻")
        yield from self.wait(1.2, "happy")

    def d_zoom(self):
        self.zoom = True
        self.say("우다다다다!!", 1.4)
        self.app.snd.play("bark")
        scr = self.app.scr()
        yield from self.to_floor()
        for i in range(6):
            yield from self.walk_to(random.uniform(scr.left() + 30, scr.left() + scr.width() * 0.3) if i % 2 else random.uniform(scr.right() - scr.width() * 0.3, scr.right() - 30), 480, "run")
        self.zoom = False
        self.say("헥헥헥", 1.2)
        yield from self.wait(1.2, "sit")

    def d_spin(self):
        yield from self.to_floor()
        self.say("꼬리 잡을 거야!", 1.2)
        t = 0.0
        self.set_act("spin")
        while t < 3:
            t += self.dt
            self.face = 1 if math.sin(t * 14) > 0 else -1
            yield
        self.say("@_@ 어지러워", 1.4)
        for _ in range(4):
            self.app.fx.add(x=self.x + random.uniform(-25, 25), y=self.y - self.spr.h * 0.8, vy=-20, ch="⭐", size=14, life=1.0)
        yield from self.wait(1.6, "sit")

    def d_bark(self):
        yield from self.to_floor()
        title = foreground_title() if IS_WIN else ""
        self.set_act("bark")
        for i in range(4):
            self.app.snd.play("bark")
            self.say(random.choice(["멍! 멍멍!", "왈왈!", "누구야!!"]) if i or not title else f"{title[:14]}... 수상해! 멍!", 0.8)
            yield from self.wait(0.8)
        self.say("(집 지켰다)", 1.4)
        yield from self.wait(1.2, "sit")

    def d_ball(self):
        """공을 물고 와서 던져달라고 조름 (공 클릭 = 던지기)"""
        yield from self.to_floor()
        scr = self.app.scr()
        ball = self.app.find("ball")
        if not ball:
            ball = self.app.add_thing("ball", scr.right() - 60, scr.bottom(), 36, 36, ch="🎾")
        throws = 0
        while throws < 5:
            if ball.air:
                while ball.air:
                    yield from self.walk_to(ball.x, 360, "run")
                    yield
            yield from self.walk_to(ball.x - self.face * 30, 300, "run")
            self.held = dict(kind="thing", thing=ball)
            ball.held = True
            yield from self.walk_to(scr.center().x() + random.uniform(-80, 80), 200, "carry")
            self.drop_held(self.face * 40, -150)
            self.app.fetch_wait = self
            self.say("던져줘! (공을 클릭)", 3)
            self.app.snd.play("bark")
            t = 0.0
            while self.app.fetch_wait is self and t < 8:
                t += self.dt
                self.set_act("happy" if t % 2 < 1.5 else "sit")
                yield
            if self.app.fetch_wait is self:
                self.app.fetch_wait = None
                self.say("힝...", 1.4)
                self.stats["happy"] = max(0.0, self.stats["happy"] - 4)
                yield from self.wait(1.5, "sit")
                return
            throws += 1
            self.stats["happy"] = min(100.0, self.stats["happy"] + 8)
            self.say("우와앙!", 1)
            yield from self.wait(0.3)
        yield from self.wait(1, "sleep")

    def d_keepaway(self):
        yield from self.to_floor()
        scr = self.app.scr()
        sock = self.app.add_thing("sock", self.x + self.face * 60, scr.bottom(), 40, 40, ch="🧦")
        yield from self.walk_to(sock.x - self.face * 30, 200)
        self.held = dict(kind="thing", thing=sock, keep=True)
        sock.held = True
        last, caught = self.tapn, 0
        t = 0.0
        while t < 14 and caught < 3:
            yield from self.walk_to(random.uniform(scr.left() + 80, scr.right() - 80), 300, "carry")
            self.say("안 잡혀~" if caught else "양말 뺏었지롱 (나를 클릭!)", 1.6)
            w = 0.0
            while w < 2.6 and self.tapn == last:
                w += self.dt
                t += self.dt
                self.set_act("happy")
                yield
            if self.tapn != last:
                last = self.tapn
                caught += 1
                self.app.snd.play("bark")
        self.drop_held(0, -150)
        self.say("졌다멍... 양말 줄게" if caught >= 3 else "흥 재미없어", 1.6)
        yield from self.wait(1.4, "sit")

    def d_steal_food(self):
        cb = self.app.bowl("cat")
        if not cb:
            return
        inbowl = self.kind in BOWL_IN_EAT and "eat" in self.spr.frames
        gap = self.spr.w * EAT_BOWL[self.kind][0] / 150 if inbowl else 40
        yield from self.walk_to(cb.x + (-gap if self.x < cb.x else gap), 200)
        self.face = 1 if cb.x > self.x else -1
        self.x = cb.x - self.face * gap
        self.set_act("eat")
        if inbowl:          # 강아지 먹는 그림 속 그릇이 고양이 그릇 자리를 대신함
            cb.hide()
        self.say("고양이 밥 맛있다", 1.4)
        t = 0.0
        while t < 3 and cb.food > 0 and cb in self.app.things:
            t += self.dt
            cb.food = max(0.0, cb.food - 30 * self.dt)
            self.stats["full"] = min(100.0, self.stats["full"] + 8 * self.dt)
            cb.update()
            yield
        if inbowl and cb in self.app.things:
            cb.show()
        o = self.other()
        if o and o.kind == "cat":
            o.set_gen(o.c_hiss())
        yield from self.wait(0.5, "idle")

    def d_chase_cat(self):
        c = self.other()
        if not c or not c.surf or c.surf["id"] != "floor":
            return (yield from self.d_zoom())
        self.say("놀자!!", 1)
        self.app.snd.play("bark")
        c.set_gen(c.c_hiss())
        self.zoom = True
        t = 0.0
        while t < 2.2:
            t += self.dt
            d = c.x - self.x
            self.face = 1 if d > 0 else -1
            self.set_act("run")
            self.x += self.face * min(380 * self.dt, abs(d))
            yield
        self.zoom = False
        self.set_act("bark")
        self.say("내려와~ 멍!", 1.4)
        yield from self.wait(1.4)


CAT_PRANKS = [
    ("바탕화면 아이콘 쳐서 떨어뜨리기", "c_knock_icon", 4), ("아이콘 위로 올라가 앉기", "c_climb", 3), ("높은 데서 뛰어내리기", "c_ambush", 1.5),
    ("아이콘에 매달리기", "c_hang", 1.2), ("우다다 질주", "c_zoom", 1.5), ("커서 사냥", "c_pounce", 1.5), ("새 구경 (채터링)", "c_bird", 1),
    ("택배 상자에 들어가기", "c_box", 1), ("화면 긁기", "c_scratch", 1.2), ("헤어볼 토하기", "c_hairball", 0.6), ("메모장 키보드 밟기", "c_notepad", 0.8),
]
DOG_PRANKS = [
    ("아이콘 물고 흔들다 던지기", "d_toss_icon", 3), ("아이콘 물어뜯고 파묻기", "d_chew_icon", 2), ("창 물고 흔들기", "d_shake_window", 1.5),
    ("커서 물고 도망가기", "d_steal_cursor", 1.2), ("화면 핥기", "d_lick", 1), ("휴지 풀면서 뛰기", "d_tp", 1.2), ("우다다 질주", "d_zoom", 1.5),
    ("꼬리 잡기 뱅글뱅글", "d_spin", 1.2), ("보고 있는 창에 짖기", "d_bark", 1.2), ("공 던져달라고 조르기", "d_ball", 1), ("양말 뺏고 도망가기", "d_keepaway", 1),
]

MOMO_PRANKS = [
    ("바탕화면 날아다니기", "m_fly", 4), ("아이콘 위로 날아가 앉기", "c_climb", 3), ("높은 데서 활공하기", "m_glide", 2.5),
    ("떼쓰기 (발 동동)", "m_tantrum", 1.5), ("커서 따라 날기", "m_follow", 1.2),
]
PRANKS = {"cat": CAT_PRANKS, "dog": DOG_PRANKS, "momo": MOMO_PRANKS}


# ----------------------------------------------------------------------------
# 상태 창
# ----------------------------------------------------------------------------
class StatusPanel(QWidget):
    def __init__(self, app):
        super().__init__(None, TOP_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.app = app
        self.resize(250, 40)

    def refresh(self):
        h = 34 + 78 * len(self.app.pets)
        if self.height() != h:
            self.resize(250, h)
        scr = self.app.scr()
        self.move(scr.right() - self.width() - 12, scr.bottom() - self.height() - 12)
        self.update()

    def mousePressEvent(self, e):
        self.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(236, 217, 194), 2))
        p.setBrush(QColor(255, 253, 248, 240))
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 14, 14)
        f = QFont(TEXT_FONT, 10)
        y = 12
        for pet in self.app.pets:
            p.setFont(f)
            p.setPen(QColor(59, 42, 32))
            mood = "쿨쿨" if pet.sleeping else "배고픔" if pet.stats["full"] < 25 else "심심함" if pet.stats["happy"] < 30 else "행복" if pet.stats["happy"] > 75 else "평온"
            p.drawText(QRectF(14, y, 220, 18), Qt.AlignLeft, f"{'🐱' if pet.kind == 'cat' else '🐶'} {pet.name}  ·  {mood}")
            y += 22
            for ch, key, col in (("🍖", "full", QColor(242, 169, 59)), ("💗", "happy", QColor(255, 107, 138)), ("⚡", "energy", QColor(91, 181, 232))):
                emoji(p, 22, y + 6, 12, ch)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(236, 217, 194))
                p.drawRoundedRect(QRectF(38, y + 2, 196, 9), 4, 4)
                v = pet.stats[key]
                p.setBrush(QColor(232, 68, 58) if v < 25 else col)
                p.drawRoundedRect(QRectF(38, y + 2, 196 * v / 100, 9), 4, 4)
                y += 16
            y += 8
        p.setFont(QFont(TEXT_FONT, 9))
        p.setPen(QColor(138, 114, 98))
        poops = sum(1 for t in self.app.things if t.kind == "poop") + (self.app.litter_box.count if self.app.litter_box else 0)
        mess = sum(1 for t in self.app.things if t.kind in ("poop", "slob", "scratch", "hair", "paper", "dirt"))
        p.drawText(QRectF(14, y - 4, 220, 16), Qt.AlignLeft, f"치울 것 {mess}개 · 똥 {poops}개 · 클릭하면 닫힘")



# ----------------------------------------------------------------------------
# 화면 꽉 채우는 깜짝 이벤트: 강아지가 화면 핥기 / 고양이가 화면 할퀴기
# ----------------------------------------------------------------------------
# kind: (그림 이름, 프레임 순서, 프레임당 초, 자국 남기는 프레임)
BIG_EVENTS = {
    "lick": ("dog_lick", [1, 2, 3, 2, 3, 4, 2, 3, 4, 1], 0.2, (2, 3)),
    "scratch": ("cat_scratch", [1, 1, 2, 1, 1, 2, 2], 0.24, (2,)),
    "scream": ("momo_scream", [1, 1, 1, 2, 2, 3, 3, 3, 3, 3, 3, 2, 3, 3, 3, 3], 0.17, (3,)),
}


BIG_FACE = 1.0      # 얼굴 높이 = 바탕화면 높이 x 이 값 (1보다 크면 귀 끝이 화면 위로 잘림)


class BigEvent(QWidget):
    """화면 전체에 펫 얼굴이 아래에서 쑥 올라와 핥거나 할퀴고 내려감. 자국은 잠깐 남았다가 사라짐.
    클릭은 통과해서 작업을 막지 않음."""
    RISE, DOWN, FADE = 0.45, 0.4, 2.2

    def __init__(self, app, kind):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
                         | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.app, self.kind = app, kind
        name, self.seq, self.fdur, self.mark_frames = BIG_EVENTS[kind]
        self.frames = {}
        for i in set(self.seq):
            pm = ui_pix(f"event/{name}_{i}")
            if pm is not None:
                self.frames[i] = pm
        self.setGeometry(QGuiApplication.primaryScreen().geometry())
        self.t = 0.0
        self.act = len(self.seq) * self.fdur
        self.total = self.RISE + self.act + self.DOWN + self.FADE
        self.marks = []          # 핥은 자국 / 할퀸 자국
        self.drops = []          # 흘러내리는 침
        self.last_idx = -1
        self.cur = self.seq[0]
        self.prev_frame = None
        self.shake = 0.0
        self.mirror = random.random() < 0.5
        self.last = time.time()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(16)
        self.show()
        self.raise_()
        app.snd.play({"lick": "bark", "scratch": "hiss", "scream": "mew"}[kind])

    def rise(self):
        """얼굴이 올라온 정도 0..1"""
        t = self.t
        if t < self.RISE:
            u = t / self.RISE
            return 1 - (1 - u) ** 3
        t -= self.RISE + self.act
        if t < 0:
            return 1.0
        if t < self.DOWN:
            u = t / self.DOWN
            return 1 - u * u
        return 0.0

    def add_mark(self):
        W, H = self.width(), self.height()
        if self.kind == "scream":       # 소리 지르기: 자국 없이 화면이 크게 흔들림
            self.shake = 0.3
            if self.prev_frame != 3:
                self.app.snd.play("hiss")
                self.app.snd.play("yelp")
            return
        if self.kind == "lick":
            self.app.snd.play("slurp")
            cx = W * random.uniform(0.3, 0.7)
            y0 = H * random.uniform(0.25, 0.75)
            span = W * random.uniform(0.35, 0.6)
            tilt = random.uniform(-0.25, 0.25)
            pts = []
            for j in range(7):
                x = cx - span / 2 + span * j / 6
                pts.append(QPointF(x, y0 + (x - cx) * tilt + random.uniform(-14, 14)))
            self.marks.append(dict(type="lick", pts=pts, w=random.uniform(70, 110)))
            for _ in range(6):
                q = random.choice(pts)
                self.drops.append(dict(x=q.x() + random.uniform(-30, 30), y=q.y() + 20, vy=random.uniform(20, 80),
                                       r=random.uniform(5, 10)))
            self.shake = 0.12
        else:
            self.app.snd.play("scratch")
            cx = W * random.uniform(0.3, 0.7)
            cy = H * random.uniform(0.3, 0.6)
            ln = H * random.uniform(0.35, 0.5)
            ang = math.radians(random.uniform(55, 75)) * (1 if random.random() < 0.5 else -1)
            dx, dy = math.cos(ang) * ln / 2, math.sin(ang) * ln / 2
            nx, ny = -math.sin(ang), math.cos(ang)
            lines = []
            for j in range(4):
                o = (j - 1.5) * 34
                lines.append((QPointF(cx - dx + nx * o, cy - dy + ny * o), QPointF(cx + dx + nx * o, cy + dy + ny * o)))
            self.marks.append(dict(type="claw", lines=lines))
            self.shake = 0.3

    def step(self):
        now = time.time()
        dt = min(0.05, now - self.last)
        self.last = now
        self.t += dt
        self.shake = max(0.0, self.shake - dt)
        k = self.t - self.RISE
        if k >= 0:
            i = min(len(self.seq) - 1, int(k / self.fdur))
            if i != self.last_idx and k < self.act:
                self.last_idx = i
                self.prev_frame = self.cur
                self.cur = self.seq[i]
                if self.cur in self.mark_frames:
                    self.add_mark()
        for d in self.drops:
            d["vy"] += 260 * dt
            d["y"] += d["vy"] * dt
        if self.t >= self.total:
            self.timer.stop()
            self.hide()
            self.deleteLater()
            if getattr(self.app, "big", None) is self:
                self.app.big = None
            return
        self.update()

    def mark_alpha(self):
        end = self.RISE + self.act + self.DOWN
        if self.t < end:
            return 1.0
        return max(0.0, 1 - (self.t - end) / self.FADE)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        if self.shake > 0:
            a = 18 * self.shake / 0.3
            p.translate(random.uniform(-a, a), random.uniform(-a, a))
        r = self.rise()
        pm = self.frames.get(self.cur)
        if pm is not None and r > 0:
            # 작업표시줄 바로 위(바탕화면 아래쪽)에 딱 붙이고, 바탕화면 높이를 꽉 채움
            av = QGuiApplication.primaryScreen().availableGeometry()
            g = self.geometry()
            bottom = av.bottom() + 1 - g.top()
            h = av.height() * BIG_FACE
            w = pm.width() * h / pm.height()
            x, y = (av.left() - g.left()) + (av.width() - w) / 2, bottom - h * r
            p.save()
            p.setClipRect(QRectF(0, 0, W, bottom))
            if self.mirror:
                p.translate(W, 0)
                p.scale(-1, 1)
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)     # 도트 느낌 유지
            p.drawPixmap(QRectF(x, y, w, h), pm, QRectF(pm.rect()))
            p.restore()
        al = self.mark_alpha()
        if al <= 0:
            return
        for m in self.marks:          # 자국은 화면에 묻은 것처럼 얼굴 위에 그림
            if m["type"] == "lick":
                path = QPainterPath(m["pts"][0])
                for q in m["pts"][1:]:
                    path.lineTo(q)
                c = QColor(200, 230, 255)
                c.setAlphaF(0.28 * al)
                p.setPen(QPen(c, m["w"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
                c2 = QColor(255, 255, 255)
                c2.setAlphaF(0.55 * al)
                p.setPen(QPen(c2, m["w"] * 0.12, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(path.translated(0, -m["w"] * 0.22))
            else:
                for a, b in m["lines"]:
                    mid = (a + b) / 2
                    nx, ny = -(b.y() - a.y()), b.x() - a.x()
                    ln = math.hypot(nx, ny) or 1
                    nrm = QPointF(nx / ln, ny / ln)
                    path = QPainterPath(a)
                    path.quadTo(mid + nrm * 9, b)
                    path.quadTo(mid - nrm * 9, a)
                    c = QColor(70, 22, 22)
                    c.setAlphaF(0.85 * al)
                    p.setPen(Qt.NoPen)
                    p.setBrush(c)
                    p.drawPath(path)
                    c = QColor(255, 235, 220)
                    c.setAlphaF(0.7 * al)
                    p.setPen(QPen(c, 2))
                    p.setBrush(Qt.NoBrush)
                    p.drawLine(a + nrm * 7, b + nrm * 7)
        for d in self.drops:
            c = QColor(210, 235, 255)
            c.setAlphaF(0.6 * al)
            p.setPen(QPen(QColor(255, 255, 255, int(150 * al)), 1.5))
            p.setBrush(c)
            p.drawEllipse(QPointF(d["x"], d["y"]), d["r"] * 0.8, d["r"])


# ----------------------------------------------------------------------------
# 앱 (펫들, 아이콘, 물건, 메뉴)
# ----------------------------------------------------------------------------
class App:
    def __init__(self, qapp, settings):
        self.q = qapp
        self.settings = settings
        self.dt = 0.033
        self.last = time.time()
        self.snd = Sounds(settings)
        self.icons = DesktopIcons() if IS_WIN else None
        self.fx = Overlay(QGuiApplication.primaryScreen().geometry())
        self.things = []
        self.icon_fly = []
        self.surfaces = []
        self.night = False
        self.toy_until = 0.0
        self.fetch_wait = None
        self.litter_box = None
        self.menu_for = None
        self.toastb = Bubble()
        self.status = StatusPanel(self)
        self.prev_cur = QCursor.pos()
        self.pets = []
        self.hidden_pets = []      # 숨긴 펫: 화면·말풍선·소리·장난 모두 멈춤 (설정에서 다시 켬)
        st = settings.get("stats") or {}
        away = max(0.0, min(3 * 3600, time.time() - float(settings.get("saved_at") or time.time())))
        hide_later = []
        for i, ent in enumerate(settings.get("pets") or []):
            kind, name = ent[0], ent[1]
            s = st.get(str(i))
            if s:
                s = dict(s)
                s["full"] = max(5.0, s.get("full", 70) - away * 0.01)
                s["happy"] = max(10.0, s.get("happy", 70) - away * 0.005)
                s["energy"] = min(100.0, s.get("energy", 70) + away * 0.02)
            p = self.add_pet(kind, name, s)
            if len(ent) > 2 and ent[2]:
                hide_later.append(p)
        for p in hide_later:
            self.hide_pet(p, save=False)
        self.settings_win = None
        self.shop = None
        self.btn = DeskButton(self)
        self.btn.setVisible(bool(settings.get("show_button", True)))
        self.shop_btn = ShopSign(self)
        self.shop_btn.setVisible(bool(settings.get("show_button", True)))
        for did, info in list((settings.get("decor") or {}).items()):
            if info.get("on"):
                self.place_decor(did)
        self.coin_t = 0.0
        self.big = None
        self.big_next = time.time() + random.uniform(600, 1500)
        self.desk = None
        self.pint = QTimer()
        self.pint.timeout.connect(self.pin)
        self.pint.start(250)
        self.timer = QTimer()
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)
        self.stimer = QTimer()
        self.stimer.timeout.connect(self.refresh_surfaces)
        self.stimer.start(1500)
        self.savet = QTimer()
        self.savet.timeout.connect(self.save)
        self.savet.start(10000)
        self.refresh_surfaces()
        if away > 600 and self.pets:
            QTimer.singleShot(1500, lambda: self.toast(f"{int(away // 60)}분 만에 왔네! 다들 기다렸대요"))

    # ---------- 기본 ----------
    def scr(self):
        return QGuiApplication.primaryScreen().availableGeometry()

    def dpr(self):
        return QGuiApplication.primaryScreen().devicePixelRatio()

    def toast(self, msg):
        self.toastb.say(msg, 3.2)

    def add_pet(self, kind, name, stats=None):
        p = Pet(self, kind, name, stats)
        self.pets.append(p)
        p.say(LINES[kind]["hi"], 1.5)
        return p

    def remove_pet(self, p):
        p.cleanup()
        p.bubble.close()
        p.close()
        if p in self.pets:
            self.pets.remove(p)
        if p in self.hidden_pets:
            self.hidden_pets.remove(p)
        self.save()

    def all_pets(self):
        return self.pets + self.hidden_pets

    def hide_pet(self, p, save=True):
        """이 펫을 완전히 숨김: 그림·말풍선·소리·장난(커서 물기 등)·이벤트 전부 멈춤"""
        if p not in self.pets:
            return
        p.cleanup()
        p.gen = None
        p.pending = None
        p.drag = None
        p.press = None
        p.hide()
        p.bubble.hide()
        self.pets.remove(p)
        self.hidden_pets.append(p)
        if save:
            self.save()

    def show_pet(self, p):
        if p not in self.hidden_pets:
            return
        self.hidden_pets.remove(p)
        self.pets.append(p)
        f = p.floor()
        p.surf = f
        p.y = f["y"]
        p.x = max(f["x1"] + 40, min(f["x2"] - 40, p.x))
        p.gen = None
        p.place()
        p.show()
        self.save()

    def refresh_surfaces(self):
        """고양이 발판 = 바탕화면 아이콘들의 윗변 (옆에 붙은 아이콘끼리는 하나로 이어 붙임)"""
        out = []
        try:
            ic = self.icons
            if IS_WIN and ic and ic.ok and self.settings.get("icons", True):
                d = self.dpr()
                busy = {x["idx"] for x in self.icon_fly} | {p.held["idx"] for p in self.pets if p.held and p.held.get("kind") == "icon"}
                rows = []
                for idx, l, t, r, b in ic.icon_rects():
                    if idx in busy:
                        continue
                    sl, st = ic.client_to_screen(l, t)
                    sr, _ = ic.client_to_screen(r, t)
                    rows.append((st / d + 2, sl / d + 4, sr / d - 4, idx))
                rows.sort()
                for y, x1, x2, idx in rows:
                    if y < 60:        # 맨 윗줄은 올라가면 머리가 화면 밖으로 나감
                        continue
                    m = next((o for o in out if abs(o["y"] - y) < 4 and x1 - o["x2"] < 30 and o["x1"] - x2 < 30), None)
                    if m:
                        m["x1"], m["x2"] = min(m["x1"], x1), max(m["x2"], x2)
                    else:
                        out.append(dict(id=f"ic{idx}", x1=x1, x2=x2, y=y))
        except Exception as e:
            print("surface error", e)
        tw = self.decor_thing("tower") if hasattr(self, "things") else None
        if tw:
            l = tw.x - tw.width() / 2
            img = ui_pix("tower")
            if img is not None:       # 그림이 그려지는 자리(Thing 그리기와 같은 계산)에 맞춰 발판 위치 계산
                w, h = tw.width(), tw.height()
                kk = min((w - 8) / img.width(), (h - 6) / img.height())
                dw, dh = img.width() * kk, img.height() * kk
                ix, iy = l + (w - dw) / 2, tw.y - 2 - dh
                for n, (a, b, t) in enumerate(TOWER_PLATS):
                    out.append(dict(id=f"ictw{n + 1}", x1=ix + a * dw, x2=ix + b * dw, y=iy + t * dh + 2))
            else:
                out.append(dict(id="ictw1", x1=l + 12, x2=l + 66, y=tw.y - 84))
                out.append(dict(id="ictw2", x1=l + 36, x2=l + tw.width() - 10, y=tw.y - 176))
        self.surfaces = out

    def surface_like(self, s, x):
        """서 있던 아이콘 발판의 지금 모습 (아이콘이 옮겨졌으면 따라감). 없어졌으면 None"""
        for o in self.surfaces:
            if o["id"] == s["id"]:
                r = dict(o)
                same_w = abs((o["x2"] - o["x1"]) - (s["x2"] - s["x1"])) < 2
                r["dx"] = (o["x1"] - s["x1"]) if same_w else 0.0
                return r
        for o in self.surfaces:
            if abs(o["y"] - s["y"]) < 6 and o["x1"] - 10 <= x <= o["x2"] + 10:
                r = dict(o)
                r["dx"] = 0.0
                return r
        return None

    # ---------- 코인 / 상점 ----------
    def coins(self):
        return int(self.settings.get("coins", 500))

    def add_coins(self, n, x=None, y=None):
        self.settings["coins"] = max(0, self.coins() + int(n))
        if x is not None and n > 0:
            self.fx.add(x=x, y=y, vy=-45, ch=None, txt=f"+{n} G", size=16, life=1.3)
        if self.shop and self.shop.isVisible():
            self.shop.update()

    def open_shop(self):
        if self.shop is None:
            self.shop = ShopWindow(self)
        self.shop.show()
        self.shop.raise_()
        self.shop.activateWindow()

    def drop_item(self, it):
        """산 물건을 하늘에서 툭 떨어뜨림 → 해당 펫이 가지러 감"""
        scr = self.scr()
        want = it.get("pet")
        pets = [p for p in self.pets if not want or p.kind == want] or self.pets
        target = random.choice(pets) if pets else None
        x = (target.x + random.choice([-1, 1]) * random.uniform(120, 220)) if target else scr.center().x()
        x = max(scr.left() + 60, min(scr.right() - 60, x))
        t = self.add_thing("item", x, scr.top() + 40, 52, 52, key=it["id"], icon=it["icon"], pet=want)
        t.air, t.vy = True, 0.0
        return t, target

    def shop_buy(self, it):
        iid = it["id"]
        if it.get("decor"):
            dec = self.settings.setdefault("decor", {})
            if iid in dec:          # 이미 산 것: 놓기 / 치우기
                if dec[iid].get("on"):
                    self.remove_decor(iid)
                    return f"{it['name']}을(를) 치웠어요"
                self.place_decor(iid)
                return f"{it['name']}을(를) 놓았어요 (끌어서 옮길 수 있어요)"
            self.add_coins(-it["price"])
            dec[iid] = {"on": True, "x": None}
            self.place_decor(iid)
            self.snd.play("ding")
            self.save()
            return f"{it['name']} 구입! 바탕화면에 놓았어요"
        if iid in ("cat", "dog", "momo"):
            name, ok = QInputDialog.getText(None, "입양", "이름을 지어주세요", text=PET_DEFAULT_NAME[iid])
            if not (ok and name.strip()):
                return "입양을 취소했어요"
            self.add_coins(-it["price"])
            self.add_pet(iid, name.strip()[:8])
            self.save()
            self.snd.play("ding")
            return f"{name.strip()[:8]} 어서 와! 🎉"
        self.add_coins(-it["price"])
        self.snd.play("ding")
        if iid == "kibble":
            self.feed()
        elif iid == "feather":
            cats = [p for p in self.pets if p.kind == "cat"]
            if cats:
                self.play_with(random.choice(cats))
        elif iid == "ball":
            dogs = [p for p in self.pets if p.kind == "dog"]
            if dogs:
                self.play_with(random.choice(dogs))
        else:
            t, target = self.drop_item(it)
            if target:
                target.set_gen(target.b_treat(t) if it["id"] in ("can", "fish", "bone", "choco") else target.b_toy(t))
        self.save()
        return f"{it['name']} 구입!"

    def decor_thing(self, did):
        for t in self.things:
            if t.kind == "decor" and t.key == did:
                return t
        return None

    def place_decor(self, did):
        if self.decor_thing(did):
            return
        scr = self.scr()
        info = self.settings.setdefault("decor", {}).setdefault(did, {"on": True, "x": None})
        info["on"] = True
        w, h = DECOR_SIZE.get(did, (80, 80))
        x = info.get("x") or {"bed": scr.left() + 360, "tower": scr.right() - 330, "plant": scr.left() + 220}.get(did, scr.center().x())
        x = max(scr.left() + w / 2, min(scr.right() - w / 2, x))
        icon = next((i["icon"] for i in SHOP["decor"] if i["id"] == did), "e:🎁")
        self.add_thing("decor", x, scr.bottom(), w, h, key=did, icon=icon)
        self.refresh_surfaces()
        self.save()

    def remove_decor(self, did):
        t = self.decor_thing(did)
        if t:
            self.remove_thing(t)
        self.settings.setdefault("decor", {}).setdefault(did, {})["on"] = False
        self.refresh_surfaces()
        self.save()

    def decor_moved(self, t):
        self.settings.setdefault("decor", {}).setdefault(t.key, {})["x"] = t.x
        self.refresh_surfaces()
        self.save()

    def pin(self):
        """우리 창들을 바탕화면 바로 위(다른 모든 창 아래)에 붙여 둠"""
        pets = [p for p in self.pets if not getattr(p, "inbox", False)]
        boxed = [p for p in self.pets if getattr(p, "inbox", False)]
        if not IS_WIN:
            for p in pets:
                p.raise_()
            for p in self.pets:
                p.bubble.raise_()
            return
        try:
            if not getattr(self, "desk", None) or not user32.IsWindow(self.desk):
                self.desk = desktop_root(self.icons)
            btn = [b for b in (getattr(self, "btn", None), getattr(self, "shop_btn", None)) if b]
            ws = [self.toastb] + [p.bubble for p in self.pets] + [self.fx] + pets + list(self.things) + boxed + btn
            pin_above_desktop([int(w.winId()) for w in ws], self.desk)
        except Exception as e:
            print("pin error", e)

    # ---------- 매 프레임 ----------
    def tick(self):
        now = time.time()
        self.dt = max(0.005, min(0.06, now - self.last))
        self.last = now
        dt = self.dt
        cur = QCursor.pos()
        cspd = math.hypot(cur.x() - self.prev_cur.x(), cur.y() - self.prev_cur.y()) / dt
        self.prev_cur = cur
        for p in list(self.pets):
            try:
                p.tick()
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.errors.append(f"{p.kind}:{e}")
                p.gen = None
                p.held = None
                p.big = 1.0
            # 커서를 빠르게 휘두르면 고양이가 사냥 모드
            if (p.kind == "cat" and cspd > 1800 and self.settings.get("cursor", True) and not p.sleeping and not p.drag
                    and p.gen is not None and getattr(p.gen, "__name__", "") in ("b_wander", "calm_sit") and random.random() < 0.08
                    and abs(cur.x() - p.x) < 500):
                p.set_gen(p.c_pounce())
        # 날아가는 아이콘
        scr = self.scr()
        for ic in list(self.icon_fly):
            ic["vy"] += 1500 * dt
            ic["cx"] += ic["vx"] * dt
            ic["bottom"] += ic["vy"] * dt
            if ic["cx"] < scr.left() + 30:
                ic["cx"], ic["vx"] = scr.left() + 30, abs(ic["vx"]) * 0.5
            if ic["cx"] > scr.right() - 30:
                ic["cx"], ic["vx"] = scr.right() - 30, -abs(ic["vx"]) * 0.5
            if ic["bottom"] >= scr.bottom():
                ic["bottom"] = scr.bottom()
                if ic["vy"] > 350:
                    ic["vy"] *= -0.35
                    ic["vx"] *= 0.6
                    self.snd.play("tap")
                    self.fx.burst(ic["cx"], scr.bottom(), 5)
                else:
                    self.icon_fly.remove(ic)
                    by = ic.get("by")
                    if by and by.kind == "cat":
                        self.toast(f"툭! {josa(by.name)} '{ic['name']}' 아이콘을 떨어뜨렸다")
                        self.snd.play("thud")
            self.place_icon(ic, ic["cx"], ic["bottom"])
        # 공/양말 같은 물건 물리
        for t in self.things:
            if t.air and not t.held:
                t.vy += 1500 * dt
                t.x += t.vx * dt
                t.y += t.vy * dt
                if t.x < scr.left() + 20 or t.x > scr.right() - 20:
                    t.vx = -t.vx * 0.6
                    t.x = max(scr.left() + 20, min(scr.right() - 20, t.x))
                if t.y >= scr.bottom():
                    t.y = scr.bottom()
                    if t.vy > 300:
                        t.vy *= -0.4
                        t.vx *= 0.7
                    else:
                        t.air = False
                        t.vx = t.vy = 0
                t.place()
            if t.kind == "poop" and int(now * 4) % 4 == 0:
                t.update()
        self.fx.toy = (cur.x(), cur.y()) if self.toy_until > now else None
        # 가끔 화면 꽉 채우는 깜짝 이벤트 (바탕화면을 보고 있을 때만)
        if now > self.big_next:
            act = max(0.2, float(self.settings.get("activity", 0.7)))
            self.big_next = now + random.uniform(900, 2400) / act
            if self.settings.get("bigevent", True) and desktop_showing():
                self.big_event()
        # 1분마다 행복한 펫이 용돈 +2
        self.coin_t += dt
        if self.coin_t > 60:
            self.coin_t = 0.0
            for p in self.pets:
                if p.stats["happy"] > 60:
                    self.add_coins(2, p.x, p.y - p.spr.h)
        self.fx.step(dt)
        self.toastb.place(scr.center().x(), scr.top() + 90, scr)
        if self.status.isVisible() and int(now * 2) % 2 == 0:
            self.status.refresh()
        if not IS_WIN and int(now * 2) != int((now - dt) * 2):
            self.pin()

    errors = []

    # ---------- 행동 고르기 ----------
    def choose(self, p):
        s = p.stats
        k = p.kind
        if self.night or s["energy"] < 15:
            return p.b_sleep()
        b = self.bowl(k)
        if b and b.food > 5 and s["full"] < 92:
            return p.b_eat()
        if p.poop_t <= 0:
            return p.b_poop()
        if k == "cat" and self.toy_until > time.time():
            return p.b_chase_toy()
        if s["full"] < 25 and random.random() < 0.35:
            return p.b_beg()
        o = p.other()
        cb = self.bowl("cat")
        if k == "dog" and o and cb and cb.food > 10 and random.random() < 0.5:
            return p.d_steal_food()
        ch = float(self.settings.get("activity", 0.7)) * (0.3 + (100 - s["happy"]) / 300 + (0.08 if s["energy"] > 70 else 0))
        if random.random() < ch:
            if o and random.random() < 0.12:
                return p.d_chase_cat() if k == "dog" else p.m_fly() if k == "momo" else p.c_ambush()
            lst = self.allowed(k)
            tot = sum(w for _, _, w in lst)
            r = random.uniform(0, tot)
            for _, fn, w in lst:
                r -= w
                if r <= 0:
                    return getattr(p, fn)()
            return getattr(p, lst[0][1])()
        if random.random() < 0.6:
            return p.b_wander()
        return self.calm_sit(p)

    def calm_sit(self, p):
        if random.random() < 0.3:
            p.say(random.choice(["...", "냥?" if p.kind == "cat" else "멍?", "심심해" if p.stats["happy"] < 50 else "기분 좋다", p.line("hungry") if p.stats["full"] < 30 else "흠~"]), 1.6)
        yield from p.wait(random.uniform(4, 9), random.choice(["sit", "loaf" if p.kind == "cat" else "sleep", "idle", "sit"]))

    def allowed(self, kind):
        st = self.settings
        out = []
        for name, fn, w in PRANKS.get(kind, DOG_PRANKS):
            if fn in ("c_knock_icon", "d_toss_icon", "d_chew_icon") and not (st.get("icons", True) and self.icons and self.icons.ok):
                continue
            if fn in ("c_climb", "c_hang", "c_ambush") and not self.surfaces:
                continue
            if fn == "d_shake_window" and not st.get("windows", False):
                continue
            if fn in ("c_pounce", "d_steal_cursor") and not st.get("cursor", True):
                continue
            if fn == "c_notepad" and not (IS_WIN and st.get("notepad", True)):
                continue
            out.append((name, fn, w))
        return out or [("우다다", "c_zoom" if kind == "cat" else "m_fly" if kind == "momo" else "d_zoom", 1)]

    # ---------- 물건 ----------
    def add_thing(self, kind, x, y, w=48, h=48, **kw):
        t = Thing(self, kind, x, y, w, h, **kw)
        self.things.append(t)
        self.pin()
        return t

    def remove_thing(self, t):
        if t in self.things:
            self.things.remove(t)
        if t is self.litter_box:
            self.litter_box = None
        t.close()

    def find(self, kind):
        for t in self.things:
            if t.kind == kind:
                return t
        return None

    def bowl(self, kind):
        for t in self.things:
            if t.kind == "bowl" and t.ch == kind:
                return t
        return None

    def litter(self):
        if not self.litter_box:
            scr = self.scr()
            self.litter_box = self.add_thing("litter", scr.right() - 120, scr.bottom(), 96, 92)
        return self.litter_box

    def click_thing(self, t, wipe=False):
        k = t.kind
        c = QCursor.pos()
        if k == "slob":
            t.r -= 6 if wipe else 22
            t.update()
            if t.r < 18:
                self.snd.play("pop")
                self.remove_thing(t)
            return
        if k == "ball":
            if self.fetch_wait:
                self.fetch_wait = None
            t.air, t.vx, t.vy = True, random.choice([-1, 1]) * random.uniform(300, 600), -random.uniform(800, 1100)
            self.snd.play("pop")
            return
        if k == "bowl":
            t.food = 100
            t.update()
            return
        if k == "litter":
            if t.count:
                t.count = 0
                t.update()
                self.snd.play("pop")
                self.toast("모래 화장실 청소 완료 ✨")
                self.add_coins(10, c.x(), c.y() - 30)
                for p in self.pets:
                    p.stats["happy"] = min(100.0, p.stats["happy"] + 4)
            return
        if k == "box" and any(getattr(p, "inbox", False) for p in self.pets):
            return
        if k == "decor":
            return
        if k == "item":             # 장난감은 클릭하면 던지기 → 펫이 쫓아감
            if t.held:
                return
            t.air, t.vx, t.vy = True, random.choice([-1, 1]) * random.uniform(250, 450), -random.uniform(600, 900)
            self.snd.play("pop")
            pets = [p for p in self.pets if p.kind == t.pet and not p.sleeping] if t.pet else []
            if pets and t.key in ("yarn", "duck"):
                q = min(pets, key=lambda p: abs(p.x - t.x))
                q.set_gen(q.b_toy(t, 3))
            return
        if k == "sock" and t.held:
            return
        for _ in range(6):
            self.fx.add(x=c.x() + random.uniform(-16, 16), y=c.y() + random.uniform(-10, 10), vy=-30, ch="✨", size=14, life=0.7)
        self.snd.play("pop")
        self.add_coins(15 if k == "poop" else 5, c.x(), c.y() - 30)
        if k == "poop":
            self.fx.add(x=c.x(), y=c.y() - 20, vy=-40, ch="🧻", size=22, life=1.0)
            for p in self.pets:
                p.stats["happy"] = min(100.0, p.stats["happy"] + 6)
            self.toast(random.choice(["똥 치웠다! 착한 집사", "깨끗해졌어요", "냄새 끝! 💨"]))
        self.remove_thing(t)

    def clean_all(self):
        for t in list(self.things):
            if t.kind in ("poop", "slob", "scratch", "hair", "paper", "dirt", "sock", "box", "item"):
                self.remove_thing(t)
        if self.litter_box:
            self.litter_box.count = 0
            self.litter_box.update()
        self.snd.play("ding")
        self.toast("싹 치웠어요 ✨")

    # ---------- 바탕화면 아이콘 (위치만!) ----------
    def pick_icon(self):
        ic = self.icons
        if not (self.settings.get("icons", True) and ic and ic.ok):
            return None
        n = ic.count()
        if n <= 0:
            return None
        busy = {x["idx"] for x in self.icon_fly} | {p.held["idx"] for p in self.pets if p.held and p.held.get("kind") == "icon"}
        idxs = [i for i in range(n) if i not in busy]
        if not idxs:
            return None
        idx = random.choice(idxs)
        inf = ic.info(idx)
        if not inf:
            return None
        name, pos, rc = inf
        if rc[2] - rc[0] <= 0:
            return None
        ic.remember()
        d = self.dpr()
        sx, sy = ic.client_to_screen((rc[0] + rc[2]) / 2, rc[3])
        return dict(kind="icon", idx=idx, name=name, off=(pos[0] - rc[0], pos[1] - rc[1]), w=rc[2] - rc[0], h=rc[3] - rc[1],
                    cx=sx / d, bottom=sy / d)

    def place_icon(self, ic, x, bottom):
        ic["cx"], ic["bottom"] = x, bottom
        if not (self.icons and self.icons.ok):
            return
        d = self.dpr()
        cx, cy = self.icons.screen_to_client(x * d, bottom * d)
        self.icons.set_pos(ic["idx"], cx - ic["w"] / 2 + ic["off"][0], cy - ic["h"] + ic["off"][1])

    def fling_icon(self, ic, pos, vx, vy, by):
        ic.update(cx=pos.x(), bottom=pos.y(), vx=vx, vy=vy, by=by)
        if ic not in self.icon_fly:
            self.icon_fly.append(ic)

    def restore_icons(self):
        n = self.icons.restore_all() if self.icons else 0
        self.toast(f"아이콘 {n}개를 원래 자리로 돌려놨어요" if n else "되돌릴 아이콘이 없어요")

    # ---------- 돌봄 ----------
    def feed(self):
        scr = self.scr()
        for p in self.pets:
            b = self.bowl(p.kind)
            if not b:
                x = max(scr.left() + 60, min(scr.right() - 60, p.x + random.choice([-110, 110])))
                if p.kind in BOWL_IN_EAT and "eat" in p.spr.frames:  # 먹는 그림 속 밥그릇과 같은 크기
                    bw = int(p.spr.w * EAT_BOWL[p.kind][1] / 150) + 8
                    bh = int(bw / 2) + 4 if p.kind == "dog" else int((bw - 4) * (91 / 160 if p.kind == "momo" else 57 / 96)) + 4
                else:
                    bw, bh = 72, 48
                b = self.add_thing("bowl", x, scr.bottom(), bw, bh, ch=p.kind)
            b.food = 100
            b.update()
            for _ in range(8):
                self.fx.add(x=b.x + random.uniform(-8, 8), y=b.y - 80 - random.uniform(0, 40), vy=random.uniform(60, 160), g=900,
                            ch=None, col=QColor(194, 124, 69), size=6, life=0.45)
            p.say("밥이다냥!" if p.kind == "cat" else "밥!!! 밥!!!", 1.2)
            p.set_gen(p.b_eat())
        self.snd.play("ding")

    def play_with(self, p):
        if p.kind == "momo":
            self.toast(f"{josa(p.name)} 마우스 커서를 따라 날아다녀요!")
            p.set_gen(p.m_follow())
            return
        if p.kind == "cat":
            self.toy_until = time.time() + 15
            self.toast("깃털 장난감! 마우스를 움직여서 흔들어 주세요 (15초)")
            p.set_gen(p.b_chase_toy())
        else:
            self.toast(f"{josa(p.name)} 공을 가지러 간다! 공을 클릭하면 던져요")
            p.set_gen(p.d_ball())

    def toggle_night(self):
        self.night = not self.night
        for p in self.pets:
            if self.night:
                p.set_gen(p.b_sleep())
            else:
                p.sleeping = False
                p.gen = None
        self.toast("다들 재웠어요. 쉿 🌙" if self.night else "일어나! ☀️")

    # ---------- 설정 창 / 장난 ----------
    def open_settings(self):
        if self.settings_win is None:
            self.settings_win = SettingsWindow(self)
        w = self.settings_win
        w.rebuild()
        w.show()
        w.setWindowState(w.windowState() & ~Qt.WindowMinimized)
        w.raise_()
        w.activateWindow()

    def run_prank(self, p, fn):
        self.night = False
        p.set_gen(getattr(p, fn)())

    def set_opt(self, key, v):
        self.settings[key] = v
        if key == "show_button":
            self.btn.setVisible(bool(v))
            self.shop_btn.setVisible(bool(v))
        elif key == "autostart":
            try:
                set_autostart(bool(v))
            except Exception as e:
                print("autostart", e)
        elif key == "scale":
            for p in self.pets:
                p.spr = Sprites(p.kind, int(110 * float(v)))
        elif key == "icons":
            self.refresh_surfaces()
        self.save()

    def adopt(self, kind):
        name, ok = QInputDialog.getText(None, "입양", "이름을 지어주세요", text={"cat": "보리", "dog": "콩떡"}.get(kind, PET_DEFAULT_NAME.get(kind, "모몽")))
        if ok and name.strip():
            self.add_pet(kind, name.strip()[:8])
            self.save()

    def rename(self, p):
        name, ok = QInputDialog.getText(None, "이름 바꾸기", "새 이름", text=p.name)
        if ok and name.strip():
            p.name = name.strip()[:8]
            p.say("새 이름 좋다!", 1.4)
            self.save()

    def open_sprite_dir(self):
        d = os.path.join(config_dir(), "sprites")
        for k in ("cat", "dog"):
            os.makedirs(os.path.join(d, k), exist_ok=True)
        try:
            if IS_WIN:
                os.startfile(d)
        except Exception:
            pass
        self.toast("cat / dog 폴더에 walk_1.png 처럼 넣고 다시 켜면 바뀌어요")

    # ---------- 저장 / 종료 ----------
    def save(self):
        allp = self.pets + getattr(self, "hidden_pets", [])
        self.settings["pets"] = [[p.kind, p.name, p in getattr(self, "hidden_pets", [])] for p in allp]
        self.settings["stats"] = {str(i): {k: round(v, 1) for k, v in p.stats.items()} for i, p in enumerate(allp)}
        self.settings["saved_at"] = time.time()
        save_settings(self.settings)

    def big_event(self, kind=None):
        """kind: 'lick'(강아지) / 'scratch'(고양이) / None(있는 펫 중에서 고름)"""
        if self.big is not None:
            return
        if kind is None:
            kinds = {p.kind for p in self.pets}
            opts = (["lick"] if "dog" in kinds else []) + (["scratch"] if "cat" in kinds else []) + (["scream"] if "momo" in kinds else [])
            if not opts:
                return
            kind = random.choice(opts)
        try:
            self.big = BigEvent(self, kind)
        except Exception as e:
            print("big event error", e)
            self.big = None

    def quit_all(self):
        """완전히 끄기. Qt6 의 quit() 는 창 하나라도 닫기를 거절하면 취소되므로 exit() 로 바로 끝냄"""
        self.quitting = True
        self.shutdown()
        try:
            if getattr(self, "_tray", None):
                self._tray.hide()
        except Exception:
            pass
        QApplication.exit(0)
        QTimer.singleShot(2000, lambda: os._exit(0))      # 혹시 안 꺼지면 강제로

    def shutdown(self):
        if getattr(self, "_shut", False):
            return
        self._shut = True
        self.save()
        if self.settings.get("restore_on_exit", True) and self.icons:
            try:
                self.icons.restore_all()
            except Exception:
                pass


# ----------------------------------------------------------------------------
# 상점: 물건 목록 (탭 4개: 먹이 / 장난감 / 펫 / 배경)
# ----------------------------------------------------------------------------
SHOP_TABS = (("food", "먹이", "kibble"), ("toys", "장난감", "bone"), ("pets", "펫", "pet"), ("decor", "배경", "bed"))
SHOP = {
    "food": [dict(id="kibble", name="사료 한 봉지", desc="모든 밥그릇을 가득 채워요", price=150, icon="kibble"),
             dict(id="can", name="참치 캔", desc="고양이 최애! 배부름·기분 UP", price=80, icon="can", pet="cat"),
             dict(id="fish", name="생선 간식", desc="바삭바삭 붕어 간식 (고양이)", price=60, icon="fish", pet="cat"),
             dict(id="bone", name="개껌 뼈", desc="강아지가 오래오래 씹어요", price=45, icon="bone", pet="dog"),
             dict(id="choco", name="초콜릿바", desc="모몽가 전용! 두 손으로 들고 냠냠", price=70, icon="choco", pet="momo")],
    "toys": [dict(id="yarn", name="털실 공", desc="고양이가 앞발로 툭툭 굴려요", price=30, icon="yarn", pet="cat"),
             dict(id="duck", name="삑삑 고무 오리", desc="강아지가 물고 흔들어요", price=50, icon="duck", pet="dog"),
             dict(id="ball", name="빨간 공", desc="던져주면 물어 와요 (강아지)", price=40, icon="ball", pet="dog"),
             dict(id="feather", name="깃털 낚싯대", desc="15초 동안 마우스로 흔들어 줘요", price=70, icon="e:🪶", pet="cat")],
    "pets": [dict(id="cat", name="고양이 입양", desc="새 고양이 친구를 데려와요", price=1000, icon="pet:cat"),
             dict(id="dog", name="강아지 입양", desc="새 강아지 친구를 데려와요", price=1000, icon="pet:dog"),
             dict(id="momo", name="모몽가 입양", desc="날아다니는 모몽가! 쓰다듬으면 화내요", price=1500, icon="pet:momo")],
    "decor": [dict(id="bed", name="폭신 방석", desc="졸리면 여기 와서 자요", price=350, icon="bed", decor=True),
              dict(id="tower", name="캣타워", desc="고양이가 올라가서 내려다봐요", price=500, icon="tower", decor=True),
              dict(id="plant", name="화분", desc="바탕화면에 초록 한 점", price=120, icon="e:🪴", decor=True)],
}
DECOR_SIZE = {"bed": (136, 104), "tower": (148, 222), "plant": (76, 96)}
# 캣타워 그림(ui/tower.png)에서 고양이가 앉는 발판: (왼쪽, 오른쪽, 윗면 높이) 그림 크기 대비 비율
TOWER_PLATS = ((0.06, 0.70, 0.522), (0.28, 0.95, 0.012))
MAX_PETS = 4
# 관리자(테스트용) 코드 → 코인. 출시 전에 지우거나 바꾸세요
ADMIN_CODES = {"NMADMIN": 10000, "펫부자": 100000}
_ICON_CACHE = {}


def draw_tower(p, w, h):
    """캣타워 (도트 느낌으로 직접 그림): 기둥 + 2층 발판 + 받침"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, False)
    ol = QColor(84, 48, 22)
    p.setPen(QPen(ol, 3))
    rope = QColor(222, 190, 140)
    # 기둥 (밧줄 감김)
    for x0, y0, y1 in ((38, h - 80, h - 12), (72, h - 172, h - 80)):
        p.setBrush(rope)
        p.drawRect(QRectF(x0, y0, 14, y1 - y0))
        p.setPen(QPen(QColor(176, 138, 88), 2))
        for yy in range(int(y0) + 5, int(y1), 6):
            p.drawLine(QPointF(x0 + 2, yy), QPointF(x0 + 12, yy + 3))
        p.setPen(QPen(ol, 3))
    plat = QColor(196, 132, 84)
    top = QColor(238, 220, 196)
    # 받침
    p.setBrush(plat)
    p.drawRect(QRectF(6, h - 14, w - 12, 12))
    p.setBrush(top)
    p.drawRect(QRectF(6, h - 18, w - 12, 6))
    # 아래 발판, 위 발판
    for x0, x1, yy in ((8, 70, h - 84), (32, w - 6, h - 176)):
        p.setBrush(plat)
        p.drawRect(QRectF(x0, yy + 4, x1 - x0, 12))
        p.setBrush(top)
        p.drawRect(QRectF(x0, yy, x1 - x0, 7))
    # 달랑달랑 공
    p.setPen(QPen(QColor(120, 90, 60), 2))
    p.drawLine(QPointF(w - 14, h - 160), QPointF(w - 14, h - 128))
    p.setPen(QPen(ol, 2))
    p.setBrush(QColor(232, 82, 74))
    p.drawEllipse(QRectF(w - 22, h - 130, 16, 16))
    p.restore()


def shop_icon(key, size=64):
    """상점·바탕화면에 쓸 아이콘 QPixmap"""
    ck = (key, size)
    if ck in _ICON_CACHE:
        return _ICON_CACHE[ck]
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    if key.startswith("e:"):
        emoji(p, size / 2, size / 2, size * 0.78, key[2:])
    elif key.startswith("pet:"):
        try:
            f = Sprites(key[4:], size).get("idle", 0, 1)
            k = min(size / f.width(), size / f.height())
            p.drawPixmap(QRectF((size - f.width() * k) / 2, (size - f.height() * k) / 2, f.width() * k, f.height() * k), f, QRectF(f.rect()))
        except Exception:
            emoji(p, size / 2, size / 2, size * 0.4, "🐾")
    elif key == "draw:tower":
        p.scale(size / 200, size / 200)
        p.translate(38, 2)
        draw_tower(p, 124, 196)
    else:
        img = QPixmap(res_path("ui", key + ".png"))
        if not img.isNull():
            k = min(size / img.width(), size / img.height())
            p.drawPixmap(QRectF((size - img.width() * k) / 2, (size - img.height() * k) / 2, img.width() * k, img.height() * k), img, QRectF(img.rect()))
        else:
            emoji(p, size / 2, size / 2, size * 0.4, "🎁")
    p.end()
    _ICON_CACHE[ck] = pm
    return pm


def otext(p, rect, text, size, fill, outline=QColor(70, 38, 16), align=Qt.AlignLeft | Qt.AlignVCenter, ow=3.5, bold=True):
    """테두리 있는 굵은 글씨 (게임 UI 느낌)"""
    f = QFont(TEXT_FONT)
    f.setPixelSize(int(size))
    f.setBold(bold)
    fm = QFontMetrics(f)
    tw = fm.horizontalAdvance(text)
    if align & Qt.AlignHCenter:
        x = rect.left() + (rect.width() - tw) / 2
    elif align & Qt.AlignRight:
        x = rect.right() - tw
    else:
        x = rect.left()
    y = rect.top() + (rect.height() + fm.ascent() - fm.descent()) / 2
    path = QPainterPath()
    path.addText(QPointF(x, y), f, text)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    if ow > 0:
        p.strokePath(path, QPen(outline, ow, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.fillPath(path, fill)
    p.restore()


def wood(p, r, base=QColor(186, 118, 62), outline=QColor(84, 48, 22), radius=8, grain=True, lw=3):
    """나무 판자 (결 무늬 + 위쪽 밝은 테두리)"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(outline, lw))
    p.setBrush(base)
    p.drawRoundedRect(r, radius, radius)
    p.setClipRect(r.adjusted(lw, lw, -lw, -lw))
    if grain:
        dark = base.darker(118)
        p.setPen(QPen(dark, 2))
        y = r.top() + 12
        i = 0
        while y < r.bottom() - 6:
            off = (i * 37) % 60
            x = r.left() + 10 + off
            while x < r.right() - 20:
                seg = 30 + (i * 13 + int(x)) % 50
                p.drawLine(QPointF(x, y), QPointF(min(r.right() - 8, x + seg), y))
                x += seg + 24 + (i * 7) % 20
            y += 17
            i += 1
    p.setPen(QPen(base.lighter(122), 2))
    p.drawLine(QPointF(r.left() + radius, r.top() + lw + 1), QPointF(r.right() - radius, r.top() + lw + 1))
    p.restore()


def metal_corner(p, x, y, sx, sy):
    p.save()
    p.setRenderHint(QPainter.Antialiasing, False)
    p.setPen(QPen(QColor(46, 46, 50), 2))
    p.setBrush(QColor(112, 112, 118))
    poly = [QPointF(x, y), QPointF(x + sx * 34, y), QPointF(x + sx * 34, y + sy * 12), QPointF(x + sx * 12, y + sy * 12),
            QPointF(x + sx * 12, y + sy * 34), QPointF(x, y + sy * 34)]
    p.drawPolygon(poly)
    p.setBrush(QColor(60, 60, 64))
    for bx, by in ((x + sx * 6, y + sy * 6), (x + sx * 24, y + sy * 6), (x + sx * 6, y + sy * 24)):
        p.drawEllipse(QPointF(bx, by), 2.5, 2.5)
    p.restore()


def coin(p, cx, cy, r):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(150, 92, 10), 2))
    p.setBrush(QColor(250, 196, 46))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setPen(QPen(QColor(255, 234, 140), 2))
    p.drawEllipse(QPointF(cx, cy), r * 0.55, r * 0.55)
    p.restore()


class ShopWindow(QWidget):
    W, H = 420, 852

    def __init__(self, app):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("상점")
        self.app = app
        self.tab = "food"
        self.page = 0
        self.hits = []
        self.hover = None
        self.msg, self.msg_t, self.msg_bad = "", 0.0, False
        self.dragpos = None
        self.sign = QPixmap(res_path("ui", "sign.png"))
        self.setMouseTracking(True)
        self.resize(self.W, self.H)
        scr = app.scr()
        self.move(scr.center().x() - self.W // 2, max(scr.top(), scr.center().y() - self.H // 2))
        self.t = QTimer(self)
        self.t.timeout.connect(self.update)
        self.t.start(120)

    # ----- 동작 -----
    def flash(self, text, bad=False):
        self.msg, self.msg_t, self.msg_bad = text, time.time() + 2.2, bad
        self.update()

    def items(self):
        lst = SHOP[self.tab]
        pages = max(1, (len(lst) + 3) // 4)
        self.page = min(self.page, pages - 1)
        return lst[self.page * 4:self.page * 4 + 4], pages

    def button_state(self, it):
        """(글자, 누를 수 있나, 색 종류)"""
        if it.get("decor"):
            d = self.app.settings.get("decor", {}).get(it["id"])
            if d:
                return ("치우기", True, "green") if d.get("on") else ("놓기", True, "green")
        if it["id"] in ("cat", "dog") and len(self.app.pets) >= MAX_PETS:
            return ("가득 참", False, "gray")
        if self.app.coins() < it["price"]:
            return ("사기", False, "gray")
        return ("사기", True, "gold")

    def press_item(self, it):
        txt, ok, _ = self.button_state(it)
        if not ok:
            self.flash("코인이 부족해요! 똥 치우고 쓰다듬어 주면 모여요" if txt == "사기" else f"펫은 {MAX_PETS}마리까지예요", True)
            self.app.snd.play("tap")
            return
        msg = self.app.shop_buy(it)
        if msg:
            self.flash(msg)

    # ----- 그리기 -----
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self.hits = []
        W = self.W
        cream = QColor(255, 244, 222)
        # 큰 나무 판
        panel = QRectF(8, 150, W - 16, self.H - 158)
        wood(p, panel, QColor(176, 108, 56), lw=4, radius=10)
        inner = panel.adjusted(10, 10, -10, -10)
        p.setPen(QPen(QColor(122, 70, 32), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(inner, 6, 6)
        for (x, y, sx, sy) in ((panel.left() - 2, panel.top() - 2, 1, 1), (panel.right() + 2, panel.top() - 2, -1, 1),
                               (panel.left() - 2, panel.bottom() + 2, 1, -1), (panel.right() + 2, panel.bottom() + 2, -1, -1)):
            metal_corner(p, x, y, sx, sy)
        # 간판 (보내준 그림)
        if not self.sign.isNull():
            sw = W - 30
            sh = sw * self.sign.height() / self.sign.width()
            p.drawPixmap(QRectF(15, 2, sw, sh), self.sign, QRectF(self.sign.rect()))
        # 코인 판
        cr = QRectF(30, 200, 156, 40)
        wood(p, cr, QColor(150, 88, 44), radius=6, grain=False)
        coin(p, cr.left() + 22, cr.center().y(), 11)
        otext(p, cr.adjusted(40, 0, -10, 0), f"{self.app.coins():,} G", 19, cream, align=Qt.AlignRight | Qt.AlignVCenter)
        # 닫기 버튼
        xc = QPointF(W - 46, 220)
        hov = self.hover == "close"
        p.setPen(QPen(QColor(90, 20, 18), 3))
        p.setBrush(QColor(236, 74, 62) if hov else QColor(212, 56, 48))
        p.drawEllipse(xc, 19, 19)
        p.setPen(QPen(QColor(255, 236, 228), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(xc + QPointF(-7, -7), xc + QPointF(7, 7))
        p.drawLine(xc + QPointF(7, -7), xc + QPointF(-7, 7))
        self.hits.append((QRectF(xc.x() - 20, xc.y() - 20, 40, 40), "close", self.hide))
        # 코드 입력 버튼
        cb = QRectF(W - 140, 202, 72, 36)
        wood(p, cb, QColor(214, 150, 88) if self.hover == "code" else QColor(170, 104, 54), radius=6, grain=False)
        otext(p, cb, "코드", 16, cream, align=Qt.AlignCenter)
        self.hits.append((cb, "code", self.enter_code))
        # 탭
        tx, ty, tw, th = 26, 254, (W - 52) / 4, 48
        body = QRectF(24, ty + th - 4, W - 48, 448)
        for i, (key, label, icon) in enumerate(SHOP_TABS):
            r = QRectF(tx + i * tw + 2, ty + (0 if key == self.tab else 6), tw - 4, th - (0 if key == self.tab else 6))
            act = key == self.tab
            base = QColor(214, 150, 88) if act else (QColor(170, 104, 54) if self.hover == "tab" + key else QColor(150, 90, 46))
            wood(p, r.adjusted(0, 0, 0, 10), base, radius=7, grain=False)
            ic = shop_icon("pet:dog" if icon == "pet" else icon, 26)
            p.drawPixmap(QPointF(r.left() + 6, r.top() + (r.height() - 26) / 2 + 2), ic)
            otext(p, r.adjusted(32, 2, -2, 0), label, 15 if len(label) < 3 else 13, cream)
            self.hits.append((r, "tab" + key, lambda key=key: self.set_tab(key)))
        # 물건 칸
        wood(p, body, QColor(214, 150, 88), radius=6, grain=False, lw=3)
        lst, pages = self.items()
        y = body.top() + 12
        for it in lst:
            card = QRectF(body.left() + 10, y, body.width() - 20, 96)
            wood(p, card, QColor(196, 128, 68), radius=7)
            slot = QRectF(card.left() + 10, card.top() + 11, 74, 74)
            p.setPen(QPen(QColor(92, 52, 24), 3))
            p.setBrush(QColor(140, 84, 42))
            p.drawRoundedRect(slot, 5, 5)
            p.drawPixmap(slot.adjusted(6, 6, -6, -6).toRect(), shop_icon(it["icon"], 62))
            tx0 = slot.right() + 12
            otext(p, QRectF(tx0, card.top() + 8, 220, 26), it["name"], 18, cream)
            otext(p, QRectF(tx0, card.top() + 34, 250, 20), it["desc"], 12.5, QColor(255, 236, 210), outline=QColor(96, 52, 20), ow=2.5, bold=False)
            coin(p, tx0 + 10, card.top() + 72, 9)
            otext(p, QRectF(tx0 + 24, card.top() + 60, 90, 24), f"{it['price']:,} G", 16, cream)
            txt, ok, col = self.button_state(it)
            br = QRectF(card.right() - 96, card.top() + 56, 84, 32)
            hk = "buy" + it["id"]
            fillc = {"gold": QColor(246, 190, 58), "green": QColor(120, 196, 96), "gray": QColor(168, 150, 132)}[col]
            if self.hover == hk and ok:
                fillc = fillc.lighter(112)
            p.setPen(QPen(QColor(110, 64, 16) if col != "gray" else QColor(100, 86, 74), 3))
            p.setBrush(fillc)
            p.drawRoundedRect(br, 6, 6)
            p.setPen(QPen(fillc.lighter(125), 2))
            p.drawLine(QPointF(br.left() + 6, br.top() + 4), QPointF(br.right() - 6, br.top() + 4))
            otext(p, br, txt, 16, QColor(120, 62, 14) if col != "gray" else QColor(90, 78, 68), outline=QColor(255, 240, 200), ow=2,
                  align=Qt.AlignCenter)
            self.hits.append((br, hk, lambda it=it: self.press_item(it)))
            y += 106
        # 아래: 쪽 넘기기
        by = body.bottom() + 14
        cx = W / 2 + 60
        for k, (dx, ch) in enumerate(((-70, "<"), (70, ">"))):
            r = QRectF(cx + dx - 20, by, 40, 36)
            wood(p, r, QColor(214, 150, 88) if self.hover == f"pg{k}" else QColor(196, 128, 68), radius=6, grain=False)
            otext(p, r, ch, 20, QColor(250, 200, 70), align=Qt.AlignCenter)
            self.hits.append((r, f"pg{k}", lambda d=(-1 if k == 0 else 1), n=pages: self.turn(d, n)))
        pr = QRectF(cx - 46, by, 92, 36)
        p.setPen(QPen(QColor(84, 48, 22), 2))
        p.setBrush(QColor(110, 62, 28))
        p.drawRoundedRect(pr.adjusted(26, 2, -26, -2), 4, 4)
        otext(p, pr, f"{self.page + 1} / {pages}", 16, cream, align=Qt.AlignCenter)
        # 펫 수
        pc = QRectF(30, by, 104, 36)
        wood(p, pc, QColor(150, 88, 44), radius=6, grain=False)
        otext(p, pc, f"펫 {len(self.app.pets)}/{MAX_PETS}", 14, cream, align=Qt.AlignCenter)
        otext(p, QRectF(24, self.H - 50, W - 48, 22), "코인 모으기: 똥 치우기 +15 · 어지른 것 +5 · 쓰다듬기 +1", 12, QColor(255, 226, 190), ow=2.5,
              align=Qt.AlignCenter, bold=False)
        # 알림
        if self.msg and time.time() < self.msg_t:
            mr = QRectF(40, body.bottom() - 54, W - 80, 40)
            p.setPen(QPen(QColor(84, 48, 22), 3))
            p.setBrush(QColor(255, 236, 214, 245) if not self.msg_bad else QColor(255, 214, 206, 245))
            p.drawRoundedRect(mr, 10, 10)
            otext(p, mr.adjusted(8, 0, -8, 0), self.msg, 13, QColor(90, 50, 20), outline=QColor(255, 255, 255), ow=0,
                  align=Qt.AlignCenter)

    def enter_code(self):
        code, ok = QInputDialog.getText(self, "코드 입력", "코드를 입력하세요")
        if not ok or not code.strip():
            return
        c = code.strip().upper()
        if c in ADMIN_CODES:
            n = ADMIN_CODES[c]
            self.app.add_coins(n)
            self.app.save()
            self.app.snd.play("ding")
            self.flash(f"관리자 코드! +{n:,} G")
        else:
            self.app.snd.play("tap")
            self.flash("없는 코드예요", True)

    def set_tab(self, key):
        self.tab, self.page = key, 0
        self.app.snd.play("tap")
        self.update()

    def turn(self, d, pages):
        self.page = (self.page + d) % pages
        self.update()

    # ----- 마우스 -----
    def hit(self, pos):
        for r, key, fn in self.hits:
            if r.contains(QPointF(pos)):
                return key, fn
        return None, None

    def mouseMoveEvent(self, e):
        if self.dragpos is not None and e.buttons() & Qt.LeftButton:
            self.move(QCursor.pos() - self.dragpos)
            return
        key, _ = self.hit(e.position().toPoint())
        if key != self.hover:
            self.hover = key
            self.setCursor(Qt.PointingHandCursor if key else Qt.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        key, fn = self.hit(e.position().toPoint())
        if fn:
            fn()
            self.update()
        else:
            self.dragpos = QCursor.pos() - self.pos()

    def mouseReleaseEvent(self, e):
        self.dragpos = None

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()


# ----------------------------------------------------------------------------
# 바탕화면 🐾 설정 버튼 (끌어서 옮길 수 있음, 누르면 설정 창)
# ----------------------------------------------------------------------------
class DeskButton(QWidget):
    SIZE = 58

    def __init__(self, app):
        super().__init__(None, TOP_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.app = app
        self.resize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("설정 (끌어서 옮기기)")
        self.gear = ui_pix("gear")
        self.press = None
        self.hover = False
        self.pos_key = "btn_pos"
        pos = app.settings.get("btn_pos")
        scr = app.scr()
        if pos:
            x, y = pos
        else:
            x, y = scr.right() - self.width() - 24, scr.bottom() - self.height() - 150
        self.move(max(scr.left(), min(scr.right() - self.width(), int(x))), max(scr.top(), min(scr.bottom() - self.height(), int(y))))
        try:
            spr = Sprites("dog", 44)
            self.face = spr.get("idle", 0, 1)
        except Exception:
            self.face = None

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.press = (QCursor.pos(), self.pos(), False)

    def mouseMoveEvent(self, e):
        if not self.press:
            return
        c0, p0, moved = self.press
        d = QCursor.pos() - c0
        if moved or abs(d.x()) + abs(d.y()) > 6:
            self.press = (c0, p0, True)
            self.move(p0 + d)

    def mouseReleaseEvent(self, e):
        pr, self.press = self.press, None
        if not pr:
            return
        if pr[2]:
            self.app.settings[self.pos_key] = [self.x(), self.y()]
            self.app.save()
        else:
            self.clicked()

    def clicked(self):
        self.app.open_settings()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.SIZE
        if self.gear is not None:      # 톱니바퀴 그림 (글씨 없음). 마우스 올리면 살짝 돌아감
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.translate(s / 2, s / 2)
            if self.hover:
                p.rotate(22)
            m = s / 2 - 3
            p.drawPixmap(QRectF(-m, -m, 2 * m, 2 * m), self.gear, QRectF(self.gear.rect()))
            return
        p.setPen(QPen(QColor(90, 58, 34), 2.5))
        p.setBrush(QColor(255, 236, 205) if self.hover else QColor(255, 248, 236, 235))
        p.drawEllipse(QRectF(3, 3, s - 6, s - 6))
        if self.face is not None:
            f = self.face
            k = min((s - 14) / f.width(), (s - 14) / f.height())
            w, h = f.width() * k, f.height() * k
            p.drawPixmap(QRectF((s - w) / 2, (s - h) / 2 + 2, w, h), f, QRectF(f.rect()))
        else:
            emoji(p, s / 2, s / 2, 24, "🐾")
        emoji(p, s - 12, s - 12, 13, "⚙️")
        f = QFont(TEXT_FONT, 8)
        f.setBold(True)
        p.setFont(f)
        r = QRectF(0, s, s, 16)
        p.setPen(QColor(255, 255, 255))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            p.drawText(r.translated(dx, dy), Qt.AlignCenter, "설정")
        p.setPen(QColor(59, 42, 32))
        p.drawText(r, Qt.AlignCenter, "설정")


class ShopSign(DeskButton):
    """바탕화면 '상점' 간판 (보내준 그림). 누르면 상점, 끌어서 옮기기"""

    def __init__(self, app):
        super().__init__(app)
        self.pm = QPixmap(res_path("ui", "sign.png"))
        w = 176
        h = int(w * self.pm.height() / self.pm.width()) if not self.pm.isNull() else 86
        self.resize(w, h + 4)
        self.setToolTip("상점 (끌어서 옮기기)")
        self.pos_key = "shop_pos"
        scr = app.scr()
        pos = app.settings.get("shop_pos") or [scr.right() - w - 100, scr.bottom() - h - 250]
        self.move(max(scr.left(), min(scr.right() - w, int(pos[0]))), max(scr.top(), min(scr.bottom() - h, int(pos[1]))))

    def clicked(self):
        self.app.snd.play("ding")
        self.app.open_shop()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0, 0, 0, -4)
        if self.hover:
            r = r.adjusted(-0, -3, 0, -3)
        if not self.pm.isNull():
            p.drawPixmap(r, self.pm, QRectF(self.pm.rect()))
        else:
            otext(p, r, "SHOP", 30, QColor(250, 200, 70), align=Qt.AlignCenter)


# ----------------------------------------------------------------------------
# 설정 창 (돌보기 + 장난 + 설정을 한곳에)
# ----------------------------------------------------------------------------
SETTINGS_QSS = """
QWidget { font-family: 'Malgun Gothic', 'Noto Sans CJK KR'; font-size: 10pt; color: #3b2a20; }
QWidget#root { background: #fff8ee; }
QGroupBox { background: #ffffff; border: 2px solid #efd9bf; border-radius: 12px; margin-top: 14px; padding: 10px 10px 8px 10px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #8a5a34; }
QPushButton { background: #ffe9cc; border: 1px solid #e3bf93; border-radius: 9px; padding: 6px 10px; }
QPushButton:hover { background: #ffdcae; }
QPushButton#danger { background: #ffe1dc; border-color: #e7a79c; }
QProgressBar { border: none; background: #f3e6d6; border-radius: 5px; height: 10px; max-height: 10px; text-align: center; }
QProgressBar::chunk { border-radius: 5px; }
QLineEdit { border: 1px solid #e3bf93; border-radius: 7px; padding: 3px 6px; background: #fffdf9; font-weight: bold; }
QComboBox { border: 1px solid #e3bf93; border-radius: 7px; padding: 3px 6px; background: #fffdf9; }
QSlider::groove:horizontal { height: 6px; background: #f3e6d6; border-radius: 3px; }
QSlider::handle:horizontal { width: 16px; margin: -6px 0; border-radius: 8px; background: #e8944a; }
QSlider::sub-page:horizontal { background: #f4b673; border-radius: 3px; }
"""
BAR_COLORS = {"full": "#f2a93b", "happy": "#ff6b8a", "energy": "#5bb5e8"}


class SettingsWindow(QWidget):
    def __init__(self, app):
        super().__init__(None, Qt.Window)
        self.app = app
        self.setObjectName("root")
        self.setWindowTitle("설정")
        self.setWindowIcon(QIcon(tray_pixmap()))
        self.setStyleSheet(SETTINGS_QSS)
        self.setMinimumWidth(460)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(14, 10, 14, 14)
        self.lay.setSpacing(4)
        self.pet_box = QGroupBox("🐾 우리 애들")
        self.pet_lay = QVBoxLayout(self.pet_box)
        self.lay.addWidget(self.pet_box)
        self.rows = []
        # 돌보기
        care = QGroupBox("🍚 돌보기")
        g = QGridLayout(care)
        b = QPushButton("🍚 밥 주기")
        b.clicked.connect(app.feed)
        g.addWidget(b, 0, 0)
        b = QPushButton("🧹 똥·어지른 것 다 치우기")
        b.clicked.connect(app.clean_all)
        g.addWidget(b, 0, 1)
        self.night_btn = QPushButton()
        self.night_btn.clicked.connect(lambda: (app.toggle_night(), self.sync()))
        g.addWidget(self.night_btn, 1, 0)
        b = QPushButton("↩️ 아이콘 원래 자리로")
        b.clicked.connect(app.restore_icons)
        g.addWidget(b, 1, 1)
        b = QPushButton("👅 깜짝 핥기 보기")
        b.clicked.connect(lambda: app.big_event("lick"))
        g.addWidget(b, 3, 0)
        b = QPushButton("🐾 깜짝 할퀴기 보기")
        b.clicked.connect(lambda: app.big_event("scratch"))
        g.addWidget(b, 3, 1)
        b = QPushButton("😱 깜짝 소리 지르기 보기")
        b.clicked.connect(lambda: app.big_event("scream"))
        g.addWidget(b, 4, 0)
        tip = QLabel("펫을 마우스로 문지르면 쓰담쓰담, 꾹 누르고 끌면 들어 올려요. 똥은 클릭하면 치워져요.")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#8a7262; font-size:9pt; font-weight:normal;")
        g.addWidget(tip, 2, 0, 1, 2)
        self.lay.addWidget(care)
        # 설정
        opt = QGroupBox("⚙️ 설정")
        v = QVBoxLayout(opt)
        st = app.settings
        for key, label, lo, hi, scale, names in (("speed", "움직이는 속도", 2, 12, 10, ("느긋하게", "보통", "빠르게")),
                                                  ("activity", "장난 빈도", 2, 20, 10, ("얌전하게", "보통", "정신없게")),
                                                  ("scale", "크기", 6, 16, 10, ("작게", "보통", "크게"))):
            h = QHBoxLayout()
            lab = QLabel(label)
            lab.setFixedWidth(92)
            h.addWidget(lab)
            sl = QSlider(Qt.Horizontal)
            sl.setRange(lo, hi)
            sl.setValue(int(round(float(st.get(key, DEFAULTS[key])) * scale)))
            val = QLabel()
            val.setFixedWidth(62)

            def upd(x, key=key, scale=scale, names=names, lo=lo, hi=hi, val=val):
                u = (x - lo) / max(1, hi - lo)
                val.setText(names[0] if u < 0.34 else names[1] if u < 0.67 else names[2])
            upd(sl.value())
            sl.valueChanged.connect(upd)
            sl.sliderReleased.connect(lambda sl=sl, key=key, scale=scale: app.set_opt(key, sl.value() / scale))
            sl.valueChanged.connect(lambda x, sl=sl, key=key, scale=scale: None if sl.isSliderDown() else app.set_opt(key, x / scale))
            h.addWidget(sl, 1)
            h.addWidget(val)
            v.addLayout(h)
        for key, label in (("icons", "바탕화면 아이콘 건드리기 (위치만 바꿔요, 파일은 안전)"),
                           ("cursor", "마우스 커서 사냥 / 물고 도망가기"),
                           ("notepad", "고양이가 메모장 열고 키보드 밟기"),
                           ("windows", "강아지가 창 물고 흔들기"),
                           ("sound", "효과음"),
                           ("bigevent", "가끔 화면 꽉 채우는 깜짝 이벤트 (핥기·할퀴기·소리 지르기)"),
                           ("restore_on_exit", "끌 때 아이콘 원래 자리로 되돌리기"),
                           ("show_button", "바탕화면에 설정·상점 버튼 보이기"),
                           ("autostart", "컴퓨터 켤 때 자동으로 실행")):
            c = QCheckBox(label)
            c.setStyleSheet("font-weight:normal;")
            c.setChecked(bool(st.get(key, DEFAULTS.get(key, True))))
            c.toggled.connect(lambda x, key=key: app.set_opt(key, x))
            v.addWidget(c)
        self.lay.addWidget(opt)
        # 아래 버튼
        h = QHBoxLayout()
        for text, fn in (("🐱 고양이 데려오기", lambda: (app.adopt("cat"), self.rebuild())),
                         ("🐶 강아지 데려오기", lambda: (app.adopt("dog"), self.rebuild())),
                         ("🐿️ 모몽가 데려오기", lambda: (app.adopt("momo"), self.rebuild())),
                         ("🛒 상점", app.open_shop),
                         ("🖼 그림 폴더", app.open_sprite_dir)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            h.addWidget(b)
        self.lay.addLayout(h)
        h = QHBoxLayout()
        h.addStretch(1)
        b = QPushButton("창 닫기 (펫은 계속 놀아요)")
        b.clicked.connect(self.hide)
        h.addWidget(b)
        b = QPushButton("삭제")
        b.setObjectName("danger")
        b.setToolTip("바로가기와 설치 파일을 지우고 꺼요 (설정·아이콘 백업은 남아요)")
        b.clicked.connect(lambda: uninstall(app))
        if IS_WIN and getattr(sys, "frozen", False):
            h.addWidget(b)
        b = QPushButton("끄기")
        b.setObjectName("danger")
        b.clicked.connect(app.quit_all)
        h.addWidget(b)
        self.lay.addLayout(h)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sync)
        self.timer.start(500)

    def rebuild(self):
        while self.pet_lay.count():
            it = self.pet_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.rows = []
        for p in self.app.all_pets():
            self.pet_lay.addWidget(self.pet_row(p))
        if not self.app.all_pets():
            self.pet_lay.addWidget(QLabel("아무도 없어요. 아래에서 데려와 주세요."))
        self.sync()
        self.adjustSize()

    def pet_row(self, p):
        fr = QFrame()
        g = QGridLayout(fr)
        g.setContentsMargins(2, 4, 2, 4)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(3)
        pic = QLabel()
        pm = p.spr.get("idle", 0, 1)
        pic.setPixmap(pm.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        pic.setFixedSize(68, 68)
        pic.setAlignment(Qt.AlignCenter)
        g.addWidget(pic, 0, 0, 4, 1)
        name = QLineEdit(p.name)
        name.setMaxLength(8)
        name.setFixedWidth(110)
        name.editingFinished.connect(lambda p=p, e=name: self.rename(p, e.text()))
        mood = QLabel()
        mood.setStyleSheet("font-weight:normal; color:#8a7262;")
        top = QHBoxLayout()
        top.addWidget(name)
        top.addWidget(mood, 1)
        g.addLayout(top, 0, 1, 1, 3)
        bars = {}
        for i, (key, label) in enumerate((("full", "배부름"), ("happy", "기분"), ("energy", "기운"))):
            l = QLabel(label)
            l.setStyleSheet("font-weight:normal; font-size:9pt;")
            g.addWidget(l, 1 + i, 1)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            g.addWidget(bar, 1 + i, 2, 1, 2)
            bars[key] = bar
        h = QHBoxLayout()
        b = QPushButton("🧶 놀아주기")
        b.clicked.connect(lambda _=False, p=p: self.app.play_with(p))
        h.addWidget(b)
        combo = QComboBox()
        for nm, fn, _w in PRANKS.get(p.kind, DOG_PRANKS):
            combo.addItem(nm, fn)
        h.addWidget(combo, 1)
        b = QPushButton("장난 시키기")
        b.clicked.connect(lambda _=False, p=p, c=combo: self.app.run_prank(p, c.currentData()))
        h.addWidget(b)
        hb = QCheckBox("숨기기")
        hb.setToolTip("체크하면 이 펫이 화면에서 완전히 사라져요 (말풍선·소리·장난도 전부 멈춤)")
        hb.setStyleSheet("font-weight:normal;")
        hb.setChecked(p in self.app.hidden_pets)
        hb.toggled.connect(lambda on, p=p: self.app.hide_pet(p) if on else self.app.show_pet(p))
        h.addWidget(hb)
        b = QPushButton("집에 보내기")
        b.setObjectName("danger")
        b.clicked.connect(lambda _=False, p=p: (self.app.remove_pet(p), self.rebuild()))
        h.addWidget(b)
        g.addLayout(h, 4, 0, 1, 4)
        self.rows.append((p, mood, bars))
        return fr

    def rename(self, p, text):
        text = text.strip()[:8]
        if text and text != p.name:
            p.name = text
            self.app.save()

    def sync(self):
        if not self.isVisible():
            return
        for p, mood, bars in self.rows:
            if p not in self.app.pets:
                continue
            st = p.stats
            m = "쿨쿨 자는 중" if p.sleeping else "배고파해요" if st["full"] < 25 else "심심해해요" if st["happy"] < 30 else "아주 행복해요" if st["happy"] > 75 else "평온해요"
            mood.setText(PET_EMOJI.get(p.kind, "🐾") + " " + m)
            for k, bar in bars.items():
                v = int(st[k])
                bar.setValue(v)
                col = "#e8443a" if v < 25 else BAR_COLORS[k]
                bar.setStyleSheet(f"QProgressBar::chunk {{ background: {col}; border-radius: 5px; }}")
        self.night_btn.setText("☀️ 깨우기" if self.app.night else "🌙 불 끄고 재우기")

    def closeEvent(self, e):
        if getattr(self.app, "quitting", False):
            e.accept()
            return
        e.ignore()
        self.hide()


def tray_pixmap():
    s = Sprites("dog", 30)
    pm = QPixmap(32, 32)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    src = s.get("idle", 0, 1)
    p.drawPixmap(QRectF(0, 0, 32, 32), src, QRectF(src.rect()))
    p.end()
    return pm


SINGLE_KEY = "NyangMeong-single-instance"
_APP = None


# ----------------------------------------------------------------------------
# 설치: exe 를 처음 더블클릭하면 내 PC(%LOCALAPPDATA%\NyangMeong)에 복사하고
#       바탕화면·시작 메뉴 바로가기를 만든 뒤 거기서 다시 실행 (관리자 권한 필요 없음)
# ----------------------------------------------------------------------------
def install_dir():
    return os.path.join(os.environ.get("LOCALAPPDATA") or config_dir(), APP_NAME)


SHORTCUT_NAME = "바탕화면 펫.lnk"
OLD_SHORTCUT_NAMES = ("냥멍.lnk",)


def _shortcut_paths(name=SHORTCUT_NAME):
    out = []
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        for folder in ("Desktop", "Programs"):
            try:
                out.append(os.path.join(os.path.expandvars(winreg.QueryValueEx(k, folder)[0]), name))
            except OSError:
                pass
        winreg.CloseKey(k)
    except Exception:
        pass
    if not out:
        out = [os.path.join(os.path.expanduser("~"), "Desktop", name)]
    return out


def make_shortcuts(target):
    for old in OLD_SHORTCUT_NAMES:          # 예전 이름 바로가기 정리
        for lnk in _shortcut_paths(old):
            try:
                os.remove(lnk)
            except OSError:
                pass
    for lnk in _shortcut_paths():
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:NM_LNK);"
              "$s.TargetPath=$env:NM_TGT;$s.WorkingDirectory=(Split-Path $env:NM_TGT);"
              "$s.IconLocation=$env:NM_TGT+',0';$s.Description='바탕화면 펫';$s.Save()")
        env = dict(os.environ, NM_LNK=lnk, NM_TGT=target)
        try:
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           env=env, creationflags=0x08000000, timeout=20)
        except Exception as e:
            print("shortcut", e)


def self_install():
    """설치가 필요하면 설치하고 설치된 쪽을 실행한 뒤 True (이 프로세스는 끝내야 함)"""
    if not (IS_WIN and getattr(sys, "frozen", False)) or os.environ.get("NM_NO_INSTALL"):
        return False
    me = os.path.abspath(sys.executable)
    d = install_dir()
    dst = os.path.join(d, "NyangMeong.exe")
    if os.path.normcase(os.path.dirname(me)) == os.path.normcase(d):
        return False
    try:
        import shutil
        os.makedirs(d, exist_ok=True)
        # 예전 버전이 켜져 있으면 끄고 덮어쓰기
        subprocess.run(["taskkill", "/F", "/IM", "NyangMeong.exe", "/FI", f"PID ne {os.getpid()}"],
                       creationflags=0x08000000, capture_output=True, timeout=10)
        for _ in range(10):
            try:
                shutil.copy2(me, dst)
                break
            except PermissionError:
                time.sleep(0.5)
        make_shortcuts(dst)
        subprocess.Popen([dst], close_fds=True, creationflags=0x00000008)      # DETACHED_PROCESS
        return True
    except Exception as e:
        print("install failed, run in place:", e)
        return False


def uninstall(app):
    """바로가기·자동 실행 지우고, 끈 다음 설치 폴더 삭제"""
    try:
        set_autostart(False)
    except Exception:
        pass
    for nm_ in (SHORTCUT_NAME,) + OLD_SHORTCUT_NAMES:
        for lnk in _shortcut_paths(nm_):
            try:
                os.remove(lnk)
            except OSError:
                pass
    d = install_dir()
    if IS_WIN and os.path.isdir(d):
        subprocess.Popen(f'cmd /c timeout /t 3 /nobreak >nul & rmdir /s /q "{d}"', creationflags=0x08000000 | 0x00000008)
    app.quit_all()


def main():
    if self_install():
        return
    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setApplicationName(APP_NAME)
    # 이미 켜져 있으면 → 그쪽 설정 창만 열고 끝 (exe 를 한 번 더 누르면 설정 창)
    sock = QLocalSocket()
    sock.connectToServer(SINGLE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return
    QLocalServer.removeServer(SINGLE_KEY)
    server = QLocalServer()
    server.listen(SINGLE_KEY)
    settings = load_settings()
    app = App(qapp, settings)
    globals()["_APP"] = app
    server.newConnection.connect(lambda: (server.nextPendingConnection(), app.open_settings()))
    app._server = server
    tray = None
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray = QSystemTrayIcon(QIcon(tray_pixmap()))
        tray.setToolTip("바탕화면 펫 - 누르면 설정 창")
        tm = QMenu()
        tm.addAction("설정 열기", app.open_settings)
        tm.addAction("상점 열기", app.open_shop)
        tm.addAction("밥 주기", app.feed)
        tm.addSeparator()
        tm.addAction("끄기", app.quit_all)
        tray.setContextMenu(tm)
        tray.activated.connect(lambda r: app.open_settings() if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        tray.show()
        app._tray, app._tmenu = tray, tm
    qapp.aboutToQuit.connect(app.shutdown)
    if not app.pets:
        app.add_pet("cat", "보리")
    if settings.get("first_run", True) and not os.environ.get("NM_SELFTEST"):
        settings["first_run"] = False
        app.save()
        QTimer.singleShot(1200, app.open_settings)

    # 자체 테스트 (개발용): NM_SELFTEST=1 → 모든 장난을 차례로 실행해 보고 오류를 출력
    if os.environ.get("NM_SELFTEST"):
        jobs = []
        for p in app.pets:
            for _n, fn, _w in PRANKS.get(p.kind, DOG_PRANKS):
                jobs.append((p, fn))
        for p in app.pets:
            jobs += [(p, "b_poop"), (p, "b_sleep"), (p, "b_petted"), (p, "b_tap")]
        per = float(os.environ.get("NM_SELFTEST_SEC", "4"))
        log = []

        def nxt():
            if jobs:
                p, fn = jobs.pop(0)
                log.append(f"{p.kind}.{fn}")
                if fn == "b_poop":
                    app.feed()
                p.set_gen(getattr(p, fn)())
            else:
                print("RAN", len(log), "ERRORS", app.errors)
                qapp.quit()
        t = QTimer()
        t.timeout.connect(nxt)
        t.start(int(per * 1000))
        app._selftest_timer = t
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
