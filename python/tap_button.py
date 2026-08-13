# tap_button.py
# taps a button on the phone by looking for its text, for example:
#   python3 tap_button.py "NEW HEX DUEL"
# the buttons on the result screen are at different heights so a fixed x,y does not work
# android can list everything on the screen (uiautomator dump) with the text and the box of each thing

import re
import subprocess
import sys
import time

wanted = sys.argv[1].lower()

for attempt in range(10):
    subprocess.run(["adb", "shell", "uiautomator", "dump", "/sdcard/ui.xml"], capture_output=True)
    xml = subprocess.run(["adb", "exec-out", "cat", "/sdcard/ui.xml"], capture_output=True).stdout.decode("utf8", "ignore")
    # every item looks like this:  text="NEW HEX DUEL" ... bounds="[left,top][right,bottom]"
    for match in re.finditer(r'<node[^>]*?text="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml):
        text = match.group(1)
        if wanted in text.lower():
            left, top, right, bottom = [int(match.group(i)) for i in (2, 3, 4, 5)]
            x = (left + right) // 2
            y = (top + bottom) // 2
            subprocess.run(["adb", "shell", "input", "tap", str(x), str(y)])
            print("tapped '%s' at x=%d y=%d" % (text, x, y))
            sys.exit(0)
    time.sleep(1)

print("button not found")
sys.exit(1)
