import math
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.storage.jsonstore import JsonStore
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

from keys import CODES, COMMANDS, MEDIA, MODS, SHIFT, SHIFTED

THEMES = {"Arc": (0.25, 0.9, 1, 1), "Gold": (1, 0.76, 0.25, 1), "Matrix": (0.3, 1, 0.55, 1)}
RED = (1, 0.23, 0.27, 1)
DEFAULTS = {"theme": "Arc", "nick": "OPERATOR", "start": "Home", "gap": 3,
            "vibrate": True, "sound": False, "flash": True, "clear": True,
            "favs": "Copy, Paste, Save", "custom": "Hello=text:Hello there,ENTER"}


class HudButton(Button):
    def __init__(self, accent=None, **kw):
        super().__init__(background_normal="", background_down="",
                         background_color=(0, 0, 0, 0), font_name="DejaVuSans", **kw)
        self.accent = accent
        self.bind(pos=self.draw, size=self.draw, state=self.draw)

    def draw(self, *_):
        app = App.get_running_app()
        c = self.accent or app.color
        lit = self.state == "down" and app.cfg["flash"]
        self.color = (0, 0, 0, 1) if lit else c
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*c[:3], 1 if lit else 0.09)
            Rectangle(pos=self.pos, size=self.size)
            Color(*c[:3], 0.8)
            Line(rectangle=(*self.pos, *self.size), width=1)


class Dial(Widget):
    """Curved shortcut scroller: drag around the arc, tap to run."""
    STEP = 28

    def __init__(self, names, **kw):
        super().__init__(**kw)
        self.names, self.offset, self.items = names, 0.0, []
        self.bind(pos=self.draw, size=self.draw)

    def polar(self, x, y):
        return math.degrees(math.atan2(y - self.y, x - self.x))

    def draw(self, *_):
        c = App.get_running_app().color
        self.canvas.clear()
        self.clear_widgets()
        self.items = []
        r = min(self.width, self.height)
        with self.canvas:
            Color(*c[:3], 0.45)
            for f in (0.2, 0.4, 0.7, 0.99):
                Line(circle=(self.x, self.y, r * f, 0, 90), width=1.2)
            Color(*RED)
            end = 90 - min(90, max(5, self.offset / max(1, self.limit()) * 90))
            Line(circle=(self.x, self.y, r * 0.3, end, min(90, end + 25)), width=dp(3))
        for i, name in enumerate(self.names):
            ang = 76 - (i // 2) * self.STEP + self.offset
            if not 4 <= ang <= 86:
                continue
            rad = r * (0.55 if i % 2 == 0 else 0.84)
            b = HudButton(text=name, font_size=sp(11), size=(r * 0.25, r * 0.17))
            b.center = (self.x + rad * math.cos(math.radians(ang)),
                        self.y + rad * math.sin(math.radians(ang)))
            self.add_widget(b)
            self.items.append(b)

    def limit(self):
        return max(0, ((len(self.names) - 1) // 2) * self.STEP - 56)

    def on_touch_down(self, t):
        if not self.collide_point(*t.pos):
            return False
        t.grab(self)
        t.ud["a"], t.ud["o"], t.ud["moved"] = self.polar(*t.pos), self.offset, False
        return True

    def on_touch_move(self, t):
        if t.grab_current is not self:
            return False
        if math.hypot(t.x - t.ox, t.y - t.oy) > dp(12):
            t.ud["moved"] = True
        if t.ud["moved"]:
            turn = t.ud["o"] + self.polar(*t.pos) - t.ud["a"]
            self.offset = min(self.limit(), max(0, turn))
            self.draw()
        return True

    def on_touch_up(self, t):
        if t.grab_current is not self:
            return False
        t.ungrab(self)
        if not t.ud["moved"]:
            for b in self.items:
                if b.collide_point(*t.pos):
                    App.get_running_app().run_command(b.text)
                    break
        return True


class NeoBoard(App):
    def build(self):
        self.title = "NEOBOARD"
        self.store = JsonStore(self.user_data_dir + "/settings.json")
        self.cfg = dict(DEFAULTS)
        if self.store.exists("cfg"):
            self.cfg.update(self.store.get("cfg"))
        self.mods, self.caps, self.fn = 0, False, False
        self.typed, self.history, self.count, self.log = "", "", 0, []
        self.hid, self.status, self.monitor = None, None, None
        Window.clearcolor = (0.01, 0.03, 0.06, 1)
        self.root_box = BoxLayout(orientation="vertical", padding=dp(6), spacing=dp(5))
        self.page = self.cfg["start"]
        self.show(self.page)
        Clock.schedule_interval(self.tick, 1)
        return self.root_box

    def on_start(self):
        if platform != "android":
            return
        from android.permissions import request_permissions
        perms = ["android.permission.BLUETOOTH_CONNECT",
                 "android.permission.BLUETOOTH_ADVERTISE"]
        from jnius import autoclass
        if autoclass("android.os.Build$VERSION").SDK_INT >= 31:
            request_permissions(perms, lambda p, g: Clock.schedule_once(self.connect_hid))
        else:
            self.connect_hid()

    def connect_hid(self, *_):
        from jnius import autoclass
        if not self.hid:
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            self.hid = autoclass("org.neoboard.HidService")(activity)
        self.hid.start()

    def on_pause(self):
        return True

    def on_resume(self):
        if self.hid:
            self.hid.start()

    @property
    def color(self):
        return THEMES[self.cfg["theme"]]

    # ---------- sending ----------
    def emit(self, mods, key):
        ok = bool(self.hid) and (self.hid.media(MEDIA[key]) if key in MEDIA
                                 else self.hid.send(mods, CODES.get(key, 0)))
        if ok:
            self.count += 1
        else:
            self.note("Not sent: laptop is not connected")
        return ok

    def feedback(self):
        if self.hid:
            if self.cfg["vibrate"]:
                self.hid.buzz()
            if self.cfg["sound"]:
                self.hid.click()

    def note(self, msg):
        self.log = ([msg] + self.log)[:5]

    def all_commands(self):
        cmds = dict(COMMANDS)
        for part in self.cfg["custom"].split(";"):
            name, sep, seq = part.partition("=")
            if sep and name.strip():
                cmds[name.strip()] = seq.strip()
        return cmds

    def run_command(self, name):
        self.feedback()
        for step in self.all_commands()[name].split(","):
            if step.startswith("text:"):
                for ch in step[5:]:
                    base = SHIFTED.get(ch, ch.lower())
                    key = "SPACE" if ch == " " else base
                    if key in CODES:
                        self.emit(SHIFT if ch.isupper() or ch in SHIFTED else 0, key)
                continue
            mods, key = 0, ""
            for p in step.strip().split("+"):
                if p.upper() in MODS:
                    mods |= MODS[p.upper()]
                else:
                    key = p.lower() if len(p) == 1 else p.upper()
            if key in CODES or key in MEDIA or (mods and not key):
                self.emit(mods, key)

    def press(self, key):
        self.feedback()
        if key in MODS:
            if key == "WIN" and self.mods & MODS[key]:
                self.emit(MODS[key], "")  # second tap sends Win alone
            self.mods ^= MODS[key]
        elif key == "FN":
            self.fn = not self.fn
        else:
            row = "1234567890-="
            if self.fn and key in row:
                key = "F%d" % (row.index(key) + 1)
            mods = self.mods
            if self.emit(mods, key):
                self.preview(mods, key)
                if key == "CAPS":
                    self.caps = not self.caps
            self.mods = 0
        self.show("Keys")

    def preview(self, mods, key):
        if mods & ~SHIFT:
            return
        if key in ("SPACE", "ENTER"):
            self.history = (self.history + self.typed + " ")[-60:]
            self.typed = "" if self.cfg["clear"] or key == "ENTER" else self.typed + " "
        elif key == "BKSP":
            self.typed = self.typed[:-1]
        elif len(key) == 1:
            shift = bool(mods & SHIFT)
            if key.isalpha():
                self.typed += key.upper() if shift != self.caps else key
            else:
                back = {v: k for k, v in SHIFTED.items()}
                self.typed += back[key] if shift else key

    # ---------- screens ----------
    def button(self, text, fn, **kw):
        b = HudButton(text=text, **kw)
        b.bind(on_press=lambda *_: fn())
        return b

    def text(self, value, size=16, **kw):
        lab = Label(text=value, font_size=sp(size), color=self.color,
                    halign="left", valign="middle", **kw)
        lab.bind(size=lambda w, s: setattr(w, "text_size", s))
        return lab

    def show(self, page):
        offset = getattr(getattr(self, "dial", None), "offset", 0)
        self.page, self.monitor = page, None
        root = self.root_box
        root.clear_widgets()
        nav = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(5))
        for p in ("Home", "Keys", "System", "Settings"):
            nav.add_widget(self.button(p, lambda p=p: self.show(p), accent=RED if p == page else None))
        root.add_widget(nav)
        getattr(self, "page_" + page.lower())(root)
        if page == "Keys":
            self.dial.offset = offset

    def page_home(self, root):
        root.add_widget(self.text("Welcome, " + self.cfg["nick"], 30, size_hint_y=0.3))
        self.status = self.text("", 17)
        root.add_widget(self.status)
        row = BoxLayout(size_hint_y=0.3, spacing=dp(8))
        row.add_widget(self.button("Pair laptop", lambda: self.hid and self.hid.pair()))
        row.add_widget(self.button("Reconnect", lambda: self.hid and self.hid.reconnect(), accent=RED))
        row.add_widget(self.button("Open keyboard", lambda: self.show("Keys")))
        root.add_widget(row)
        self.tick()

    def page_system(self, root):
        self.status = self.text("", 15)
        root.add_widget(self.status)
        self.tick()

    def tick(self, *_):
        if self.page not in ("Home", "System", "Keys"):
            return
        h = self.hid
        name = h.getHostName() if h else ""
        state = "Connected to " + name if name else (
            "Waiting for laptop" if h and h.isRegistered() else "Offline")
        if self.page == "Keys":
            self.monitor.text = "%s  |  %s\n> %s_" % (state, self.history[-30:], self.typed[-40:])
            return
        lines = [state, "Phone battery: %s" % ("%d%%" % h.battery() if h else "n/a"),
                 "Keys sent this session: %d" % self.count]
        if self.page == "System":
            lines.append("HID service: " + ("registered" if h and h.isRegistered() else "not registered"))
            lines.append("Last error: " + ((h.getError() if h else "") or "none"))
            lines += self.log
        elif h and h.getError():
            lines.append(h.getError())
        self.status.text = "\n".join(lines)

    def page_keys(self, root):
        self.monitor = self.text("", 14, size_hint_y=0.17)
        root.add_widget(self.monitor)
        body = BoxLayout(spacing=dp(8))
        favs = [f.strip() for f in self.cfg["favs"].split(",")]
        cmds = self.all_commands()
        names = [f for f in favs if f in cmds] + [n for n in cmds if n not in favs]
        self.dial = Dial(names, size_hint_x=0.34)
        body.add_widget(self.dial)
        board = BoxLayout(orientation="vertical", spacing=dp(self.cfg["gap"]))
        rows = ["ESC ` 1 2 3 4 5 6 7 8 9 0 - = BKSP:1.6",
                "TAB:1.4 q w e r t y u i o p [ ] \\",
                "CAPS:1.6 a s d f g h j k l ; ' ENTER:1.8",
                "SHIFT:2 z x c v b n m , . / UP DEL",
                "CTRL FN WIN ALT SPACE:5 LEFT DOWN RIGHT"]
        labels = {"BKSP": "⌫", "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→", "ENTER": "Enter"}
        for spec in rows:
            row = BoxLayout(spacing=dp(self.cfg["gap"]))
            for token in spec.split():
                key, _, width = token.partition(":")
                shown = labels.get(key, key.title() if len(key) > 1 else key)
                if len(key) == 1 and key.isalpha() and bool(self.mods & SHIFT) != self.caps:
                    shown = key.upper()
                elif len(key) == 1 and self.mods & SHIFT:
                    shown = {v: k for k, v in SHIFTED.items()}.get(key, shown)
                on = self.mods & MODS.get(key, 0) or (key == "FN" and self.fn) or (key == "CAPS" and self.caps)
                row.add_widget(self.button(shown, lambda k=key: self.press(k), font_size=sp(13),
                                           size_hint_x=float(width or 1), accent=RED if on else None))
            board.add_widget(row)
        body.add_widget(board)
        root.add_widget(body)
        self.tick()

    def page_settings(self, root):
        def save(key, value):
            self.cfg[key] = value
            self.store.put("cfg", **self.cfg)

        def cycle(key, options):
            i = options.index(self.cfg[key]) if self.cfg[key] in options else 0
            save(key, options[(i + 1) % len(options)])
            self.show("Settings")

        row = BoxLayout(spacing=dp(5))
        for label, key, opts in (("Theme", "theme", list(THEMES)), ("Start", "start", ["Home", "Keys"]),
                                 ("Gap", "gap", [1, 3, 6])):
            row.add_widget(self.button("%s: %s" % (label, self.cfg[key]), lambda k=key, o=opts: cycle(k, o)))
        root.add_widget(row)
        row = BoxLayout(spacing=dp(5))
        for label, key in (("Vibrate", "vibrate"), ("Sound", "sound"), ("Flash", "flash"), ("Space clears", "clear")):
            row.add_widget(self.button("%s: %s" % (label, "on" if self.cfg[key] else "off"),
                                       lambda k=key: cycle(k, [True, False])))
        root.add_widget(row)
        for hint, key in (("Callsign", "nick"), ("Favourite commands, comma separated", "favs"),
                          ("Macros: Name=CTRL+a,CTRL+c; Name2=text:hi,ENTER", "custom")):
            root.add_widget(self.text(hint, 12))
            box = TextInput(text=self.cfg[key], multiline=False, size_hint_y=None, height=dp(36))
            box.bind(text=lambda w, v, k=key: save(k, v))
            root.add_widget(box)


if __name__ == "__main__":
    NeoBoard().run()
