import os
import platform
import shutil
import subprocess

print("=== Dani Creative Co. Cloud Runner Smoke Test ===")
print(f"OS: {platform.system()} {platform.release()}")
print(f"CPUs: {os.cpu_count()}")

if os.path.exists("/proc/meminfo"):
    with open("/proc/meminfo", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                print(f"RAM: {kb / (1024 * 1024):.2f} GB")
                break
else:
    print("RAM: N/A (non-Linux host)")

for tool in ["ffmpeg", "node", "python3"]:
    path = shutil.which(tool)
    print(f"{tool}: {path or 'MISSING'}")

ver = subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]
print(f"FFmpeg version: {ver}")

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1080, "height": 1920})
    page.set_content("<h1 style='font-family:sans-serif'>Runner Ready</h1>")
    os.makedirs("output", exist_ok=True)
    page.screenshot(path="output/smoke_test.png")
    browser.close()

print("Playwright Chromium 1080x1920 screenshot: OK")
print("SMOKE TEST PASSED")
