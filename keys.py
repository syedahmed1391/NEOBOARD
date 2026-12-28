"""HID key codes and the built-in command list."""
CTRL, SHIFT, ALT, WIN = 1, 2, 4, 8
MODS = {"CTRL": CTRL, "SHIFT": SHIFT, "ALT": ALT, "WIN": WIN}

CODES = {c: 4 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
CODES.update({c: 30 + i for i, c in enumerate("1234567890")})
CODES.update({"ENTER": 40, "ESC": 41, "BKSP": 42, "TAB": 43, "SPACE": 44,
              "-": 45, "=": 46, "[": 47, "]": 48, "\\": 49, ";": 51, "'": 52,
              "`": 53, ",": 54, ".": 55, "/": 56, "CAPS": 57, "PRTSC": 70,
              "DEL": 76, "RIGHT": 79, "LEFT": 80, "DOWN": 81, "UP": 82})
CODES.update({"F%d" % i: 57 + i for i in range(1, 13)})
SHIFTED = dict(zip('!@#$%^&*()_+{}|:"~<>?', "1234567890-=[]\\;'`,./"))
MEDIA = {"PLAY": 0xCD, "NEXT": 0xB5, "PREV": 0xB6, "MUTE": 0xE2,
         "VOLUP": 0xE9, "VOLDN": 0xEA}

# name -> sequence: steps split by commas; "text:..." types text
COMMANDS = {
    "Copy": "CTRL+c", "Paste": "CTRL+v", "Cut": "CTRL+x", "Undo": "CTRL+z",
    "Redo": "CTRL+y", "Select all": "CTRL+a", "Save": "CTRL+s",
    "Open": "CTRL+o", "New": "CTRL+n", "Print": "CTRL+p",
    "Switch app": "ALT+TAB", "Desktop": "WIN+d", "Explorer": "WIN+e",
    "Lock PC": "WIN+l", "New tab": "CTRL+t", "Close tab": "CTRL+w",
    "Refresh": "F5", "Find": "CTRL+f", "Task mgr": "CTRL+SHIFT+ESC",
    "Screenshot": "WIN+SHIFT+s", "Play/Pause": "PLAY", "Next": "NEXT",
    "Previous": "PREV", "Mute": "MUTE", "Vol +": "VOLUP", "Vol -": "VOLDN",
}
