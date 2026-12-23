import io
import json
import time
import os
import shutil
import smtplib
import socket
import threading
import requests
import base64
from urllib.parse import urlparse, parse_qs
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
import hashlib
import win32clipboard
import fitz
from PIL import ImageGrab, Image, ImageChops
import pyautogui
import pyperclip
import ctypes
import tkinter as tk

def is_internet_connected():
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=2)
        return True
    except OSError:
        return False

# ==========================================
# CẤU HÌNH THEO DÕI QUA DISCORD
# ==========================================
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/1517741146816778305/YK4Vxd1u5Ld0rlj-nD-1XsYd3KHtf5K2xULso8e3iof5auLIB6gTZT1RKgGds_plBgtm"

def send_discord(content):
    """Gửi 1 tin nhắn riêng lẻ lên Discord Webhook.
    Sử dụng Discord markdown để định dạng đẹp.
    Giới hạn 2000 ký tự."""
    if not DISCORD_WEBHOOK_URL:
        return
    # Cắt gọn nếu quá dài
    if len(content) > 1950:
        content = content[:1900] + "\n...[BI CAT BOT]..."
    try:
        requests.post(DISCORD_WEBHOOK_URL, json={"content": content}, timeout=5)
    except:
        pass  # Im lặng nếu lỗi mạng

def draw_circle_overlay(x, y, radius=15, duration_sec=0.8, color="red"):
    """Vẽ một vòng tròn đỏ tạm thời tại (x, y) để chỉ thị điểm nhấp chuột."""
    def task():
        try:
            root = tk.Tk()
            root.overrideredirect(True)
            root.wm_attributes("-topmost", True)
            root.wm_attributes("-transparentcolor", "white")
            
            size = radius * 2 + 10
            pos_x = x - size // 2
            pos_y = y - size // 2
            root.geometry(f"{size}x{size}+{pos_x}+{pos_y}")
            
            canvas = tk.Canvas(root, width=size, height=size, bg="white", highlightthickness=0)
            canvas.pack()
            
            canvas.create_oval(5, 5, size - 5, size - 5, outline=color, width=3)
            root.after(int(duration_sec * 1000), root.destroy)
            root.mainloop()
        except:
            pass

    threading.Thread(target=task, daemon=True).start()

# ==========================================
# CẤU HÌNH TỌA ĐỘ CHUỘT HỆ THỐNG
# Bạn hãy dùng công cụ check_mouse_position.py hoặc các công cụ chụp ảnh màn hình
# để xem tọa độ (X, Y) và màu sắc trên màn hình thật của bạn nhé.
# ==========================================

# 1. Tọa độ các điểm focus giao diện chính
FCS_GEM_LMS = (134, 957)      # Tọa độ focus trình duyệt chứa LMS và NBLM (Trái)
FCS_ON_NBLM = (895, 401)       # Tọa độ focus NotebookLM
FCS_ON_EDIT_LMS = (1030, 544)   # Tọa độ focus giữa Modal Edit câu hỏi trên LMS
FCS_LMS_CANCEL = (24, 702)     # Tọa độ focus an toàn để đóng modal bằng nút Cancel
FCS_ON_GEM = (1607, 297)       # Tọa độ focus Gemini

# 2. Cấu hình Gemini (Phải Trên)
GEMINI_CHATBOX_X = 1526
GEMINI_CHATBOX_Y = 445
GEMINI_CHATBOX = (GEMINI_CHATBOX_X, GEMINI_CHATBOX_Y)   # Tọa độ ô chat Gemini

GEMINI_SEND_BTN_X = 1872
GEMINI_SEND_BTN_Y = 455
GEMINI_SEND_BTN = (GEMINI_SEND_BTN_X, GEMINI_SEND_BTN_Y)  # Tọa độ nút gửi của Gemini

GEMINI_MICRO_REGION = (1843, 434, 61, 65) # Vùng tìm ảnh micro rảnh rỗi Gemini: từ (1843, 434) đến (1904, 499)
GEMINI_SEND_PIXEL_X = 1864
GEMINI_SEND_PIXEL_Y = 474
GEMINI_SEND_PIXEL = (GEMINI_SEND_PIXEL_X, GEMINI_SEND_PIXEL_Y) # (Legacy) Tọa độ pixel kiểm tra nút Send của Gemini
GEMINI_IDLE_COLOR = (138, 184, 224) # (Legacy) Màu RGB rảnh rỗi chuẩn của nút Send Gemini

GEMINI_COPY_REGION = (1294, 107, 585, 320) # Vùng tìm ảnh copy Gemini
GEMINI_COPY_FALLBACK = (1482, 335)

# 3. Cấu hình NotebookLM
NBLM_CHATBOX = (530, 936)      # Tọa độ ô chat NotebookLM
NBLM_SEND_BTN_X = 889
NBLM_SEND_BTN_Y = 922
NBLM_SEND_BTN = (NBLM_SEND_BTN_X, NBLM_SEND_BTN_Y)     # Tọa độ nút gửi của NotebookLM

NBLM_CHECK_PIXEL = (878, 945)   # Tọa độ pixel kiểm tra của NotebookLM chính (thay 887,956 -> 878,945)
NBLM_PROCESSING_PIXEL = (888, 938) # Tọa độ pixel kiểm tra riêng cho trạng thái processing (888, 938)
NBLM_PROCESSING_COLOR = (0, 0, 0)   # Màu đen (0, 0, 0) khi đang xử lý tại NBLM_PROCESSING_PIXEL
NBLM_IDLE_COLOR = (235, 235, 235) # Màu gốc của nút gửi NBLM khi đã phản hồi xong
NBLM_INPUT_LOADED_COLOR = (66, 88, 241) # Màu nút gửi khi nạp input xong
NBLM_COPY_REGION = (300, 350, 700, 600)    # Vùng tìm ảnh copy NotebookLM mở rộng linh hoạt

# 4. Các cấu hình phụ và tìm kiếm
SEARCH_BOX_REGION = (328, 334, 247, 59) # Từ (328,334) đến (575,393)
SEARCH_BOX_FALLBACK = (410, 375)

SEARCH_BTN_X = 886
SEARCH_BTN_Y = 476

CAPTURE_BBOX = (7, 117, 1252, 1013) # Tọa độ vùng muốn chụp lại (Khung câu hỏi)

PENCIL1_REGION = (1009, 181, 92, 802) # Vùng bút 1
PENCIL2_REGION = (792, 232, 143, 48)  # Vùng bút 2
PENCIL2_FALLBACK = (893, 252)

# ==============================================================================
# HỆ THỐNG LỚP HỖ TRỢ THEO NGUYÊN LÝ SOLID
# ==============================================================================

class GUIHelper:
    """
    Lớp hỗ trợ toàn bộ các thao tác giao diện người dùng (PyAutoGUI).
    Tuân thủ nguyên tắc Single Responsibility (SRP): Chỉ chịu trách nhiệm về tương tác GUI.
    """
    FCS_GEM_LMS = FCS_GEM_LMS
    FCS_ON_NBLM = FCS_ON_NBLM
    FCS_ON_EDIT_LMS = FCS_ON_EDIT_LMS
    FCS_LMS_CANCEL = FCS_LMS_CANCEL
    FCS_ON_GEM = FCS_ON_GEM
    
    GEMINI_CHATBOX = GEMINI_CHATBOX
    GEMINI_SEND_BTN = GEMINI_SEND_BTN
    GEMINI_MICRO_REGION = GEMINI_MICRO_REGION
    GEMINI_SEND_PIXEL = GEMINI_SEND_PIXEL
    GEMINI_IDLE_COLOR = GEMINI_IDLE_COLOR
    
    NBLM_CHATBOX = NBLM_CHATBOX
    NBLM_SEND_BTN = NBLM_SEND_BTN
    NBLM_CHECK_PIXEL = NBLM_CHECK_PIXEL
    NBLM_PROCESSING_PIXEL = NBLM_PROCESSING_PIXEL
    NBLM_IDLE_COLOR = NBLM_IDLE_COLOR
    NBLM_INPUT_LOADED_COLOR = NBLM_INPUT_LOADED_COLOR
    NBLM_PROCESSING_COLOR = NBLM_PROCESSING_COLOR
    
    GEMINI_COPY_REGION = GEMINI_COPY_REGION
    GEMINI_COPY_FALLBACK = GEMINI_COPY_FALLBACK
    
    NBLM_COPY_REGION = NBLM_COPY_REGION

    @classmethod
    def focus(cls, coords):
        """Lấy focus siêu tốc tại tọa độ chỉ định."""
        log(f"Lấy focus tại tọa độ: {coords}", "GUI")
        pyautogui.click(coords[0], coords[1])
        time.sleep(0.05)

    @classmethod
    def focus_gem_lms(cls):
        cls.focus(cls.FCS_GEM_LMS)

    @classmethod
    def focus_on_nblm(cls):
        cls.focus(cls.FCS_ON_NBLM)

    @classmethod
    def focus_on_edit_lms(cls):
        cls.focus(cls.FCS_ON_EDIT_LMS)

    @classmethod
    def focus_lms_cancel(cls):
        cls.focus(cls.FCS_LMS_CANCEL)

    @classmethod
    def scroll_down_strongly(cls, seconds=3.0):
        """Lăn chuột xuống dưới cùng liên tục trong khoảng thời gian chỉ định."""
        log(f"Lăn chuột xuống dưới mạnh mẽ trong {seconds} giây...", "GUI")
        start_roll = time.time()
        while time.time() - start_roll < seconds:
            pyautogui.scroll(-5000)
            time.sleep(0.05)

    @classmethod
    def tab_swap(cls, direction="forward"):
        """Đảo tab trình duyệt bằng phím tắt chuẩn Windows API."""
        try:
            import ctypes
            VK_CONTROL = 0x11
            VK_SHIFT = 0x10
            VK_TAB = 0x09
            
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 2, 0)
            time.sleep(0.02)
            
            if direction == "forward":
                log("Chuyển tab kế tiếp (Ctrl + Tab)...", "GUI")
                ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 0, 0)
                time.sleep(0.05)
                ctypes.windll.user32.keybd_event(VK_TAB, 0, 0, 0)
                time.sleep(0.05)
                ctypes.windll.user32.keybd_event(VK_TAB, 0, 2, 0)
                time.sleep(0.05)
                ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 2, 0)
            else:
                log("Chuyển tab phía trước (Ctrl + Shift + Tab)...", "GUI")
                ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 0, 0)
                ctypes.windll.user32.keybd_event(VK_SHIFT, 0, 0, 0)
                time.sleep(0.05)
                ctypes.windll.user32.keybd_event(VK_TAB, 0, 0, 0)
                time.sleep(0.05)
                ctypes.windll.user32.keybd_event(VK_TAB, 0, 2, 0)
                time.sleep(0.05)
                ctypes.windll.user32.keybd_event(VK_SHIFT, 0, 2, 0)
                ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 2, 0)
            time.sleep(0.4)
        except Exception as e:
            if direction == "forward":
                pyautogui.hotkey('ctrl', 'tab')
            else:
                pyautogui.hotkey('ctrl', 'shift', 'tab')
            time.sleep(0.4)

    @classmethod
    def switch_to_tab(cls, tab_number):
        """Chuyển sang tab cụ thể bằng Ctrl + số (1-9) sử dụng Windows Native API."""
        log(f"Chuyển sang tab số {tab_number} (Ctrl + {tab_number})...", "GUI")
        try:
            import ctypes
            VK_CONTROL = 0x11
            vk_num = 0x30 + int(tab_number) # 0x31='1', 0x32='2', 0x33='3', 0x34='4', 0x35='5'
            
            # Giải phóng phím Ctrl trước phòng trường hợp bị dính phím
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 2, 0)
            time.sleep(0.02)
            
            # Gửi tín hiệu phần cứng: Giữ Ctrl -> Nhấn Số -> Thả Số -> Thả Ctrl
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 0, 0)
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(vk_num, 0, 0, 0)
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(vk_num, 0, 2, 0)
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 2, 0)
            time.sleep(0.1)
        except Exception as e:
            pyautogui.keyDown('ctrl')
            time.sleep(0.05)
            pyautogui.press(str(tab_number))
            time.sleep(0.05)
            pyautogui.keyUp('ctrl')
            time.sleep(0.1)

    @classmethod
    def check_nblm_done(cls, target_color=None):
        """Kiểm tra xem NotebookLM đã phản hồi xong chưa dựa vào màu pixel tại NBLM_CHECK_PIXEL (878, 945)."""
        color = target_color if target_color else cls.NBLM_IDLE_COLOR
        return pyautogui.pixelMatchesColor(cls.NBLM_CHECK_PIXEL[0], cls.NBLM_CHECK_PIXEL[1], color, tolerance=12)

    @classmethod
    def check_nblm_processing(cls):
        """Kiểm tra xem NotebookLM có đang ở trạng thái Processing không dựa vào NBLM_PROCESSING_PIXEL (888, 938) có màu (0,0,0)."""
        try:
            return pyautogui.pixelMatchesColor(cls.NBLM_PROCESSING_PIXEL[0], cls.NBLM_PROCESSING_PIXEL[1], cls.NBLM_PROCESSING_COLOR, tolerance=15)
        except Exception:
            return False

    @classmethod
    def locate_copy_button(cls, region=None, confidence=0.75):
        """Tìm nút Copy NotebookLM ưu tiên ảnh mới notebooklm_copy_new.png trước, sau đó fallback về notebooklm_copy.png."""
        search_region = region if region else cls.NBLM_COPY_REGION
        for img_name in ['images/notebooklm_copy_new.png', 'images/notebooklm_copy.png', 'notebooklm_copy_new.png', 'notebooklm_copy.png']:
            try:
                pos = pyautogui.locateCenterOnScreen(img_name, region=search_region, confidence=confidence)
                if pos:
                    return pos
            except Exception:
                pass
        return None

    GEMINI_OCR_PROMPT = "chuyển hình ảnh sau thành văn bản câu hỏi, xuất output nhanh nhất có thể"

    @classmethod
    def invoke_gemini_skill(cls, skill_name="ocr-question", prompt=None):
        """Gọi skill trên Gemini: gõ @ -> đợi 0.5s -> dán tên skill -> Enter (tag) -> dán prompt -> Enter (gửi)."""
        if prompt is None:
            prompt = cls.GEMINI_OCR_PROMPT
        log(f"Gọi skill '{skill_name}' trên Gemini...", "ACTION")
        pyautogui.write('@')
        time.sleep(0.5)
        ClipboardHelper.copy_text(skill_name)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.3)
        pyautogui.press('enter')  # Tag skill
        if STOP_FLAG:
            raise Exception("Đã bị người dùng huỷ thủ công!")
        original_sleep(0.25)
        if STOP_FLAG:
            raise Exception("Đã bị người dùng huỷ thủ công!")
        if prompt and prompt.strip():
            log("Dán câu prompt bổ sung sau khi đã tag skill...", "ACTION")
            ClipboardHelper.copy_text(prompt.strip())
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.3)
            if STOP_FLAG:
                raise Exception("Đã bị người dùng huỷ thủ công!")
        log(f"Đã tag skill '{skill_name}'. Nhấn Enter để chính thức gửi đi...", "ACTION")
        pyautogui.press('enter')  # Chính thức gửi đi
        log(f"Đã gửi ảnh kèm skill '{skill_name}' và prompt lên Gemini.", "OK")

    @classmethod
    def is_gemini_idle(cls, confidence=0.8):
        """Kiểm tra xem Gemini có đang ở trạng thái rảnh rỗi không dựa vào ảnh icon micro
        (images/gemini_micro.png) trong vùng GEMINI_MICRO_REGION: từ (1843, 434) đến (1904, 499)."""
        try:
            img_path = resolve_image_path('gemini_micro.png')
            res = original_locateOnScreen(img_path, region=cls.GEMINI_MICRO_REGION, confidence=confidence)
            if res is not None:
                return True
            res2 = original_locateOnScreen(img_path, region=cls.GEMINI_MICRO_REGION, confidence=0.7)
            return res2 is not None
        except Exception:
            return False

    @classmethod
    def paste_and_send_gemini_skill(cls, skill_name="ocr-question", image_load_wait=2.0, prompt=None):
        """Dán ảnh từ Clipboard vào ô chat Gemini, chờ ảnh tải rồi tag skill, dán prompt và nhấn gửi."""
        cls.focus(cls.GEMINI_CHATBOX)
        pyautogui.hotkey('ctrl', 'v')
        log(f"Chờ {image_load_wait:.1f}s cho ảnh load hoàn tất lên ô chat...", "STATUS")
        time.sleep(image_load_wait)
        cls.invoke_gemini_skill(skill_name, prompt=prompt)
        time.sleep(0.5)

    @classmethod
    def wait_gemini_send_active(cls, max_retries=20, retry_delay=0.5):
        """Kiểm tra và gửi lệnh Enter đến khi Gemini chuyển sang TRẠNG THÁI HOẠT ĐỘNG (Icon Micro biến mất)."""
        log(f"Kiểm tra trạng thái nhận lệnh của Gemini (quét icon micro trong vùng {cls.GEMINI_MICRO_REGION})...", "STATUS")
        for step in range(max_retries):
            if STOP_FLAG:
                raise Exception("Đã bị dừng bởi người dùng!")
            is_idle = cls.is_gemini_idle()
            log(f"[GEMINI SEND CHECK {step+1}/{max_retries}] Đang Rảnh Rỗi (Hiện Micro): {is_idle}", "STATUS")
            if not is_idle:
                log("✅ Phát hiện Gemini đã chuyển sang TRẠNG THÁI HOẠT ĐỘNG (Icon Micro đã biến mất)! Đã nhận lệnh gửi thành công.", "OK")
                return True
            
            log(f"Gemini chưa nhận lệnh (vẫn còn icon micro), thử bấm Enter lượt {step+1}/{max_retries}...", "ACTION")
            pyautogui.press('enter')
            time.sleep(retry_delay)
            
        log(f"⚠️ Gemini KHÔNG chuyển sang trạng thái hoạt động sau {int(max_retries * retry_delay)}s thử lại! Tiến hành mở đoạn chat mới (Ctrl+Shift+O) và chuyển câu này sang Lượt 2...", "WARN")
        cls.focus(cls.FCS_ON_GEM)
        time.sleep(0.2)
        cls.refresh_gemini_f5()
        raise Exception(f"Timeout Gemini không chuyển sang trạng thái hoạt động sau {int(max_retries * retry_delay)}s!")

    @classmethod
    def wait_gemini_done(cls, initial_delay=5.0, max_poll=120, poll_delay=0.5):
        """Đợi Gemini xử lý xong phản hồi (Icon Micro xuất hiện trở lại trong vùng GEMINI_MICRO_REGION)."""
        if initial_delay > 0:
            log(f"Chờ Gemini xử lý phản hồi (dừng {initial_delay:.1f}s ban đầu)...", "STATUS")
            time.sleep(initial_delay)
            
        log(f"Bắt đầu quy trình kiểm tra Gemini đã phản hồi xong chưa (Quét ảnh gemini_micro.png trong vùng {cls.GEMINI_MICRO_REGION})...", "STATUS")
        for poll_idx in range(max_poll):
            if STOP_FLAG:
                raise Exception("Đã bị dừng bởi người dùng!")
            if cls.is_gemini_idle():
                log(f"[GEMINI DONE CHECK {poll_idx+1}/{max_poll}] ✅ Phát hiện Gemini đã phản hồi xong thành công! (Icon Micro đã xuất hiện trở lại)", "OK")
                return True
            else:
                if (poll_idx + 1) % 5 == 0:
                    log(f"[GEMINI DONE CHECK {poll_idx+1}/{max_poll}] Gemini vẫn đang xử lý (chưa thấy icon micro)...", "STATUS")
            time.sleep(poll_delay)
            
        log(f"⚠️ Hết {int(max_poll * poll_delay)}s kiểm tra Done Check mà Gemini chưa phản hồi xong! Tiến hành mở đoạn chat mới (Ctrl+Shift+O) và chuyển câu này sang Lượt 2...", "WARN")
        cls.focus(cls.FCS_ON_GEM)
        time.sleep(0.2)
        cls.refresh_gemini_f5()
        raise Exception(f"Timeout Gemini phản hồi quá {int(max_poll * poll_delay)}s!")

    @classmethod
    def copy_gemini_output(cls):
        """Focus Gemini, cuộn xuống bằng phím End và click nút Copy."""
        log("Focus vào vùng Gemini (FCS_ON_GEM) để chuẩn bị copy...", "ACTION")
        cls.focus(cls.FCS_ON_GEM)
        time.sleep(0.1)
        
        log("Nhấn phím End lần 1...", "ACTION")
        pyautogui.press('end')
        time.sleep(1.0)
        
        log("Tìm nút Copy Gemini (Lần 1)...", "SEARCH")
        copy_pos = None
        for _ in range(25):
            try:
                copy_pos = pyautogui.locateCenterOnScreen('images/gemini_copy.png', region=cls.GEMINI_COPY_REGION, confidence=0.8)
                if copy_pos:
                    break
            except Exception:
                pass
            time.sleep(0.1)
        
        if not copy_pos:
            log("Không tìm thấy nút Copy lần 1. Nhấn phím End lần 2...", "WARN")
            pyautogui.press('end')
            time.sleep(1.0)
            
            log("Tìm nút Copy Gemini (Lần 2)...", "SEARCH")
            for _ in range(25):
                try:
                    copy_pos = pyautogui.locateCenterOnScreen('images/gemini_copy.png', region=cls.GEMINI_COPY_REGION, confidence=0.8)
                    if copy_pos:
                        break
                except Exception:
                    pass
                time.sleep(0.1)
        
        if copy_pos:
            pyautogui.click(copy_pos)
            log("Đã click nút Copy của Gemini.", "OK")
            time.sleep(0.5)
            cls.new_gemini_chat()
            return True
        else:
            raise Exception("Không tìm thấy nút Copy của Gemini sau 2 lần bấm End!")

    @classmethod
    def new_gemini_chat(cls, delay=0.5):
        """Đợi 0.5s sau khi copy rồi mở đoạn chat mới trên Gemini bằng phím tắt Ctrl + Shift + O."""
        if delay > 0:
            log(f"Đợi {delay}s sau khi copy trước khi mở chat mới...", "STATUS")
            time.sleep(delay)
        log("Mở đoạn chat mới trên Gemini (Ctrl + Shift + O)...", "ACTION")
        pyautogui.hotkey('ctrl', 'shift', 'o')
        time.sleep(0.3)

    @classmethod
    def refresh_gemini_f5(cls):
        """Mở đoạn chat mới trên Gemini (Ctrl + Shift + O) khi gặp sự cố/timeout."""
        log("Khôi phục Gemini bằng cách mở đoạn chat mới (Ctrl + Shift + O)...", "ACTION")
        cls.new_gemini_chat(delay=0.1)

    @classmethod
    def cancel_modal(cls):
        """Quy trình hủy/đóng modal soạn thảo LMS an toàn bằng phím ESC."""
        log("Bắt đầu quy trình đóng modal hủy bỏ (Cancel)...", "ACTION")
        try:
            pyautogui.press('esc')
            time.sleep(0.2)
            pyautogui.press('esc')
            log("Đã đóng modal hủy bỏ thành công bằng ESC.", "OK")
        except Exception as e:
            log(f"Lỗi khi đóng modal: {e}", "WARN")


class ClipboardHelper:
    """
    Lớp hỗ trợ thao tác với Windows Clipboard.
    SRP: Chỉ chịu trách nhiệm trao đổi dữ liệu qua Clipboard.
    """
    @staticmethod
    def copy_text(text):
        """Sao chép văn bản vào clipboard."""
        pyperclip.copy(text)

    @staticmethod
    def paste_text():
        """Lấy văn bản từ clipboard."""
        try:
            return pyperclip.paste()
        except:
            return ""

    @staticmethod
    def write_base64_image(img_base64):
        """Giải mã ảnh base64 và lưu vào clipboard dưới định dạng CF_DIB."""
        try:
            if not img_base64 or not isinstance(img_base64, str):
                log("Dữ liệu base64 ảnh rỗng hoặc không đúng định dạng.", "ERROR")
                return False
            if ',' in img_base64:
                img_base64 = img_base64.split(',')[1]
            img_base64 = img_base64.strip()
            if not img_base64:
                log("Nội dung chuỗi base64 sau khi bóc tách header bị rỗng.", "ERROR")
                return False
            img_data = base64.b64decode(img_base64)
            if len(img_data) == 0:
                log("Dữ liệu sau khi giải mã base64 có kích thước 0 byte.", "ERROR")
                return False
            img = Image.open(io.BytesIO(img_data))
            
            output = io.BytesIO()
            img.convert("RGB").save(output, "BMP")
            data_bmp = output.getvalue()[14:]
            
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data_bmp)
            win32clipboard.CloseClipboard()
            log("Đã lưu ảnh base64 giải mã vào Clipboard thành công.", "OK")
            return True
        except Exception as e:
            log(f"Lỗi khi ghi ảnh base64 vào Clipboard: {e}", "ERROR")
            return False


class LMSBroker:
    """
    Lớp giao tiếp trung gian với Tampermonkey Extension (LMS).
    SRP: Chỉ chịu trách nhiệm quản lý hàng đợi và bắt kết quả từ trình duyệt.
    """
    @staticmethod
    def search(question_id):
        log(f"Gửi lệnh tìm kiếm ID {question_id} cho Tampermonkey...", "LMS")
        session_id, evt = enqueue_lms_command('search', {'id': question_id})
        return wait_for_lms_result(session_id, timeout=30)

    @staticmethod
    def capture():
        log("Gửi lệnh chụp ảnh câu hỏi cho Tampermonkey...", "LMS")
        session_id, evt = enqueue_lms_command('capture')
        return wait_for_lms_result(session_id, timeout=30)

    @staticmethod
    def edit():
        log("Gửi lệnh mở Edit (2 bút chì) cho Tampermonkey...", "LMS")
        session_id, evt = enqueue_lms_command('edit')
        return wait_for_lms_result(session_id, timeout=30)

    @staticmethod
    def autofill(parsed_data):
        log("Gửi lệnh điền autofill siêu việt cho Tampermonkey...", "LMS")
        session_id, evt = enqueue_lms_command('autofill', parsed_data)
        return session_id

# ==========================================
# HỆ THỐNG LOG TẬP TRUNG
# ==========================================
_log_buffer = []
_log_lock = threading.Lock()
_log_counter = 0

# Hàng đợi lệnh LMS và event mapping để giao tiếp bất đồng bộ với Tampermonkey
lms_queues = {
    'findopen': [],
    'autofill': []
}
lms_event_map = {}
lms_lock = threading.Lock()

def enqueue_lms_command(action, payload=None):
    global lms_queues, lms_event_map
    session_id = int(time.time() * 1000)
    evt = threading.Event()
    
    # Lệnh search, capture, edit -> findopen; lệnh autofill -> autofill
    tool = 'autofill' if action == 'autofill' else 'findopen'
    
    with lms_lock:
        lms_event_map[session_id] = {
            'event': evt,
            'result': None
        }
        lms_queues[tool].append({
            'action': action,
            'session': session_id,
            'payload': payload
        })
    return session_id, evt

def wait_for_lms_result(session_id, timeout=30):
    global lms_event_map
    evt_data = None
    with lms_lock:
        evt_data = lms_event_map.get(session_id)
    if evt_data:
        success = evt_data['event'].wait(timeout=timeout)
        with lms_lock:
            res = lms_event_map.pop(session_id, None)
        if success and res:
            return res['result']
    return None

def log(msg, level="INFO"):
    """Hàm log tập trung. Xuất ra 2 nơi:
    1. Terminal (print) - plain text, không icon
    2. Frontend (qua endpoint /logs để index.html poll)
    """
    global _log_counter
    timestamp = time.strftime('%H:%M:%S')

    formatted = f"[{timestamp}] [{level}] {msg}"

    # 1. Terminal
    print(formatted)

    # 2. Buffer cho Frontend
    with _log_lock:
        _log_counter += 1
        _log_buffer.append({
            "id": _log_counter,
            "time": timestamp,
            "level": level,
            "msg": msg,
        })
        # Giữ tối đa 500 dòng log gần nhất cho frontend
        if len(_log_buffer) > 500:
            _log_buffer.pop(0)


# ==========================================
# CẤU HÌNH GHI LỊCH SỬ (HISTORY)
# ==========================================
HISTORY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'history')
GRADE_NUMBERS = (6, 7, 8, 9, 10, 11, 12)
_history_lock = threading.Lock()

def ensure_grade_history_dirs(base_dir=HISTORY_DIR):
    os.makedirs(base_dir, exist_ok=True)
    for g in GRADE_NUMBERS:
        os.makedirs(os.path.join(base_dir, f"Lớp {g}", "Done"), exist_ok=True)

def normalize_grade_folder(grade_value):
    if grade_value is None:
        return None
    m = re.search(r"\b(6|7|8|9|10|11|12)\b", str(grade_value))
    if not m:
        return None
    return f"Lớp {int(m.group(1))}"

ensure_grade_history_dirs(HISTORY_DIR)

# Biến toàn cục lưu đường dẫn file history và backup hiện tại
current_history_file = None
current_backup_dir = None
current_batch_start_time = 0
current_failed_items = []
id_stt_map = {}

def format_duration(seconds):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    parts = []
    if hours > 0:
        parts.append(f"{hours} giờ")
    if minutes > 0 or hours > 0:
        parts.append(f"{minutes} phút")
    parts.append(f"{secs} giây")
    return " ".join(parts)

history_finalized = False

def create_history_file(total_ids, custom_filename=None, is_reedit=False, grade=None):
    """Tạo file history mới trong history/Lớp x (nếu có grade) và tạo thư mục backup tương ứng (nếu không phải ReEdit)."""
    global current_history_file, current_backup_dir, current_batch_start_time, current_failed_items, id_stt_map, history_finalized
    with _history_lock:
        current_batch_start_time = time.time()
        current_failed_items = []
        id_stt_map = {}
        history_finalized = False

        if custom_filename and custom_filename.strip():
            filename = custom_filename.strip()
            if not filename.endswith('.txt'):
                filename += '.txt'
            filename = os.path.basename(filename)
        else:
            now = time.strftime('%d-%m-%Y_%Hh%Mm%Ss')
            filename = f"{now}.txt"

        grade_folder = normalize_grade_folder(grade)
        if grade_folder:
            target_dir = os.path.join(HISTORY_DIR, grade_folder)
            os.makedirs(os.path.join(target_dir, "Done"), exist_ok=True)
        else:
            target_dir = HISTORY_DIR
            os.makedirs(target_dir, exist_ok=True)

        filepath = os.path.join(target_dir, filename)
        current_history_file = filepath

        if not is_reedit:
            base_name = os.path.splitext(filename)[0]
            current_backup_dir = os.path.join(target_dir, f"{base_name}_backups")
            os.makedirs(current_backup_dir, exist_ok=True)
            log(f"Đã khởi tạo thư mục backup ảnh: {current_backup_dir}", "INFO")
        else:
            current_backup_dir = None
            log("Chế độ ReEdit: Không tạo thư mục backup mới.", "INFO")

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("=" * 30 + "\n")
            f.write(f"PHIẾU TỰ ĐỘNG - {time.strftime('%d/%m/%Y %H:%M:%S')}\n")
            if grade_folder:
                f.write(f"Khối lớp: {grade_folder}\n")
            f.write(f"Phiếu gồm {total_ids} ID\n")
            f.write("=" * 30 + "\n\n")

        log(f"Đã tạo file history: {filepath}", "INFO")
        return filepath

def _resolve_backup_folder(backup_folder):
    if not backup_folder or not backup_folder.strip():
        return None
    name = backup_folder.strip()
    names = [name] if name.endswith('_backups') else [name, f"{name}_backups"]
    search_roots = [HISTORY_DIR]
    for g in GRADE_NUMBERS:
        search_roots.append(os.path.join(HISTORY_DIR, f"Lớp {g}"))
        search_roots.append(os.path.join(HISTORY_DIR, f"Lớp {g}", "Done"))
    search_roots.append(os.path.join(HISTORY_DIR, "Done"))
    search_roots.append(os.path.join(HISTORY_DIR, "Chua_phan_loai"))
    for root in search_roots:
        for nm in names:
            p = os.path.join(root, nm)
            if os.path.isdir(p):
                return p
    return None

def _score_history_match(filepath, file_size=None, preview=""):
    score = 0
    try:
        if preview:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                head = f.read(max(400, len(preview) + 50)).replace('\r', '')
            norm_prev = preview.replace('\r', '')
            if head.startswith(norm_prev[:200]):
                score += 100
            elif norm_prev[:120] and norm_prev[:120] in head:
                score += 60
        if file_size is not None:
            actual_size = os.path.getsize(filepath)
            if actual_size == int(file_size):
                score += 40
            elif abs(actual_size - int(file_size)) <= 512:
                score += 15
    except Exception:
        pass
    return score

def move_history_file_to_done(filename, file_size=None, preview="", grade_hint=None):
    with _history_lock:
        ensure_grade_history_dirs(HISTORY_DIR)
        clean_name = os.path.basename(str(filename or "").strip())
        if not clean_name:
            return {"status": "error", "message": "Thiếu tên file history."}
        if not clean_name.lower().endswith('.txt'):
            clean_name += '.txt'

        hint_folder = normalize_grade_folder(grade_hint)
        active_dirs = []
        if hint_folder:
            active_dirs.append(os.path.join(HISTORY_DIR, hint_folder))
        for g in GRADE_NUMBERS:
            d = os.path.join(HISTORY_DIR, f"Lớp {g}")
            if d not in active_dirs:
                active_dirs.append(d)
        active_dirs.append(HISTORY_DIR)
        active_dirs.append(os.path.join(HISTORY_DIR, "Chua_phan_loai"))

        matches = []
        for d in active_dirs:
            cand = os.path.join(d, clean_name)
            if os.path.isfile(cand):
                matches.append(cand)

        if not matches:
            done_dirs = [os.path.join(HISTORY_DIR, f"Lớp {g}", "Done") for g in GRADE_NUMBERS]
            done_dirs.append(os.path.join(HISTORY_DIR, "Done"))
            for dd in done_dirs:
                cand = os.path.join(dd, clean_name)
                if os.path.isfile(cand):
                    rel_dir = os.path.relpath(dd, HISTORY_DIR).replace('\\', '/')
                    return {
                        "status": "already_done",
                        "message": f"File '{clean_name}' đã nằm sẵn trong {rel_dir}.",
                        "dest_dir": rel_dir,
                        "new_filename": clean_name
                    }
            return {
                "status": "error",
                "message": f"Không tìm thấy '{clean_name}' trong các thư mục history/Lớp 6..12 của Auto_Edit_Tool."
            }

        if len(matches) == 1:
            src_file = matches[0]
        else:
            matches.sort(key=lambda p: _score_history_match(p, file_size, preview), reverse=True)
            src_file = matches[0]

        src_dir = os.path.dirname(src_file)
        if os.path.abspath(src_dir) == os.path.abspath(HISTORY_DIR) and hint_folder:
            done_dir = os.path.join(HISTORY_DIR, hint_folder, "Done")
        else:
            done_dir = os.path.join(src_dir, "Done")
        os.makedirs(done_dir, exist_ok=True)

        stem, ext = os.path.splitext(clean_name)
        src_backup = os.path.join(src_dir, f"{stem}_backups")
        has_backup = os.path.isdir(src_backup)

        candidate_stem = stem
        suffix = 1
        while os.path.exists(os.path.join(done_dir, f"{candidate_stem}{ext}")) or (
            has_backup and os.path.exists(os.path.join(done_dir, f"{candidate_stem}_backups"))
        ):
            candidate_stem = f"{stem}{suffix}"
            suffix += 1

        new_filename = f"{candidate_stem}{ext}"
        dst_file = os.path.join(done_dir, new_filename)
        shutil.move(src_file, dst_file)

        moved_backup = False
        backup_dest_rel = ""
        if has_backup:
            dst_backup = os.path.join(done_dir, f"{candidate_stem}_backups")
            shutil.move(src_backup, dst_backup)
            moved_backup = True
            backup_dest_rel = os.path.relpath(dst_backup, HISTORY_DIR).replace('\\', '/')

        rel_src = os.path.relpath(src_file, HISTORY_DIR).replace('\\', '/')
        rel_dst = os.path.relpath(dst_file, HISTORY_DIR).replace('\\', '/')
        rel_done_dir = os.path.relpath(done_dir, HISTORY_DIR).replace('\\', '/')
        log(f"📦 Đã chuyển history sang Done: {rel_src} -> {rel_dst}" + (" (+ backup)" if moved_backup else ""), "OK")
        return {
            "status": "success",
            "source": rel_src,
            "dest": rel_dst,
            "dest_dir": rel_done_dir,
            "new_filename": new_filename,
            "renamed": candidate_stem != stem,
            "moved_backup": moved_backup,
            "backup_dest": backup_dest_rel
        }

def find_and_load_backup_image(backup_folder, question_id):
    """
    Tìm file ảnh trong thư mục history/<backup_folder>/ (hỗ trợ cả history/Lớp x/ và Done/) chứa question_id duy nhất.
    Đọc ảnh và nạp trực tiếp vào Windows Clipboard (CF_DIB).
    Trả về True nếu nạp thành công, False nếu không tìm thấy.
    """
    if not backup_folder or not question_id:
        return False
    try:
        folder_path = _resolve_backup_folder(backup_folder)
        if not folder_path:
            log(f"Thư mục backup nguồn không tồn tại: {backup_folder}", "WARN")
            return False
            
        matched_file = None
        for filename in os.listdir(folder_path):
            if filename.lower().endswith('.png') and question_id in filename:
                matched_file = os.path.join(folder_path, filename)
                break
                
        if not matched_file:
            log(f"Không tìm thấy ảnh backup nào chứa ID {question_id} trong {folder_path}", "WARN")
            return False
            
        img = Image.open(matched_file)
        output = io.BytesIO()
        img.convert("RGB").save(output, "BMP")
        data_bmp = output.getvalue()[14:]
        
        win32clipboard.OpenClipboard()
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data_bmp)
        win32clipboard.CloseClipboard()
        
        log(f"📸 [ReEdit] Đã nạp ảnh backup {os.path.basename(matched_file)} vào Clipboard!", "OK")
        return True
    except Exception as e:
        log(f"Lỗi nạp ảnh backup cho ID {question_id}: {e}", "ERROR")
        return False

def save_backup_image(stt, question_id, img_data):
    """
    Lưu ảnh chụp đề bài gốc bằng html2canvas hoặc ImageGrab vào thư mục backup hiện tại.
    Format tên file: <stt>_<question_id>.png (hoặc <question_id>.png nếu stt không có)
    Bọc trong try-except tuyệt đối để không bao giờ ảnh hưởng đến luồng chính.
    """
    global current_backup_dir, id_stt_map
    if not question_id:
        return
    try:
        if (stt is None or str(stt).strip() == "") and question_id in id_stt_map:
            stt = id_stt_map[question_id]
            
        target_dir = current_backup_dir
        if not target_dir:
            target_dir = os.path.join(HISTORY_DIR, "default_backups")
            os.makedirs(target_dir, exist_ok=True)

        stt_prefix = f"{stt}_" if stt is not None and str(stt).strip() != "" else ""
        filename = f"{stt_prefix}{question_id}.png"
        filepath = os.path.join(target_dir, filename)

        if isinstance(img_data, str):
            clean_b64 = img_data.split(',')[1] if ',' in img_data else img_data
            raw_bytes = base64.b64decode(clean_b64)
            img = Image.open(io.BytesIO(raw_bytes))
            img.save(filepath, "PNG")
        elif hasattr(img_data, 'save'):
            img_data.save(filepath, "PNG")

        log(f"📸 Đã lưu ảnh backup đề gốc: {filename}", "OK")
    except Exception as e:
        log(f"Không thể lưu ảnh backup cho ID {question_id}: {e}", "WARN")

def append_history_entry(stt, question_id, status, content):
    """Ghi kết quả 1 ID vào file history."""
    global current_history_file, current_failed_items
    if not current_history_file:
        return
        
    is_success = "thành công" in str(status).lower()
    clean_status = "Thành công" if is_success else "Thất bại"
    
    if is_success:
        current_failed_items = [item for item in current_failed_items if item.get('id') != question_id]
    else:
        if not any(item.get('id') == question_id for item in current_failed_items):
            current_failed_items.append({"stt": stt, "id": question_id, "status": status})
    
    with open(current_history_file, 'a', encoding='utf-8') as f:
        f.write(f"- STT: {stt}\n")
        f.write(f"- ID: {question_id}\n")
        f.write(f"- Trạng thái: {clean_status}\n")
        f.write(f"- Nội dung: {content}\n")
        f.write("\n")
        f.write("-" * 50 + "\n")
        f.write("\n")
    
    log(f"Đã ghi history: STT {stt} - {question_id} - {clean_status}", "INFO")

def finalize_history(success_count, total_count, unfinished_ids=None):
    """Ghi footer vào cuối file history."""
    global current_history_file, current_batch_start_time, current_failed_items, history_finalized
    if not current_history_file or history_finalized:
        return
    history_finalized = True
        
    end_time = time.time()
    total_time_seconds = end_time - current_batch_start_time if current_batch_start_time > 0 else 0
    duration_str = format_duration(total_time_seconds)
    
    final_unfinished = []
    if unfinished_ids and isinstance(unfinished_ids, list):
        final_unfinished = [str(x).strip() for x in unfinished_ids if str(x).strip()]
    elif current_failed_items:
        final_unfinished = [item['id'] for item in current_failed_items]
    
    with open(current_history_file, 'a', encoding='utf-8') as f:
        f.write("\n")
        f.write("=" * 30 + "\n")
        f.write(f"KẾT QUẢ: {success_count}/{total_count}\n")
        f.write(f"Tổng thời gian: {duration_str}\n")
        f.write(f"Hoàn thành lúc: {time.strftime('%d/%m/%Y %H:%M:%S')}\n")
        f.write("=" * 30 + "\n")
        f.write("DANH SÁCH CÁC CÂU CHƯA THÀNH CÔNG (ĐỂ BIÊN TẬP LẠI):\n")
        if not final_unfinished:
            f.write("Không có câu nào chưa thành công.\n")
        else:
            for uid in final_unfinished:
                f.write(f"{uid}\n")
        f.write("=" * 30 + "\n")
    
    log(f"Đã hoàn tất file history: {success_count}/{total_count}", "OK")

def send_gmail_notification(subject, body):
    """Gửi email thông báo tự động về GMAIL_USER đã cấu hình."""
    # Để sử dụng tính năng này, bạn cần:
    # 1. Bật 2FA trên tài khoản Google
    # 2. Tạo App Password tại: https://myaccount.google.com/apppasswords
    # 3. Điền thông tin bên dưới
    GMAIL_USER = "kazismini@gmail.com"  # Email Gmail của bạn (cũng là người nhận)
    GMAIL_APP_PASSWORD = "cevoacfzqofsftst"  # App Password
    
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        log(f"Chưa cấu hình Gmail! Bỏ qua gửi thông báo.", "WARN")
        return False
    
    try:
        msg = MIMEMultipart()
        msg['From'] = GMAIL_USER
        msg['To'] = GMAIL_USER  # Tự gửi cho chính mình
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        
        log(f"Đã gửi email thông báo tới {GMAIL_USER}", "OK")
        return True
    except Exception as e:
        log(f"Lỗi gửi email: {str(e)}", "ERROR")
        return False


# ==========================================
# CƠ CHẾ DỪNG KHẨN CẤP
# ==========================================
STOP_FLAG = False
original_sleep = time.sleep

def safe_sleep(seconds):
    global STOP_FLAG
    # Bắt buộc tối thiểu 0.3s theo yêu cầu
    seconds = max(0.3, seconds)
    loops = int(seconds * 10)
    remainder = seconds - (loops / 10.0)
    for _ in range(loops):
        if STOP_FLAG:
            raise Exception("Đã bị người dùng huỷ thủ công!")
        original_sleep(0.1)
    if remainder > 0:
        if STOP_FLAG:
            raise Exception("Đã bị người dùng huỷ thủ công!")
        original_sleep(remainder)

# ==========================================
# WRAPPER PYAUTOGUI ĐỂ TỰ ĐỘNG GHI LOG & TÌM ĐƯỜNG DẪN ANH THÔNG MINH
# ==========================================
IMAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'images')

def resolve_image_path(img):
    """
    Tự động xử lý đường dẫn ảnh thông minh:
    - Nếu img đã là đường dẫn tồn tại (tuyệt đối hoặc tương đối) -> giữ nguyên.
    - Nếu không tìm thấy, kiểm tra xem file có nằm trong thư mục images/ hay không -> trả về đường dẫn trong images/.
    """
    if not isinstance(img, str):
        return img
    if os.path.exists(img):
        return img
    img_name = os.path.basename(img)
    in_images = os.path.join(IMAGES_DIR, img_name)
    if os.path.exists(in_images):
        return in_images
    return img

original_locateCenterOnScreen = pyautogui.locateCenterOnScreen
original_locateOnScreen = pyautogui.locateOnScreen
original_click = pyautogui.click
original_doubleClick = pyautogui.doubleClick
original_press = pyautogui.press
original_hotkey = pyautogui.hotkey
original_moveTo = pyautogui.moveTo

def logged_locateCenterOnScreen(*args, **kwargs):
    if args:
        resolved_img = resolve_image_path(args[0])
        args = (resolved_img,) + args[1:]
    elif 'image' in kwargs:
        kwargs['image'] = resolve_image_path(kwargs['image'])
    img = args[0] if len(args) > 0 else kwargs.get('image', 'unknown')
    conf = kwargs.get('confidence', 'default')
    log(f"Đang quét tìm TÂM ảnh: {img} (confidence={conf})...", "SEARCH")
    res = original_locateCenterOnScreen(*args, **kwargs)
    if res:
        log(f"=> TÌM THẤY {img} tại tọa độ {res}", "SEARCH")
    else:
        log(f"=> KHÔNG THẤY {img}", "WARN")
    return res

def logged_locateOnScreen(*args, **kwargs):
    if args:
        resolved_img = resolve_image_path(args[0])
        args = (resolved_img,) + args[1:]
    elif 'image' in kwargs:
        kwargs['image'] = resolve_image_path(kwargs['image'])
    img = args[0] if len(args) > 0 else kwargs.get('image', 'unknown')
    conf = kwargs.get('confidence', 'default')
    log(f"Đang quét tìm VÙNG ảnh: {img} (confidence={conf})...", "SEARCH")
    res = original_locateOnScreen(*args, **kwargs)
    if res:
        log(f"=> TÌM THẤY {img} tại box {res}", "SEARCH")
    else:
        log(f"=> KHÔNG THẤY {img}", "WARN")
    return res

def logged_click(*args, **kwargs):
    log(f"CLICK CHUỘT vào: args={args}, kwargs={kwargs}", "ACTION")
    return original_click(*args, **kwargs)

def logged_doubleClick(*args, **kwargs):
    log(f"DOUBLE CLICK vào: args={args}, kwargs={kwargs}", "ACTION")
    return original_doubleClick(*args, **kwargs)

def logged_press(*args, **kwargs):
    log(f"⌨️ NHẤN PHÍM: {args}", "ACTION")
    return original_press(*args, **kwargs)

def logged_hotkey(*args, **kwargs):
    log(f"⌨️ NHẤN TỔ HỢP PHÍM: {args}", "ACTION")
    return original_hotkey(*args, **kwargs)

def logged_moveTo(*args, **kwargs):
    log(f"DI CHUYỂN CHUỘT tới: args={args}, kwargs={kwargs}", "ACTION")
    return original_moveTo(*args, **kwargs)

pyautogui.locateCenterOnScreen = logged_locateCenterOnScreen
pyautogui.locateOnScreen = logged_locateOnScreen
pyautogui.click = logged_click
pyautogui.doubleClick = logged_doubleClick
pyautogui.press = logged_press
pyautogui.hotkey = logged_hotkey
pyautogui.moveTo = logged_moveTo

time.sleep = safe_sleep

# CẤU HÌNH TỌA ĐỘ CHUỘT đã được di chuyển lên đầu file (trước class GUIHelper) để đảm bảo đồng bộ hệ thống.

# ==========================================

CURRENT_TAB = 'LMS'

def fallback_cancel_routine():
    global CURRENT_TAB
    log("QUY TRÌNH PHỤC HỒI: QUAY VỀ TAB LMS...", "ACTION")
    try:
        GUIHelper.switch_to_tab(2)
        CURRENT_TAB = 'LMS'
        log("Đã chuyển về tab LMS sẵn sàng cho câu tiếp theo!", "OK")
    except Exception as e:
        log(f"Lỗi khi chuyển về tab LMS: {e}", "ERROR")

# ==========================================
# BỘ BIÊN DỊCH TIKZ / LATEX SANG ẢNH PNG
# ==========================================
_tikz_cache = {}
_tikz_cache_lock = threading.Lock()
MAX_TIKZ_CACHE = 200

def _strip_latex_fences(raw_code):
    if not raw_code:
        return ''
    text = raw_code.replace('\r\n', '\n').replace('\r', '\n').strip()
    m = re.match(r'^```(?:latex|tex|tikz)?\s*\n([\s\S]*?)\n?```\s*$', text, re.IGNORECASE)
    if m:
        text = m.group(1).strip()
    return text

def prepare_tikz_document(raw_code):
    code = _strip_latex_fences(raw_code)
    if not code:
        raise ValueError("Mã LaTeX/TikZ trống.")

    if re.search(r'\\documentclass\b', code):
        is_xe = bool(re.search(r'\\usepackage(?:\[[^\]]*\])?\{fontspec\}|\\(?:setmainfont|setsansfont|setmonofont|usepackage(?:\[[^\]]*\])?\{xeCJK\})\b', code))
        compiler = 'xelatex' if is_xe else 'pdflatex'
        is_standalone = bool(re.search(r'\\documentclass(?:\[[^\]]*\])?\{standalone\}', code))
        if not is_standalone and '\\pagestyle' not in code and '\\begin{document}' in code:
            code = code.replace('\\begin{document}', '\\pagestyle{empty}\n\\begin{document}', 1)
        if re.search(r'\\usepackage(?:\[[^\]]*\])?\{babel\}', code) and 'tikz' in code and 'usetikzlibrary{babel}' not in code:
            if '\\begin{document}' in code:
                code = code.replace('\\begin{document}', '\\usetikzlibrary{babel}\n\\begin{document}', 1)
        return code, compiler

    user_preamble_lines = []
    body = code
    doc_match = re.search(r'([\s\S]*?)\\begin\{document\}([\s\S]*?)\\end\{document\}', code)
    if doc_match:
        preamble_part = doc_match.group(1)
        body = doc_match.group(2).strip()
        user_preamble_lines = [ln.strip() for ln in preamble_part.split('\n') if ln.strip()]
    else:
        lines = code.split('\n')
        body_start = 0
        preamble_cmd_re = re.compile(r'^\s*(?:\\usepackage|\\usetikzlibrary|\\pgfplotsset|\\tikzset|\\definecolor|\\tkzSetUp|\\pgfdeclarelayer|\\pgfsetlayers|%|$)')
        for idx, ln in enumerate(lines):
            if preamble_cmd_re.match(ln):
                if ln.strip() and not ln.strip().startswith('%'):
                    user_preamble_lines.append(ln.strip())
                body_start = idx + 1
            else:
                break
        if user_preamble_lines and body_start < len(lines):
            body = '\n'.join(lines[body_start:]).strip()

    base_pkgs = {'inputenc', 'fontenc', 'tikz', 'pgfplots', 'tkz-tab', 'tkz-euclide', 'amsmath', 'amssymb', 'amsfonts', 'xcolor'}
    filtered_preamble = []
    has_babel = False
    for ln in user_preamble_lines:
        pkg_m = re.match(r'^\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}', ln)
        if pkg_m:
            pkgs = [p.strip() for p in pkg_m.group(1).split(',') if p.strip()]
            remaining = [p for p in pkgs if p not in base_pkgs]
            if 'babel' in pkgs:
                has_babel = True
            if not remaining:
                continue
            if len(remaining) != len(pkgs):
                opt_m = re.match(r'^\\usepackage(\[[^\]]*\])?', ln)
                opt = opt_m.group(1) if opt_m and opt_m.group(1) else ''
                ln = f"\\usepackage{opt}{{{','.join(remaining)}}}"
        filtered_preamble.append(ln)

    if has_babel:
        filtered_preamble.append('\\usetikzlibrary{babel}')

    body_no_comments = re.sub(r'(?<!\\)%.*', '', body)
    outside_tikz = re.sub(r'\\begin\{tikzpicture\}[\s\S]*?\\end\{tikzpicture\}', '', body_no_comments).strip()
    has_tikzpicture = bool(re.search(r'\\begin\{tikzpicture\}', body))
    doc_opts = 'tikz,border=6pt' if (has_tikzpicture and not outside_tikz) else 'border=6pt'

    extra_preamble = ('\n'.join(filtered_preamble) + '\n') if filtered_preamble else ''
    full_tex = (
        f"\\documentclass[{doc_opts}]{{standalone}}\n"
        "\\usepackage[utf8]{inputenc}\n"
        "\\usepackage[T5]{fontenc}\n"
        "\\usepackage{amsmath,amssymb,amsfonts}\n"
        "\\usepackage{tikz,pgfplots,tkz-tab,tkz-euclide}\n"
        "\\pgfplotsset{compat=1.18}\n"
        "\\usetikzlibrary{arrows,arrows.meta,calc,angles,quotes,intersections,patterns,patterns.meta,positioning,decorations.markings,decorations.pathreplacing,shapes,shapes.geometric,3d}\n"
        f"{extra_preamble}"
        "\\begin{document}\n"
        f"{body}\n"
        "\\end{document}\n"
    )
    return full_tex, 'pdflatex'

def pdf_bytes_to_png_data_url(pdf_bytes, dpi=220, padding=10):
    doc = fitz.open(stream=pdf_bytes, filetype='pdf')
    try:
        cropped_pages = []
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            bg = Image.new("RGB", im.size, (255, 255, 255))
            diff = ImageChops.difference(im, bg)
            bbox = diff.getbbox()
            if bbox:
                cropped_pages.append(im.crop(bbox))

        if not cropped_pages:
            return None

        if len(cropped_pages) == 1:
            fg = cropped_pages[0]
            out_w = fg.width + padding * 2
            out_h = fg.height + padding * 2
            canvas = Image.new("RGB", (out_w, out_h), (255, 255, 255))
            canvas.paste(fg, (padding, padding))
        else:
            gap = 14
            max_w = max(p.width for p in cropped_pages)
            total_h = sum(p.height for p in cropped_pages) + gap * (len(cropped_pages) - 1)
            out_w = max_w + padding * 2
            out_h = total_h + padding * 2
            canvas = Image.new("RGB", (out_w, out_h), (255, 255, 255))
            y = padding
            for p in cropped_pages:
                x = padding + (max_w - p.width) // 2
                canvas.paste(p, (x, y))
                y += p.height + gap

        buf = io.BytesIO()
        canvas.save(buf, format='PNG', optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode('ascii')
        return f"data:image/png;base64,{b64}", canvas.width, canvas.height
    finally:
        doc.close()

def _extract_latex_error(log_text):
    if not log_text:
        return "Lỗi biên dịch LaTeX không xác định."
    lines = log_text.splitlines()
    err_lines = []
    for i, ln in enumerate(lines):
        if ln.startswith('! '):
            err_lines.append(ln)
            for j in range(i + 1, min(i + 4, len(lines))):
                if lines[j].strip():
                    err_lines.append(lines[j])
            if len(err_lines) >= 6:
                break
    if err_lines:
        return '\n'.join(err_lines)
    tail = '\n'.join(lines[-10:]).strip()
    return tail or "Biên dịch LaTeX thất bại."

def compile_tikz_to_png_base64(raw_code, dpi=220):
    clean_code = _strip_latex_fences(raw_code)
    if not clean_code:
        return {"status": "error", "message": "Mã LaTeX/TikZ trống."}

    cache_key = hashlib.sha256(f"{dpi}:{clean_code}".encode('utf-8')).hexdigest()
    with _tikz_cache_lock:
        if cache_key in _tikz_cache:
            return dict(_tikz_cache[cache_key])

    full_tex, compiler = prepare_tikz_document(clean_code)
    last_error = None

    try:
        r = requests.post(
            'https://latex.ytotech.com/builds/sync',
            json={'compiler': compiler, 'resources': [{'main': True, 'content': full_tex}]},
            timeout=25
        )
        if r.status_code in (200, 201) and r.content.startswith(b'%PDF'):
            rendered = pdf_bytes_to_png_data_url(r.content, dpi=dpi)
            if rendered:
                data_url, w, h = rendered
                res = {"status": "success", "image": data_url, "width": w, "height": h, "engine": "ytotech"}
                with _tikz_cache_lock:
                    if len(_tikz_cache) >= MAX_TIKZ_CACHE:
                        _tikz_cache.pop(next(iter(_tikz_cache)))
                    _tikz_cache[cache_key] = dict(res)
                return res
            else:
                last_error = "PDF trả về từ ytotech bị trắng (có thể lỗi cú pháp LaTeX)."
        else:
            last_error = f"ytotech HTTP {r.status_code}: {r.text[:300]}"
    except Exception as e:
        last_error = f"Lỗi kết nối ytotech: {e}"

    try:
        r2 = requests.post(
            'https://texlive.net/cgi-bin/latexcgi',
            files={
                'filecontents[]': ('document.tex', full_tex),
                'filename[]': (None, 'document.tex'),
                'engine': (None, compiler),
                'return': (None, 'pdf')
            },
            timeout=30
        )
        ct = (r2.headers.get('content-type') or '').lower()
        if r2.status_code == 200 and ('pdf' in ct or r2.content.startswith(b'%PDF')):
            rendered = pdf_bytes_to_png_data_url(r2.content, dpi=dpi)
            if rendered:
                data_url, w, h = rendered
                res = {"status": "success", "image": data_url, "width": w, "height": h, "engine": "texlive.net"}
                with _tikz_cache_lock:
                    if len(_tikz_cache) >= MAX_TIKZ_CACHE:
                        _tikz_cache.pop(next(iter(_tikz_cache)))
                    _tikz_cache[cache_key] = dict(res)
                return res
            last_error = "PDF trả về từ texlive.net bị rỗng."
        else:
            last_error = _extract_latex_error(r2.text)
    except Exception as e:
        if not last_error:
            last_error = f"Lỗi kết nối texlive.net: {e}"

    return {"status": "error", "message": last_error or "Không thể biên dịch mã LaTeX/TikZ."}

class CaptureHandler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'X-Requested-With, Content-type')
        self.end_headers()

    def do_POST(self):
        global STOP_FLAG, CURRENT_TAB
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        query_params = parse_qs(parsed_url.query)

        if path == '/stop':
            STOP_FLAG = True
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"status": "success", "message": "Đã ra lệnh dừng quy trình."}).encode('utf-8'))
            return
        if path == '/lms/poll':
            tool = query_params.get('tool', ['findopen'])[0]
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            cmd = None
            with lms_lock:
                queue = lms_queues.get(tool, [])
                if len(queue) > 0:
                    cmd = queue.pop(0)
            
            self.wfile.write(json.dumps({"command": cmd} if cmd else {}).encode('utf-8'))
            return
            
        if path == '/lms/done':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            try:
                res_data = json.loads(post_data.decode('utf-8'))
                session_id = res_data.get('session')
                
                # NẾU CÓ ẢNH HỢP LỆ, GHI THẲNG VÀO CLIPBOARD ĐỂ HỖ TRỢ PHÍM TẮT TEST THỦ CÔNG
                if 'image' in res_data and res_data['image']:
                    if ClipboardHelper.write_base64_image(res_data['image']):
                        log("Đã lưu ảnh chụp thử nghiệm của Trình duyệt vào Clipboard.", "OK")
                
                with lms_lock:
                    if session_id in lms_event_map:
                        lms_event_map[session_id]['result'] = res_data
                        lms_event_map[session_id]['event'].set()
            except Exception as e:
                log(f"Lỗi done lms: {e}", "ERROR")
                
            self.wfile.write(json.dumps({"status": "success"}).encode('utf-8'))
            return

        if path == '/lms/dom-dump':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            try:
                res_data = json.loads(post_data.decode('utf-8'))
                dump_text = res_data.get('dump', '')
                if dump_text:
                    dump_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dom_dump.txt')
                    with open(dump_path, 'w', encoding='utf-8') as f:
                        f.write(dump_text)
                    log(f"Đã lưu DOM dump vào: {dump_path}", "OK")
            except Exception as e:
                log(f"Lỗi lưu DOM dump: {e}", "ERROR")
                
            self.wfile.write(json.dumps({"status": "success"}).encode('utf-8'))
            return

        if path == '/search_id':
            STOP_FLAG = False
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode('utf-8'))
                question_id = data.get('id', '')
                stt = data.get('stt', None)
                is_reedit = data.get('is_reedit', False)
                backup_folder = data.get('backup_folder', '')
                default_prompt = data.get('default_prompt', '') or data.get('nblm_default_prompt', '')
                if question_id and stt:
                    id_stt_map[question_id] = stt
            except:
                question_id = ''
                stt = None
                is_reedit = False
                backup_folder = ''
                default_prompt = ''
            
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            if not question_id:
                self.wfile.write(json.dumps({"status": "error", "message": "Thiếu ID câu hỏi"}).encode('utf-8'))
                return
            
            try:
                img_loaded_from_backup = False
                if is_reedit:
                    log(f"=== [ReEdit Mode] BẮT ĐẦU NẠP ẢNH BACKUP ID: {question_id} ===", "STATUS")
                    img_loaded_from_backup = find_and_load_backup_image(backup_folder, question_id)

                if is_reedit and img_loaded_from_backup:
                    log("Gửi lệnh mở Edit (2 bút chì) cho Tampermonkey...", "STATUS")
                    session_id_edit, evt_edit = enqueue_lms_command('edit')
                else:
                    if is_reedit:
                        log(f"⚠️ Không tìm thấy ảnh backup cho ID {question_id} trong '{backup_folder}'. Tự động chuyển sang Tìm kiếm ID và Chụp ảnh trực tiếp trên LMS...", "WARN")
                    else:
                        log(f"=== BẮT ĐẦU XỬ LÝ ID: {question_id} ===", "STATUS")
                    
                    # 1. Gọi Tampermonkey qua DOM để tìm kiếm ID (Không scroll, click thẳng input)
                    log(f"Tìm kiếm ID {question_id} trên LMS...", "STATUS")
                    res_search = LMSBroker.search(question_id)
                    if not res_search or res_search.get('error'):
                        err = res_search.get('error') if res_search else "Timeout tìm kiếm ID"
                        raise Exception(f"Lỗi tìm kiếm ID: {err}")
                    log("Đã tìm thấy câu hỏi trên LMS.", "OK")
                    
                    # 2. Gọi Tampermonkey qua DOM để chụp ảnh câu hỏi dạng base64
                    log("Đang chụp ảnh câu hỏi bằng Tampermonkey...", "STATUS")
                    res_capture = LMSBroker.capture()
                    if not res_capture or res_capture.get('error') or 'image' not in res_capture:
                        err = res_capture.get('error') if res_capture else "Timeout chụp ảnh"
                        raise Exception(f"Lỗi chụp ảnh: {err}")
                    
                    img_b64 = res_capture['image']
                    if not ClipboardHelper.write_base64_image(img_b64):
                        raise Exception("Không thể lưu ảnh chụp vào Clipboard!")
                    
                    # Lưu ảnh backup đề bài gốc (<stt>_<question_id>.png)
                    save_backup_image(stt, question_id, img_b64)
                    
                    # 3. Gọi Tampermonkey qua DOM để mở chế độ sửa (Click 2 lần cây bút)
                    # Bắt đầu bất đồng bộ, Python không chờ mà tiến hành dán Gemini ngay
                    log("Gửi lệnh mở Edit (2 bút chì) cho Tampermonkey...", "STATUS")
                    session_id_edit, evt_edit = enqueue_lms_command('edit')

                # 4. Tranh thủ thời gian đợi LMS load -> Đi qua Gemini dán ảnh, gửi và nhận kết quả
                log("Tranh thủ chuyển sang dán ảnh vào Gemini...", "STATUS")
                GUIHelper.paste_and_send_gemini_skill("ocr-question")
                GUIHelper.wait_gemini_send_active()
                GUIHelper.wait_gemini_done()
                GUIHelper.copy_gemini_output()
                msg_extra = "Đã gửi Gemini | Đã Copy kết quả Gemini." 

                # --- ĐÃ CÓ ĐỀ BÀI TỪ GEMINI TRONG CLIPBOARD ---
                # Focus lại cửa sổ LMS và cuộn lên đầu để đảm bảo giao diện hiển thị đúng vị trí
                log("Focus lại cửa sổ LMS (FCS_GEM_LMS) và cuộn trang lên đầu...", "ACTION")
                GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                time.sleep(0.2)
                pyautogui.scroll(1000)  # Cuộn chuột lên trên cùng (1000 pixels)
                time.sleep(0.5)

                # 6. Bây giờ kiểm tra kết quả mở modal soạn thảo (Edit) trên LMS
                log("Chờ Tampermonkey mở hoàn tất modal soạn thảo (Pencil 2)...", "STATUS")
                lms_edit_failed = False
                lms_edit_err_msg = ""
                res_edit = wait_for_lms_result(session_id_edit, timeout=15)
                
                if not res_edit or res_edit.get('error'):
                    lms_edit_err_msg = res_edit.get('error') if res_edit else "Timeout mở modal soạn thảo"
                    log(f"Lỗi mở modal Edit (LMS) từ Tampermonkey: {lms_edit_err_msg}", "WARN")
                    
                    # CỨU HỘ KHẨN CẤP: Quét ảnh newpencil.png + fallback tọa độ (906, 256)
                    log("Tampermonkey không click được. Bắt đầu cứu hộ bằng mắt thần...", "ACTION")
                    
                    # Focus lại cửa sổ LMS và cuộn lên đầu trang
                    GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                    time.sleep(0.2)
                    pyautogui.scroll(1000)  # Cuộn chuột lên trên cùng (1000 pixels)
                    time.sleep(0.5)
                    
                    # Quét ảnh newpencil.png trong vùng mở rộng ±200px từ tọa độ gốc (906, 256)
                    rescue_x, rescue_y = 906, 256
                    scan_region = (
                        max(0, rescue_x - 200),   # left
                        max(0, rescue_y - 200),   # top
                        400,                       # width (200 trái + 200 phải)
                        400                        # height (200 trên + 200 dưới)
                    )
                    log(f"Quét newpencil.png trong vùng {scan_region}...", "SEARCH")
                    pencil_pos = None
                    for _ in range(10):  # Thử quét tối đa 1s (10 * 100ms)
                        try:
                            pencil_pos = pyautogui.locateCenterOnScreen('images/newpencil.png', region=scan_region, confidence=0.75)
                            if pencil_pos:
                                break
                        except Exception:
                            pass
                        time.sleep(0.1)
                    
                    if pencil_pos:
                        log(f"Mắt thần phát hiện newpencil tại ({pencil_pos.x}, {pencil_pos.y}). Click!", "OK")
                        pyautogui.click(pencil_pos.x, pencil_pos.y)
                    else:
                        log(f"Không quét thấy newpencil.png. Fallback click tọa độ cứu hộ ({rescue_x}, {rescue_y})...", "WARN")
                        pyautogui.click(rescue_x, rescue_y)
                    
                    time.sleep(2.0) # Chờ 2s để modal/form mở ra
                    
                    # Gửi lệnh Tampermonkey kiểm tra xem form đã được mở chưa
                    log("Yêu cầu Tampermonkey xác nhận trạng thái Form soạn thảo...", "STATUS")
                    session_id_check, evt_check = enqueue_lms_command('check_form')
                    res_check = wait_for_lms_result(session_id_check, timeout=5)
                    
                    if res_check and not res_check.get('error'):
                        log("Cứu hộ bằng click tọa độ (906, 256) THÀNH CÔNG! Trình soạn thảo đã mở.", "OK")
                        msg_extra = "Đã click cứu hộ (906,256) | " + msg_extra
                    else:
                        lms_edit_failed = True
                        lms_edit_err_msg = "Không thể mở form soạn thảo kể cả khi click cứu hộ tọa độ (906, 256)"
                        log(lms_edit_err_msg + ". Sẽ tiến hành chạy NotebookLM cứu hộ!", "ERROR")
                else:
                    log("Tampermonkey đã mở modal soạn thảo thành công.", "OK")
                    msg_extra = "Đã tìm & mở Edit (DOM) | " + msg_extra

                # 7. Chuyển sang NotebookLM để dán gửi
                log("Focus lại cửa sổ chứa LMS & NBLM (Fcs_Gem_LMS)...", "ACTION")
                GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                
                log("Chuyển sang tab NotebookLM (Ctrl + Tab)...", "ACTION")
                GUIHelper.tab_swap(direction="forward")
                CURRENT_TAB = 'NBLM'
                
                # Đợi 1.0 giây để render tab NotebookLM và lấy màu pixel rảnh rỗi động tại (850, 945)
                time.sleep(1.0)
                try:
                    nblm_idle_color = pyautogui.pixel(GUIHelper.NBLM_CHECK_PIXEL[0], GUIHelper.NBLM_CHECK_PIXEL[1])
                    log(f"Đã lưu màu rảnh rỗi động của NotebookLM tại {GUIHelper.NBLM_CHECK_PIXEL}: {nblm_idle_color}", "OK")
                except Exception as e:
                    nblm_idle_color = GUIHelper.NBLM_IDLE_COLOR
                    log(f"Không thể đọc màu rảnh rỗi động của NotebookLM: {e}. Sử dụng mặc định {GUIHelper.NBLM_IDLE_COLOR}", "WARN")
                
                # Click vào ô chat NotebookLM và dán gửi
                if default_prompt and default_prompt.strip():
                    try:
                        gemini_output = ClipboardHelper.paste_text()
                        if gemini_output and not gemini_output.startswith(default_prompt.strip()):
                            combined_input = f"{default_prompt.strip()}\n\n{gemini_output.strip()}"
                            ClipboardHelper.copy_text(combined_input)
                            log("Đã ghép Prompt mặc định NBLM vào trước kết quả Gemini trong Clipboard.", "OK")
                    except Exception as ex_p:
                        log(f"Lỗi ghép Prompt mặc định NBLM: {ex_p}", "WARN")

                pyautogui.click(GUIHelper.NBLM_CHATBOX[0], GUIHelper.NBLM_CHATBOX[1])
                time.sleep(0.3)
                pyautogui.hotkey('ctrl', 'v')
                time.sleep(0.3)
                pyautogui.press('enter')
                log("Đã dán và gửi nội dung vào NotebookLM.", "OK")
                msg_extra += " | Đã gửi NBLM."
 
                # Sau khi gửi xong, lập tức lấy focus tại FCS_ON_NBLM
                log("Lập tức focus NotebookLM (FCS_ON_NBLM)...", "ACTION")
                GUIHelper.focus(GUIHelper.FCS_ON_NBLM)
 
                # Sau đó đợi cứng 5s rồi mới bắt đầu quy trình đảo tab
                log("Đợi cứng 5s sau khi gửi NotebookLM...", "STATUS")
                time.sleep(5.0)
                
                nblm_done = False
                nblm_copied = False
                # Vòng lặp tối đa 10 chu kỳ đảo tab (Không lấy focus gì nữa trong suốt quá trình này)
                for cycle in range(10):
                    if STOP_FLAG:
                        raise Exception("Bị dừng bởi người dùng!")
                    
                    log(f"Kiểm tra trạng thái NotebookLM (Chu kỳ {cycle + 1}/10)...", "STATUS")
                    # Ở lại NBLM tối đa 60s để theo dõi pixel nút send
                    # Cần khớp màu liên tục trong ít nhất 4 chu kỳ (2 giây) để đảm bảo ổn định thực sự
                    stable_matches = 0
                    for _ in range(120): # 120 * 0.5s = 60s
                        if STOP_FLAG:
                            raise Exception("Bị dừng bởi người dùng!")
                        
                        is_proc = GUIHelper.check_nblm_processing()
                        if not is_proc:
                            stable_matches += 1
                            if stable_matches >= 3:
                                nblm_done = True
                                log("Màu nút Send của NotebookLM đã hết trạng thái Processing (Đã phản hồi xong)!", "OK")
                                break
                        else:
                            stable_matches = 0
                        time.sleep(0.5)
                    
                    if nblm_done:
                        # Thử lấy Output của NotebookLM ngay trong vòng lặp để tránh false positive
                        log("Focus NotebookLM (FCS_ON_NBLM) trước khi nhấn End...", "ACTION")
                        GUIHelper.focus(GUIHelper.FCS_ON_NBLM)
                        time.sleep(0.2)
 
                        # Bấm phím End lần 1
                        log("Nhấn phím End lần 1...", "ACTION")
                        pyautogui.press('end')
                        time.sleep(1.0) # Đợi đúng 1.0s
                        
                        # Tìm nút Copy NBLM lần 1
                        log("Tìm nút Copy NotebookLM (Lần 1)...", "SEARCH")
                        nblm_copy_pos = None
                        for _ in range(30):
                            nblm_copy_pos = GUIHelper.locate_copy_button()
                            if nblm_copy_pos:
                                break
                            time.sleep(0.1)
                        
                        if not nblm_copy_pos:
                            log("Không tìm thấy nút Copy NBLM lần 1. Nhấn phím End lần 2...", "WARN")
                            pyautogui.press('end')
                            time.sleep(1.0) # Đợi tiếp 1.0s
                            
                            log("Tìm nút Copy NotebookLM (Lần 2)...", "SEARCH")
                            for _ in range(30):
                                nblm_copy_pos = GUIHelper.locate_copy_button()
                                if nblm_copy_pos:
                                    break
                                time.sleep(0.1)
                        
                        if nblm_copy_pos:
                            pyautogui.click(nblm_copy_pos)
                            log("Đã click Copy từ NotebookLM.", "OK")
                            msg_extra += " | Đã Copy từ NBLM."
                            nblm_copied = True
                            time.sleep(0.5)
                            
                            # Chuyển tab về LMS ngay lập tức
                            log("Quay lại tab LMS ngay sau khi copy (Ctrl + Shift + Tab)...", "ACTION")
                            GUIHelper.tab_swap(direction="backward")
                            CURRENT_TAB = 'LMS'
                            time.sleep(0.5)
                            break
                        else:
                            log("Nút Send báo Idle nhưng không tìm thấy nút Copy (có thể đang hiển thị dở dang). Tiếp tục chờ...", "WARN")
                            nblm_done = False # Reset để tiếp tục chờ ở chu kỳ kế tiếp hoặc đảo tab
                    
                    # Nếu hết 60s chưa xong hoặc không tìm thấy nút Copy, đảo sang tab LMS 3s chống timeout
                    log("Chưa hoàn tất hoặc không tìm thấy nút Copy, đảo sang tab LMS 3s chống timeout...", "STATUS")
                    GUIHelper.tab_swap(direction="backward")
                    CURRENT_TAB = 'LMS'
                    
                    for _ in range(3):
                        if STOP_FLAG:
                            raise Exception("Bị dừng bởi người dùng!")
                        time.sleep(1.0)
                    
                    # Quay lại NBLM (chỉ đảo tab, không lấy focus)
                    log("Quay lại NotebookLM...", "STATUS")
                    GUIHelper.tab_swap(direction="forward")
                    CURRENT_TAB = 'NBLM'
                    time.sleep(1.0) # Chờ render tab
                
                if not nblm_copied:
                    raise Exception("Không tìm thấy nút Copy của NotebookLM sau các chu kỳ chờ!")
 
                # Đọc kết quả từ Clipboard trả về cho index.html
                copied_text = ClipboardHelper.paste_text()

                if lms_edit_failed:
                    log("LMS Edit bị lỗi trước đó. Tiến hành đóng câu hỏi (fallback_cancel_routine)...", "ACTION")
                    fallback_cancel_routine()
                    self.wfile.write(json.dumps({
                        "status": "success",
                        "message": f"ID: {question_id} - LMS Edit lỗi nhưng đã cứu hộ NotebookLM thành công!",
                        "notebook_output": copied_text,
                        "skip_paste": True,
                        "error_detail": f"Lỗi mở modal Edit: {lms_edit_err_msg}"
                    }).encode('utf-8'))
                else:
                    self.wfile.write(json.dumps({
                        "status": "success",
                        "message": f"ID: {question_id} - {msg_extra}",
                        "notebook_output": copied_text
                    }).encode('utf-8'))
 
            except Exception as e:
                log(f"LỖI HỆ THỐNG TẠI SEARCH_ID: {e}", "ERROR")
                if not STOP_FLAG:
                    fallback_cancel_routine()
                err_status = "network_error" if not is_internet_connected() else "error"
                self.wfile.write(json.dumps({"status": err_status, "message": f"Lỗi: {str(e)}"}).encode('utf-8'))

        elif path == '/start_nblm_job':
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode('utf-8'))
                question_id = data.get('id', '')
                stt = data.get('stt', None)
                nblm_tab = int(data.get('nblm_tab', 3))
                lms_tab = int(data.get('lms_tab', 2))
                is_reedit = data.get('is_reedit', False)
                backup_folder = data.get('backup_folder', '')
                default_prompt = data.get('default_prompt', '') or data.get('nblm_default_prompt', '')
                if question_id and stt:
                    id_stt_map[question_id] = stt
            except:
                question_id = ''
                stt = None
                nblm_tab = 3
                lms_tab = 2
                is_reedit = False
                backup_folder = ''
                default_prompt = ''
            
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            if not question_id:
                self.wfile.write(json.dumps({"status": "error", "message": "Thiếu ID câu hỏi"}).encode('utf-8'))
                return
            
            try:
                active_location = 'LMS'
                img_loaded_from_backup = False
                if is_reedit:
                    log(f"=== [ReEdit Mode] BẮT ĐẦU NẠP ẢNH BACKUP ID: {question_id} vào NBLM Tab {nblm_tab} ===", "STATUS")
                    img_loaded_from_backup = find_and_load_backup_image(backup_folder, question_id)

                if is_reedit and img_loaded_from_backup:
                    log("Đã nạp thành công ảnh backup từ máy vào Clipboard.", "OK")
                else:
                    if is_reedit:
                        log(f"⚠️ Không tìm thấy ảnh backup cho ID {question_id} trong '{backup_folder}'. Tự động chuyển sang Tìm kiếm ID và Chụp ảnh trực tiếp trên LMS...", "WARN")
                    else:
                        log(f"=== BẮT ĐẦU NẠP ID SONG SONG: {question_id} vào NBLM Tab {nblm_tab} ===", "STATUS")
                    
                    # 1. Chuyển sang tab LMS và tìm kiếm
                    GUIHelper.switch_to_tab(lms_tab)
                    
                    log(f"Tìm kiếm ID {question_id} trên LMS...", "STATUS")
                    res_search = LMSBroker.search(question_id)
                    if not res_search or res_search.get('error'):
                        err = res_search.get('error') if res_search else "Timeout tìm kiếm ID"
                        raise Exception(f"Lỗi tìm kiếm ID: {err}")
                    log("Đã tìm thấy câu hỏi trên LMS.", "OK")
                    
                    # 2. Chụp ảnh câu hỏi (đợi tối đa 20s ở server cho lệnh capture)
                    log("Đang chụp ảnh câu hỏi bằng Tampermonkey (đợi tối đa 20s)...", "STATUS")
                    session_id_cap, evt_cap = enqueue_lms_command('capture')
                    res_capture = wait_for_lms_result(session_id_cap, timeout=20)
                    
                    img_ok = False
                    if res_capture and not res_capture.get('error') and 'image' in res_capture:
                        img_b64 = res_capture['image']
                        if ClipboardHelper.write_base64_image(img_b64):
                            img_ok = True
                            log("Đã lưu ảnh chụp html2canvas của Tampermonkey vào Clipboard.", "OK")
                            save_backup_image(stt, question_id, img_b64)
                    
                    if not img_ok:
                        # Fallback sang ImageGrab của Python trực tiếp
                        log("Tampermonkey capture lỗi hoặc timeout quá 20s. Kích hoạt Fallback bằng Python ImageGrab...", "WARN")
                        try:
                            img = ImageGrab.grab(bbox=CAPTURE_BBOX)
                            output = io.BytesIO()
                            img.convert("RGB").save(output, "BMP")
                            data_bmp = output.getvalue()[14:]
                            
                            win32clipboard.OpenClipboard()
                            win32clipboard.EmptyClipboard()
                            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data_bmp)
                            win32clipboard.CloseClipboard()
                            log("Chụp ảnh Fallback bằng Python thành công và lưu vào Clipboard.", "OK")
                            save_backup_image(stt, question_id, img)
                        except Exception as ex:
                            raise Exception(f"Lỗi chụp ảnh cả html2canvas và Fallback Python: {str(ex)}")

                # 3. Gửi Gemini
                active_location = 'GEMINI'
                log("Tranh thủ chuyển sang dán ảnh vào Gemini...", "STATUS")
                GUIHelper.paste_and_send_gemini_skill("ocr-question")
                GUIHelper.wait_gemini_send_active()
                GUIHelper.wait_gemini_done()
                GUIHelper.copy_gemini_output()

                # 4. Gửi vào NotebookLM tương ứng
                log("Quay lại cửa sổ LMS & NBLM...", "ACTION")
                GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                GUIHelper.switch_to_tab(nblm_tab)
                active_location = 'NBLM'
                time.sleep(0.5)
                
                # Vòng lặp Nạp Input vào NotebookLM (Thử lại tối đa 5 lần)
                input_success = False
                for retry in range(5):
                    if STOP_FLAG:
                        raise Exception("Bị dừng bởi người dùng!")
                        
                    if retry == 0 and default_prompt and default_prompt.strip():
                        try:
                            gemini_output = ClipboardHelper.paste_text()
                            if gemini_output and not gemini_output.startswith(default_prompt.strip()):
                                combined_input = f"{default_prompt.strip()}\n\n{gemini_output.strip()}"
                                ClipboardHelper.copy_text(combined_input)
                                log("Đã ghép Prompt mặc định NBLM vào trước kết quả Gemini trong Clipboard.", "OK")
                        except Exception as ex_p:
                            log(f"Lỗi ghép Prompt mặc định NBLM: {ex_p}", "WARN")

                    log(f"[NBLM INPUT RETRY {retry+1}/5] Click chatbox và dán nội dung...", "ACTION")
                    pyautogui.click(GUIHelper.NBLM_CHATBOX[0], GUIHelper.NBLM_CHATBOX[1])
                    time.sleep(0.3)
                    pyautogui.hotkey('ctrl', 'v')
                    time.sleep(0.3)
                    
                    # Kiểm tra màu 3 lần (mỗi lần 0.15s)
                    ready_to_send = False
                    for chk in range(3):
                        time.sleep(0.15)
                        curr_color = pyautogui.pixel(GUIHelper.NBLM_CHECK_PIXEL[0], GUIHelper.NBLM_CHECK_PIXEL[1])
                        is_idle = GUIHelper.check_nblm_done(GUIHelper.NBLM_IDLE_COLOR)
                        is_input_loaded = pyautogui.pixelMatchesColor(GUIHelper.NBLM_CHECK_PIXEL[0], GUIHelper.NBLM_CHECK_PIXEL[1], GUIHelper.NBLM_INPUT_LOADED_COLOR, tolerance=15)
                        
                        log(f"[NBLM SEND CHECK {chk+1}/3] Màu pixel tại {GUIHelper.NBLM_CHECK_PIXEL}: {curr_color} | Xám Rảnh: {is_idle} | Sáng Xanh: {is_input_loaded}", "STATUS")

                        # Điều kiện: Chuyển màu Xanh HOẶC không còn là màu Xám rảnh rỗi
                        if is_input_loaded or not is_idle:
                            ready_to_send = True
                            log(f"✅ Nút Send đã SẴN SÀNG GỬI ở lượt check {chk+1}/3! Tiến hành nhấn Enter...", "OK")
                            break
                    
                    if ready_to_send:
                        pyautogui.press('enter')
                        log(f"Đã dán và gửi nội dung vào NotebookLM Tab {nblm_tab}.", "OK")
                        time.sleep(0.8)
                        input_success = True
                        break
                    else:
                        log(f"⚠️ Nạp input thất bại ở lần thử {retry+1}/5 (Nút Send vẫn là màu xám). Thử nạp lại...", "WARN")
                
                if not input_success:
                    raise Exception(f"Không thể nạp input vào NotebookLM Tab {nblm_tab} sau 5 lần thử lại!")
                
                self.wfile.write(json.dumps({"status": "success", "message": f"Đã nạp xong câu {question_id} vào NotebookLM Tab {nblm_tab}"}).encode('utf-8'))
                
            except Exception as e:
                log(f"LỖI HỆ THỐNG TẠI START_NBLM_JOB (Vị trí: {active_location}): {e}", "ERROR")
                try:
                    if active_location == 'GEMINI':
                        # Lỗi ở Gemini: Lấy focus (134, 957) trước, xem tab bên trái có phải NBLM ko -> nếu có bấm Ctrl+2
                        GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                        if CURRENT_TAB != 'LMS':
                            GUIHelper.switch_to_tab(lms_tab)
                            CURRENT_TAB = 'LMS'
                    elif active_location == 'NBLM':
                        # Lỗi ở NBLM: Ctrl+2 về LMS là đủ
                        if CURRENT_TAB != 'LMS':
                            GUIHelper.switch_to_tab(lms_tab)
                            CURRENT_TAB = 'LMS'
                    # Lỗi ở LMS: Đã ở LMS rồi, không cần làm gì cả!
                except Exception as ex:
                    log(f"Lỗi phục hồi vị trí: {ex}", "WARN")
                err_status = "network_error" if not is_internet_connected() else "error"
                self.wfile.write(json.dumps({"status": err_status, "message": f"Lỗi: {str(e)}"}).encode('utf-8'))

        elif path == '/retrieve_nblm_job':
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode('utf-8'))
                question_id = data.get('id', '')
                nblm_tab = int(data.get('nblm_tab', 3))
                wait_seconds = int(data.get('wait_seconds', 2))
            except:
                question_id = ''
                nblm_tab = 3
                wait_seconds = 2
                
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            try:
                log(f"=== KIỂM TRA PHẢN HỒI NBLM Tab {nblm_tab} (Chờ tối đa {wait_seconds}s) ===", "STATUS")
                GUIHelper.switch_to_tab(nblm_tab)
                time.sleep(0.3)
                
                nblm_idle_color = GUIHelper.NBLM_IDLE_COLOR
                    
                # Quét nút Send siêu tốc mỗi 0.2s trong khoảng thời gian chỉ định
                nblm_done = False
                stable_matches = 0
                total_attempts = max(1, int(wait_seconds * 5)) # 2 giây = 10 lượt kiểm tra
                
                for attempt in range(total_attempts):
                    if STOP_FLAG:
                        raise Exception("Bị dừng bởi người dùng!")
                        
                    is_processing = GUIHelper.check_nblm_processing()
                        
                    if not is_processing:
                        stable_matches += 1
                        if stable_matches >= 2: # không còn màu đen processing trong 0.4s
                            nblm_done = True
                            log(f"NotebookLM Tab {nblm_tab} đã PHẢN HỒI XONG (Không còn màu Đen tại {GUIHelper.NBLM_PROCESSING_PIXEL})!", "OK")
                            break
                    else:
                        stable_matches = 0
                        # Log trạng thái mỗi 1 giây (5 lượt kiểm tra) để console gọn gàng
                        if attempt % 5 == 0:
                            log(f"NotebookLM Tab {nblm_tab} đang ĐANG XỬ LÝ (Màu Đen tại {GUIHelper.NBLM_PROCESSING_PIXEL})...", "STATUS")
                    time.sleep(0.2)
                
                if not nblm_done:
                    # Nếu chưa xong, trả về trạng thái bận
                    self.wfile.write(json.dumps({"status": "waiting", "message": f"NBLM Tab {nblm_tab} vẫn đang xử lý..."}).encode('utf-8'))
                    return
                
                # Nếu đã xong, tiến hành copy kết quả
                log(f"Focus NBLM Tab {nblm_tab} (FCS_ON_NBLM) trước khi nhấn End...", "ACTION")
                GUIHelper.focus(GUIHelper.FCS_ON_NBLM)
                time.sleep(0.2)
                
                # Bấm phím End lần 1
                log("Nhấn phím End lần 1...", "ACTION")
                pyautogui.press('end')
                time.sleep(1.0)
                
                # Tìm nút Copy NBLM lần 1
                log(f"Tìm nút Copy NotebookLM Tab {nblm_tab} (Lần 1)...", "SEARCH")
                nblm_copy_pos = None
                for _ in range(30):
                    nblm_copy_pos = GUIHelper.locate_copy_button()
                    if nblm_copy_pos:
                        break
                    time.sleep(0.1)
                
                if not nblm_copy_pos:
                    log("Không tìm thấy nút Copy NBLM lần 1. Nhấn phím End lần 2...", "WARN")
                    pyautogui.press('end')
                    time.sleep(1.0)
                    
                    log(f"Tìm nút Copy NotebookLM Tab {nblm_tab} (Lần 2)...", "SEARCH")
                    for _ in range(30):
                        nblm_copy_pos = GUIHelper.locate_copy_button()
                        if nblm_copy_pos:
                            break
                        time.sleep(0.1)
                
                if nblm_copy_pos:
                    pyautogui.click(nblm_copy_pos)
                    log(f"Đã click Copy thành công từ NotebookLM Tab {nblm_tab}.", "OK")
                    time.sleep(0.3)
                    copied_text = ClipboardHelper.paste_text()
                    self.wfile.write(json.dumps({
                        "status": "success",
                        "message": f"Đã lấy kết quả từ NotebookLM Tab {nblm_tab}",
                        "notebook_output": copied_text
                    }).encode('utf-8'))
                else:
                    raise Exception(f"Không tìm thấy nút Copy của NotebookLM Tab {nblm_tab} sau 2 lần bấm End!")
                    
            except Exception as e:
                log(f"LỖI TẠI RETRIEVE_NBLM_JOB (NBLM): {e}", "ERROR")
                try:
                    # Lỗi ở NBLM: Ctrl+2 là đủ (vừa ở cửa sổ bên trái rồi)
                    if CURRENT_TAB != 'LMS':
                        GUIHelper.switch_to_tab(2)
                        CURRENT_TAB = 'LMS'
                except:
                    pass
                self.wfile.write(json.dumps({"status": "error", "message": f"Lỗi: {str(e)}"}).encode('utf-8'))

        elif path == '/fill_lms_job':
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode('utf-8'))
                question_id = data.get('id', '')
                lms_tab = int(data.get('lms_tab', 2))
                parsed_data = data.get('parsed_data', {})
                type_code = parsed_data.get('typeCode', 'UNKNOWN')
            except:
                question_id = ''
                lms_tab = 2
                parsed_data = {}
                type_code = 'UNKNOWN'
                
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            if not question_id:
                self.wfile.write(json.dumps({"status": "error", "message": "Thiếu ID câu hỏi"}).encode('utf-8'))
                return
                
            try:
                log(f"=== ĐIỀN KẾT QUẢ CHO ID: {question_id} TRÊN LMS Tab {lms_tab} ===", "STATUS")
                GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                GUIHelper.switch_to_tab(lms_tab)
                time.sleep(0.5)
                
                # 1. Tìm lại ID trên LMS (để chắc chắn bảng hiển thị đúng dòng câu hỏi đó)
                log(f"Tìm lại ID {question_id} trên LMS...", "STATUS")
                res_search = LMSBroker.search(question_id)
                if not res_search or res_search.get('error'):
                    err = res_search.get('error') if res_search else "Timeout tìm kiếm ID"
                    raise Exception(f"Lỗi tìm kiếm ID khi chuẩn bị điền: {err}")
                log("Đã tìm thấy câu hỏi trên LMS.", "OK")
                
                # 2. Mở chế độ Edit (Bút chì 1 & 2)
                log("Mở chế độ Edit...", "STATUS")
                session_id_edit, evt_edit = enqueue_lms_command('edit')
                
                lms_edit_failed = False
                lms_edit_err_msg = ""
                res_edit = wait_for_lms_result(session_id_edit, timeout=15)
                
                if not res_edit or res_edit.get('error'):
                    lms_edit_err_msg = res_edit.get('error') if res_edit else "Timeout mở modal soạn thảo"
                    log(f"Lỗi mở modal Edit (LMS) từ Tampermonkey: {lms_edit_err_msg}", "WARN")
                    
                    # Cứu hộ click bút chì bằng mắt thần
                    log("Chạy cứu hộ tìm nút Edit...", "ACTION")
                    GUIHelper.focus(GUIHelper.FCS_GEM_LMS)
                    pyautogui.scroll(1000)
                    time.sleep(0.5)
                    
                    rescue_x, rescue_y = 906, 256
                    scan_region = (max(0, rescue_x - 200), max(0, rescue_y - 200), 400, 400)
                    pencil_pos = None
                    for _ in range(10):
                        try:
                            pencil_pos = pyautogui.locateCenterOnScreen('images/newpencil.png', region=scan_region, confidence=0.75)
                            if pencil_pos:
                                break
                        except Exception:
                            pass
                        time.sleep(0.1)
                    
                    if pencil_pos:
                        pyautogui.click(pencil_pos.x, pencil_pos.y)
                    else:
                        pyautogui.click(rescue_x, rescue_y)
                    time.sleep(2.0)
                    
                    # Kiểm tra lại form
                    session_id_check, evt_check = enqueue_lms_command('check_form')
                    res_check = wait_for_lms_result(session_id_check, timeout=5)
                    if not (res_check and not res_check.get('error')):
                        lms_edit_failed = True
                        raise Exception("Không thể mở form soạn thảo kể cả khi click cứu hộ!")
                else:
                    log("Mở modal soạn thảo thành công.", "OK")
                
                # 3. Tiến hành dán và điền dữ liệu
                log(f"Bắt đầu điền dữ liệu dạng câu: {type_code}...", "ACTION")
                json_str = json.dumps(parsed_data, ensure_ascii=False)
                ClipboardHelper.copy_text(json_str)
                
                # Click nút dán tại tọa độ (649, 147)
                pyautogui.click(x=649, y=147)
                
                # Đợi Tampermonkey điền xong
                if type_code == 'DIEN_DAPAN':
                    wait_time = 7.0
                else:
                    wait_time = 14.0
                if parsed_data.get('tikz_image'):
                    wait_time = max(wait_time + 2.0, 10.0)
                log(f"Chờ {wait_time}s để Tampermonkey điền và lưu dữ liệu...", "STATUS")
                time.sleep(wait_time)
                
                log(f"Đã hoàn thành điền dữ liệu câu {question_id}!", "OK")
                
                self.wfile.write(json.dumps({"status": "success", "message": f"Đã điền thành công câu {question_id}"}).encode('utf-8'))
                
            except Exception as e:
                log(f"LỖI TẠI FILL_LMS_JOB (LMS): {e}", "ERROR")
                # Lỗi ở LMS: Đã ở Tab LMS rồi, KHÔNG CẦN LÀM GÌ CẢ, nhảy sang ID tiếp theo luôn!
                self.wfile.write(json.dumps({"status": "error", "message": f"Lỗi: {str(e)}"}).encode('utf-8'))

        elif path == '/paste_lms':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            try:
                content_length = int(self.headers['Content-Length'])
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                parsed_data = data.get('parsed_data', {})
                type_code = parsed_data.get('typeCode', 'UNKNOWN')
                
                log(f"Nhận lệnh điền LMS với dạng câu: {type_code}", "ACTION")
                
                # Đưa chuỗi JSON vào Clipboard để sẵn sàng dán
                json_str = json.dumps(parsed_data, ensure_ascii=False)
                ClipboardHelper.copy_text(json_str)
                
                # Click vào nút dán 1 lần duy nhất tại tọa độ (649, 147)
                log("Click nút dán tại tọa độ (649, 147)...", "ACTION")
                pyautogui.click(x=649, y=147)
                
                # Chờ đợi Tampermonkey điền dữ liệu xong tùy theo loại câu
                if type_code == 'DIEN_DAPAN':
                    wait_time = 7.0
                else: # TRAC_NGHIEM hoặc DUNG_SAI
                    wait_time = 14.0
                    
                if parsed_data.get('tikz_image'):
                    wait_time = max(wait_time + 2.0, 10.0)
                log(f"Chờ {wait_time} giây để Tampermonkey hoàn tất điền dữ liệu...", "STATUS")
                time.sleep(wait_time)
                
                # Thực hiện hàm cancel an toàn để đóng modal
                fallback_cancel_routine()
                
                self.wfile.write(json.dumps({"status": "success"}).encode('utf-8'))
                
            except Exception as e:
                log(f"LỖI TẠI PASTE_LMS: {e}", "ERROR")
                fallback_cancel_routine()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
                
        elif path == '/render_tikz':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                latex_code = data.get('latex', '')
                dpi = int(data.get('dpi', 220))
                dpi = max(100, min(dpi, 400))
                result = compile_tikz_to_png_base64(latex_code, dpi=dpi)
                self.wfile.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False).encode('utf-8'))

        elif path == '/quick_edit':
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            try:
                data = json.loads(post_data.decode('utf-8'))
                question_id = data.get('id', '')
                if not question_id:
                    raise Exception("Thiếu ID câu hỏi!")
                
                log(f"=== [QUICK EDIT] TÌM & MỞ EDIT ID: {question_id} ===", "STATUS")
                
                # 1. Gửi lệnh tìm kiếm ID cho Tampermonkey
                log(f"Gửi lệnh tìm kiếm ID {question_id}...", "LMS")
                res_search = LMSBroker.search(question_id)
                if not res_search or res_search.get('error'):
                    err = res_search.get('error') if res_search else "Timeout tìm kiếm ID"
                    raise Exception(f"Lỗi tìm kiếm: {err}")
                log("Đã tìm thấy câu hỏi trên LMS.", "OK")
                
                # 2. Gửi lệnh mở Edit (Bút chì 1 & 2)
                log("Gửi lệnh mở chế độ Edit...", "STATUS")
                session_id_edit, evt_edit = enqueue_lms_command('edit')
                res_edit = wait_for_lms_result(session_id_edit, timeout=15)
                if not res_edit or res_edit.get('error'):
                    err = res_edit.get('error') if res_edit else "Timeout mở edit"
                    raise Exception(f"Lỗi mở edit: {err}")
                
                log(f"✅ ĐÃ MỞ EDIT THÀNH CÔNG CHO ID {question_id}!", "OK")
                self.wfile.write(json.dumps({"status": "success", "message": f"Đã mở Edit thành công cho ID: {question_id}"}).encode('utf-8'))
                
            except Exception as e:
                log(f"LỖI TẠI QUICK_EDIT: {e}", "ERROR")
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))


        elif path == '/test_search_id':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                copied_text = pyperclip.paste()
                self.wfile.write(json.dumps({
                    "status": "success", 
                    "message": "Đã giả lập nhận kết quả NBLM",
                    "notebook_output": copied_text
                }).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        elif path == '/history/move_done':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8')) if post_data else {}
                res = move_history_file_to_done(
                    filename=data.get('filename', ''),
                    file_size=data.get('size'),
                    preview=data.get('preview', ''),
                    grade_hint=data.get('grade_hint', '')
                )
                self.wfile.write(json.dumps(res, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False).encode('utf-8'))
        elif path == '/batch_start':
            # Endpoint: Bắt đầu phiên batch mới, tạo file history
            STOP_FLAG = False
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                total_ids = data.get('total_ids', 0)
                custom_filename = data.get('custom_filename')
                is_reedit = data.get('is_reedit', False)
                grade = data.get('grade', '')
                
                filepath = create_history_file(total_ids, custom_filename, is_reedit=is_reedit, grade=grade)
                
                # Gửi tin nhắn Discord: Bắt đầu phiên
                discord_msg = (
                    f"**== BAT DAU PHIEN BIEN TAP ==**\n"
                    f"```\n"
                    f"Thoi gian : {time.strftime('%d/%m/%Y %H:%M:%S')}\n"
                    f"So luong  : {total_ids} ID\n"
                    f"Khoi lop  : {grade or 'Tu chon'}\n"
                    f"```"
                )
                send_discord(discord_msg)
                
                backup_folder_name = os.path.basename(current_backup_dir) if current_backup_dir else data.get('backup_folder', '')
                self.wfile.write(json.dumps({
                    "status": "success",
                    "message": f"Đã tạo file history cho {total_ids} ID",
                    "history_file": filepath,
                    "backup_folder": backup_folder_name
                }).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        elif path == '/batch_item_start':
            # Endpoint: Gửi tin nhắn Discord khi bắt đầu xử lý 1 câu
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                
                stt = data.get('stt', 0)
                question_id = data.get('id', '')
                total = data.get('total', 0)
                
                if question_id and stt:
                    id_stt_map[question_id] = stt
                
                discord_msg = f"**[{stt}/{total}] Dang xu li cau {stt} - {question_id}** ({time.strftime('%H:%M:%S')})"
                send_discord(discord_msg)
                
                self.wfile.write(json.dumps({"status": "success"}).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        elif path == '/batch_log':
            # Endpoint: Ghi kết quả 1 ID vào file history
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                
                stt = data.get('stt', 0)
                question_id = data.get('id', '')
                status = data.get('status', 'Không rõ')
                content = data.get('content', '')
                type_code = data.get('type_code', 'N/A')
                error_detail = data.get('error_detail', '')
                item_start_time = data.get('start_time', '')
                item_end_time = data.get('end_time', '')
                item_duration = data.get('duration', '')
                
                append_history_entry(stt, question_id, status, content)
                
                # Gửi tin nhắn Discord: Tổng kết câu
                type_names = {
                    'TRAC_NGHIEM': 'Trac nghiem',
                    'DUNG_SAI': 'Dung/Sai',
                    'DIEN_TU': 'Dien tu',
                }
                type_display = type_names.get(type_code, type_code)
                
                status_line = f"Trang thai : {'Thanh cong' if 'thành công' in status.lower() else 'THAT BAI'}"
                if error_detail:
                    status_line += f"\nLoi        : {error_detail}"
                
                discord_msg = (
                    f"**Cau {stt} - {question_id}**\n"
                    f"```\n"
                    f"Loai cau   : {type_display}\n"
                    f"{status_line}\n"
                    f"Bat dau    : {item_start_time}\n"
                    f"Ket thuc   : {item_end_time}\n"
                    f"Thoi gian  : {item_duration}\n"
                    f"```"
                )
                send_discord(discord_msg)
                
                self.wfile.write(json.dumps({"status": "success"}).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        elif path == '/batch_end':
            # Endpoint: Kết thúc phiên batch, ghi footer + TỰ ĐỘNG gửi Gmail + Discord
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                
                success_count = data.get('success_count', 0)
                total_count = data.get('total_count', 0)
                reason = data.get('reason', 'completed')  # 'completed', 'stopped', hoặc 'network_loss'
                pending_failures = data.get('pending_failures', [])
                unfinished_ids = data.get('unfinished_ids', [])
                
                if pending_failures:
                    for pf in pending_failures:
                        append_history_entry(pf.get('stt', 0), pf.get('id', ''), "Thất bại", pf.get('content', ''))
                
                final_unfinished = []
                if unfinished_ids and isinstance(unfinished_ids, list):
                    final_unfinished = [str(x).strip() for x in unfinished_ids if str(x).strip()]
                elif current_failed_items:
                    final_unfinished = [item['id'] for item in current_failed_items]
                
                finalize_history(success_count, total_count, unfinished_ids=final_unfinished)
                
                end_time = time.time()
                total_time_seconds = end_time - current_batch_start_time if current_batch_start_time > 0 else 0
                duration_str = format_duration(total_time_seconds)
                
                # Gửi tin nhắn Discord: Tổng kết phiên
                if reason == 'network_loss':
                    status_text = "🚨 MAT KET NOI INTERNET"
                elif reason == 'stopped':
                    status_text = "⛔ DA DUNG GIUA CHUNG"
                else:
                    status_text = "🎉 HOAN TAT BIEN TAP"

                failed_list_str = "Khong co cau nao chua thanh cong."
                if final_unfinished:
                    failed_list_str = "\n".join(final_unfinished)
                
                discord_msg = (
                    f"**== {status_text} ==**\n"
                    f"```\n"
                    f"Ket qua        : {success_count}/{total_count}\n"
                    f"Thanh cong     : {success_count}\n"
                    f"Chua thanh cong: {len(final_unfinished)}\n"
                    f"Thoi gian      : {duration_str}\n"
                    f"Hoan thanh     : {time.strftime('%d/%m/%Y %H:%M:%S')}\n"
                    f"```\n"
                    f"**Danh sach cau chua thanh cong (de bien tap lai):**\n"
                    f"```\n"
                    f"{failed_list_str}\n"
                    f"```"
                )
                send_discord(discord_msg)
                
                # Tự động gửi Gmail thông báo
                if reason == 'network_loss':
                    subject = f"[Auto Edit Tool] 🚨 MẤT MẠNG - {success_count}/{total_count} ID - {time.strftime('%d/%m/%Y %H:%M')}"
                    body = f"Quy trình đã bị HỦY do MẤT MẠNG INTERNET!\n\n"
                elif reason == 'stopped':
                    subject = f"[Auto Edit Tool] ⛔ ĐÃ DỪNG - {success_count}/{total_count} ID - {time.strftime('%d/%m/%Y %H:%M')}"
                    body = f"Quy trình đã bị DỪNG giữa chừng!\n\n"
                else:
                    subject = f"[Auto Edit Tool] 🎉 HOÀN THÀNH - {success_count}/{total_count} ID - {time.strftime('%d/%m/%Y %H:%M')}"
                    body = f"Quy trình biên tập tự động đã HOÀN THÀNH!\n\n"
                
                body += f"📊 Kết quả: {success_count}/{total_count}\n"
                body += f"✅ Thành công: {success_count}\n"
                body += f"⚠️ Chưa thành công: {len(final_unfinished)}\n"
                body += f"⏱️ Tổng thời gian: {duration_str}\n"
                body += f"⏰ Thời điểm: {time.strftime('%d/%m/%Y %H:%M:%S')}\n"
                body += f"\n📁 File history: {current_history_file}\n"
                
                if final_unfinished:
                    body += f"\n⚠️ DANH SÁCH CÁC CÂU CHƯA THÀNH CÔNG (ĐỂ BIÊN TẬP LẠI):\n"
                    for uid in final_unfinished:
                        body += f"  - {uid}\n"
                
                email_sent = send_gmail_notification(subject, body)
                
                self.wfile.write(json.dumps({
                    "status": "success",
                    "message": f"Hoàn tất {success_count}/{total_count}",
                    "email_sent": email_sent,
                    "failed_ids": final_unfinished
                }).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        elif path == '/send_emergency_alert':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                
                success_count = data.get('success_count', 0)
                remaining_count = data.get('remaining_count', 0)
                
                log("🚨 XỬ LÝ CẢNH BÁO MẤT KẾT NỐI INTERNET...", "WARN")
                
                # Gửi Discord khẩn cấp
                discord_msg = (
                    f"**🚨 == CẢNH BÁO MẤT KẾT NỐI INTERNET == 🚨**\n"
                    f"```\n"
                    f"Trang thai  : TAM DUNG AN TOAN\n"
                    f"Thanh cong : {success_count} cau\n"
                    f"Con lai    : {remaining_count} cau\n"
                    f"Thoi gian  : {time.strftime('%d/%m/%Y %H:%M:%S')}\n"
                    f"```\n"
                    f"**Tool da tu dong luu {remaining_count} cau chua xong vao Textbox de Tiep tuc khi co lai Wi-Fi.**"
                )
                try:
                    send_discord(discord_msg)
                except Exception as ex_d:
                    log(f"Lỗi gửi Discord alert: {ex_d}", "WARN")
                
                # Gửi Gmail khẩn cấp
                subject = f"[Auto Edit Tool] 🚨 CẢNH BÁO MẤT MẠNG - Đã hoàn thành {success_count} câu, còn lại {remaining_count} câu"
                body = (
                    f"🚨 PHÁT HIỆN MẤT KẾT NỐI INTERNET TRÊN LAPTOP!\n\n"
                    f"Hệ thống đã tự động tạm dừng để bảo vệ dữ liệu.\n"
                    f"📊 Số câu đã thành công: {success_count}\n"
                    f"⏳ Số câu còn lại cần tiếp tục: {remaining_count}\n\n"
                    f"⏰ Thời điểm phát hiện: {time.strftime('%d/%m/%Y %H:%M:%S')}\n\n"
                    f"Danh sách các câu chưa xong đã được dọn và lưu sẵn trong ô Textbox trên giao diện index.html.\n"
                    f"Vui lòng kiểm tra Wi-Fi và bấm 'TIẾP TỤC BẮT ĐẦU' sau khi kết nối lại."
                )
                try:
                    send_gmail_notification(subject, body)
                except Exception as ex_m:
                    log(f"Lỗi gửi Email alert: {ex_m}", "WARN")
                
                self.wfile.write(json.dumps({"status": "success", "message": "Emergency alert processed"}).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        if path == '/capture':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            try:
                img = ImageGrab.grab(bbox=CAPTURE_BBOX)
                output = io.BytesIO()
                img.convert("RGB").save(output, "BMP")
                data = output.getvalue()[14:]
                
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                win32clipboard.CloseClipboard()
                
                self.wfile.write(json.dumps({"status": "success", "message": "Đã chụp và lưu vào Clipboard"}).encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode('utf-8'))
        elif path.startswith('/logs'):
            # Endpoint: Frontend poll log mới
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            # Parse query param ?after=<id>
            after_id = 0
            try:
                params = parse_qs(parsed_url.query)
                after_id = int(params.get('after', [0])[0])
            except:
                pass
            
            with _log_lock:
                new_logs = [entry for entry in _log_buffer if entry['id'] > after_id]
            
            self.wfile.write(json.dumps({"logs": new_logs}).encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass

def prevent_sleep():
    """Ngăn máy tính Windows tự động chuyển sang chế độ Sleep."""
    # ES_CONTINUOUS (0x80000000) kết hợp với ES_SYSTEM_REQUIRED (0x00000001)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)

def allow_sleep():
    """Cho phép máy tính ngủ lại bình thường sau khi tool chạy xong."""
    # Chỉ gọi ES_CONTINUOUS (0x80000000) để reset trạng thái
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

if __name__ == '__main__':
    prevent_sleep()
    
    server = ThreadingHTTPServer(('localhost', 5050), CaptureHandler)
    log("=" * 60, "INFO")
    log("SERVER TU DONG CHUOT (PYAUTOGUI) DANG CHAY", "INFO")
    log("Vui long giu trinh duyet mo tren man hinh (khong bi che day).", "INFO")
    log("He thong da duoc thiet lap de CHONG NGU (Anti-Sleep) trong luc chay.", "INFO")
    log("Da kich hoat THEO DOI QUA DISCORD", "OK")
    log("Bạn có thể sửa tọa độ chuột ở phần cấu hình đầu file main_server.py", "INFO")
    log("=" * 60, "INFO")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("Đang tắt server và cho phép máy tính ngủ lại bình thường...", "INFO")
    finally:
        allow_sleep()
