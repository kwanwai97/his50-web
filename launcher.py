"""
HSI Web 啟動器 - 自動啟動 Flask + Cloudflare Tunnel
啟動後會把 5G 網址存到桌面 + 發 email 通知
"""
import subprocess
import sys
import os
import re
import time
import threading
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
URL_FILE = os.path.join(DESKTOP, "5G網址.txt")

# Email settings (same as engine.py)
EMAIL_SENDER = "geminihui8126@gmail.com"
EMAIL_PASSWORD = "baar mqyy ebxv eack"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587


def load_recipients():
    recipients_file = os.path.join(BASE_DIR, "email_recipients.json")
    if os.path.exists(recipients_file):
        try:
            import json
            with open(recipients_file, 'r') as f:
                recipients = json.load(f)
            if isinstance(recipients, list):
                return recipients
        except Exception:
            pass
    return [EMAIL_SENDER]


def send_email(url):
    """發 email 通知 5G 網址"""
    recipients = load_recipients()
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_SENDER
        msg['To'] = ", ".join(recipients)
        msg['Subject'] = "HSI 交易系統 5G 網址"
        body = f"""
HSI 交易系統已啟動

5G 連線網址:
{url}

本機連線: http://localhost:5000
WiFi連線: http://192.168.0.105:5000

請用手機瀏覽器打開上方 5G 網址即可使用。
"""
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as s:
            s.starttls()
            s.login(EMAIL_SENDER, EMAIL_PASSWORD)
            s.send_message(msg)
        print(f">>> 5G 網址已發送到 email <<<")
    except Exception as e:
        print(f">>> Email 發送失敗: {e} <<<")


def write_url_file(url):
    """把 5G 網址寫到桌面檔案"""
    with open(URL_FILE, "w", encoding="utf-8") as f:
        f.write("=" * 50 + "\n")
        f.write("  HSI 交易系統 5G 連線網址\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"  {url}\n\n")
        f.write("=" * 50 + "\n")
        f.write("  本機連線: http://localhost:5000\n")
        f.write("  WiFi連線: http://192.168.0.105:5000\n")
        f.write("=" * 50 + "\n")
    print(f">>> 5G 網址已存到桌面: 5G網址.txt <<<")


def monitor_tunnel(proc):
    """監聽 cloudflared 輸出，抓到 trycloudflare.com 網址"""
    found = False
    for line in iter(proc.stdout.readline, ''):
        text = line.decode('utf-8', errors='replace').strip()
        if text:
            print(text)
        if not found and 'trycloudflare.com' in text:
            match = re.search(r'https://[a-z0-9-]+\.trycloudflare\.com', text)
            if match:
                url = match.group(0)
                write_url_file(url)
                send_email(url)
                found = True

def main():
    os.chdir(BASE_DIR)

    # 單實例檢查：防止重複啟動
    import socket
    lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock_socket.bind(('localhost', 5999))
        lock_socket.listen(1)
    except socket.error:
        print("HSI 交易系統已在運行中，請勿重複啟動。")
        return

    # 1. 啟動 Flask
    print("=" * 50)
    print("  HSI Trading System v17.5 - Web Edition")
    print("=" * 50)
    print("\n[1/2] Starting Flask server...")

    flask_proc = subprocess.Popen(
        [sys.executable, "app.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    time.sleep(3)

    # 2. 啟動 Cloudflare Tunnel
    print("[2/2] Starting Cloudflare Tunnel...")
    print("\nWaiting for 5G URL...\n")

    cloudflared_path = os.path.join(BASE_DIR, "cloudflared", "cloudflared.exe")
    tunnel_proc = subprocess.Popen(
        [cloudflared_path, "tunnel", "--url", "http://localhost:5000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )

    # 3. 監聽 tunnel 輸出，抓到網址後存桌面 + 發 email
    monitor_thread = threading.Thread(target=monitor_tunnel, args=(tunnel_proc,), daemon=True)
    monitor_thread.start()

    # 4. 等待 tunnel 結束（用戶關閉時）
    try:
        tunnel_proc.wait()
    except KeyboardInterrupt:
        print("\nShutting down...")
        flask_proc.terminate()
        tunnel_proc.terminate()

if __name__ == "__main__":
    main()
