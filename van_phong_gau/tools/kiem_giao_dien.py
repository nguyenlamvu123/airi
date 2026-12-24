"""
Kiểm giao diện văn phòng bằng Chrome headless qua Chrome DevTools Protocol (CDP): mở trang, bấm, chụp ảnh, đọc trạng thái.
Công cụ thử tay cho phần không có unittest (gau.js, cua.js, giao_dien.py); không chạy trong bộ test.

Dùng:
    .venv/bin/python tools/kiem_giao_dien.py URL THU_MUC_ANH lệnh...

Lệnh (chạy lần lượt, sau khi trang đã tải 8 giây):
    cho:GIÂY        chờ                         bam:X,Y      bấm chuột tại toạ độ (cửa sổ 1600×1000)
    chup:TEN.png    chụp màn hình vào THU_MUC_ANH
    chu:CHỮ         bấm nút (button) có dòng chữ cuối đúng bằng CHỮ (không phân biệt hoa thường)
    tab:CHỮ         bấm tab Quasar có chữ đó      muc:CHỮ      bấm mục trong menu (khung chọn đang mở)
    gau             in window.__van_phong_gau: [hành động, x, y, z] của từng bé gấu (gau.js ghi)
    the             in tên trên thẻ thông tin nhân vật
    bao             in các thông báo (ui.notify) đang hiện
    url             in địa chỉ và tiêu đề trang hiện tại
    lui             history.back()

Ví dụ (văn phòng đang chạy ở cổng 8091):
    .venv/bin/python tools/kiem_giao_dien.py http://127.0.0.1:8091/ .thu/anh chup:a.png bam:481,385 cho:2 bao url

Cần google-chrome trên máy và gói websockets (có sẵn trong venv vì NiceGUI kéo theo). Chrome chạy với hồ sơ riêng
trong THU_MUC_ANH, không đụng hồ sơ thật; WebGL chạy bằng SwiftShader nên không cần GPU.
"""
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

CONG_CDP = 9335


def main(url, thu_muc, lenh):
    thu_muc = Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    chrome = subprocess.Popen(
        ["google-chrome", "--headless=new", f"--user-data-dir={thu_muc}/chrome-cdp", "--no-first-run",
         "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--window-size=1600,1000",
         f"--remote-debugging-port={CONG_CDP}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                muc = json.load(urllib.request.urlopen(f"http://127.0.0.1:{CONG_CDP}/json"))
                break
            except OSError:
                time.sleep(0.2)
        with connect(next(t for t in muc if t["type"] == "page")["webSocketDebuggerUrl"], max_size=100_000_000) as ws:
            dem = [0]

            def cmd(method, **params):
                dem[0] += 1
                ws.send(json.dumps({"id": dem[0], "method": method, "params": params}))
                while True:
                    m = json.loads(ws.recv())
                    if m.get("id") == dem[0]:
                        return m.get("result", m.get("error"))

            def js(bieu_thuc):
                return cmd("Runtime.evaluate", expression=bieu_thuc, returnByValue=True)["result"].get("value")

            cmd("Page.enable")
            cmd("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
            cmd("Page.navigate", url=url)
            time.sleep(8)
            for mot in lenh:
                loai, _, gia_tri = mot.partition(":")
                if loai == "cho":
                    time.sleep(float(gia_tri))
                elif loai == "bam":
                    x, y = (int(v) for v in gia_tri.split(","))
                    for kieu in ("mouseMoved", "mousePressed", "mouseReleased"):
                        cmd("Input.dispatchMouseEvent", type=kieu, x=x, y=y, clickCount=1,
                            button="none" if kieu == "mouseMoved" else "left")
                elif loai in ("chu", "tab", "muc"):
                    chon = {"chu": "button", "tab": ".q-tab", "muc": ".q-menu .q-item"}[loai]
                    ok = js(f"(() => {{ const b = Array.from(document.querySelectorAll('{chon}')).find(e => "
                            "e.innerText.trim().split('\\n').pop().trim().toLowerCase() === "
                            f"{json.dumps(gia_tri.lower())}); if (b) {{ b.click(); return true }} return false }})()")
                    print(f"bấm {loai} '{gia_tri}':", ok)
                elif loai == "lui":
                    js("history.back()")
                elif loai == "url":
                    print("trang:", js("location.href + '  |  ' + document.title"))
                elif loai == "bao":
                    print("thông báo:", js("Array.from(document.querySelectorAll('.q-notification'))"
                                           ".map(e => e.innerText)"))
                elif loai == "chup":
                    (thu_muc / gia_tri).write_bytes(base64.b64decode(cmd("Page.captureScreenshot", format="png")["data"]))
                elif loai == "gau":
                    print("gấu:", json.dumps(js("Object.values(window.__van_phong_gau || {}).map(g => [g.hanh_dong, "
                                                "+g.x.toFixed(2), +g.y.toFixed(2), +g.z.toFixed(3)])"), ensure_ascii=False))
                elif loai == "the":
                    print("thẻ:", js("Array.from(document.querySelectorAll('.q-card .text-lg')).map(e => e.innerText)"
                                     ".filter(t => t && !t.startsWith('Giao') && !t.startsWith('Trả')).join('|')"))
                else:
                    print("lệnh lạ:", mot)
    finally:
        chrome.terminate()
        chrome.wait(10)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
