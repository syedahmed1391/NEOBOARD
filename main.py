import math
from kivy.animation import Animation
from kivy.properties import NumericProperty
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.storage.jsonstore import JsonStore
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

from keys import CODES, COMMANDS, MEDIA, MODS, SHIFT, SHIFTED

LABELS = {"BKSP": "⌫", "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→", "ENTER": "Enter"}
THEMES = {"Arc": (0.25, 0.9, 1, 1), "Gold": (1, 0.76, 0.25, 1), "Matrix": (0.3, 1, 0.55, 1)}
RED = (1, 0.23, 0.27, 1)
DEFAULTS = {"theme": "Arc", "nick": "OPERATOR", "start": "Home", "gap": 3,
            "vibrate": True, "sound": False, "flash": True, "clear": True,
            "favs": "Copy, Paste, Save", "custom": "Hello=text:Hello there,ENTER"}


class HudButton(Button):
    glow = NumericProperty(0)

    def __init__(self, accent=None, **kw):
        super().__init__(background_normal="", background_down="",
                         background_color=(0, 0, 0, 0), font_name="DejaVuSans", **kw)
        self.accent = accent
        with self.canvas.before:
            self.halo_c = Color()
            self.halo = Line(width=dp(2.5))
            self.fill_c = Color()
            self.fill = RoundedRectangle(radius=[dp(7)])
            self.edge_c = Color()
            self.edge = Line(width=1.1)
        self.bind(pos=self.draw, size=self.draw, glow=self.draw, on_press=self.pulse)
        self.draw()

    def pulse(self, *_):
        if App.get_running_app().cfg["flash"]:
            Animation.cancel_all(self, "glow")
            self.glow = 1
            Animation(glow=0, duration=0.35, t="out_quad").start(self)

    def draw(self, *_):
        c = self.accent or App.get_running_app().color
        g = self.glow
        self.color = [a + (1 - a) * g for a in c[:3]] + [1]
        box = (self.x, self.y, self.width, self.height, dp(7))
        self.halo_c.rgba = (*c[:3], 0.45 * g)
        self.halo.rounded_rectangle = box
        self.fill_c.rgba = (*c[:3], 0.08 + 0.5 * g)
        self.fill.pos, self.fill.size = self.pos, self.size
        self.edge_c.rgba = (*c[:3], 0.55 + 0.45 * g)
        self.edge.rounded_rectangle = box


class Dial(Widget):
    """Curved shortcut scroller with momentum."""
    STEP = 24
    offset = NumericProperty(0)

    def __init__(self, names, **kw):
        super().__init__(**kw)
        self.speed, self.coast = 0.0, None
        self.items = [HudButton(text=n, font_size=sp(12)) for n in names]
        for b in self.items:
            self.add_widget(b)
        self.bind(pos=self.draw, size=self.draw, offset=self.place)

    def limit(self):
        return max(0, ((len(self.items) - 1) // 2) * self.STEP - 60)

    def angle(self, x, y):
        return math.degrees(math.atan2((y - self.y) / max(1, self.height),
                                       (x - self.x) / max(1, self.width)))

    def draw(self, *_):
        c = App.get_running_app().color
        self.canvas.before.clear()
        with self.canvas.before:
            for f in (0.18, 0.4, 0.73, 1):
                Color(*c[:3], 0.5 if f == 1 else 0.25)
                Line(ellipse=(self.x - self.width * f, self.y - self.height * f,
                              2 * f * self.width, 2 * f * self.height, 0, 90), width=1.2)
            Color(*RED)
            self.marker = Line(width=dp(3))
        self.place()

    def place(self, *_):
        for i, b in enumerate(self.items):
            a = 78 - (i // 2) * self.STEP + self.offset
            f = 0.54 if i % 2 == 0 else 0.82
            b.size = (self.width * 0.29, self.height * 0.12)
            if -5 <= a <= 95:
                b.center = (self.x + self.width * f * math.cos(math.radians(a)),
                            self.y + self.height * f * math.sin(math.radians(a)))
                b.opacity = max(0, min(1, (a + 5) / 15, (95 - a) / 15))
            else:
                b.opacity, b.pos = 0, (-self.width * 2, 0)
        if hasattr(self, "marker"):
            x = 90 - 70 * min(1, max(0, self.offset / max(1, self.limit())))
            self.marker.ellipse = (self.x - self.width * 0.29, self.y - self.height * 0.29,
                                   self.width * 0.58, self.height * 0.58, x - 20, x)

    def move(self, value):
        self.offset = min(self.limit(), max(0, value))

    def glide(self, dt):
        self.move(self.offset + self.speed * dt)
        self.speed *= 0.04 ** dt
        if abs(self.speed) < 8:
            return False

    def on_touch_down(self, t):
        if not self.collide_point(*t.pos):
            return False
        if self.coast:
            self.coast.cancel()
        t.grab(self)
        self.speed = 0
        t.ud.update(a=self.angle(*t.pos), moved=False, time=t.time_update)
        return True

    def on_touch_move(self, t):
        if t.grab_current is not self:
            return False
        if math.hypot(t.x - t.ox, t.y - t.oy) > dp(10):
            t.ud["moved"] = True
        if t.ud["moved"]:
            a = self.angle(*t.pos)
            turn, dt = a - t.ud["a"], max(0.008, t.time_update - t.ud["time"])
            self.move(self.offset + turn)
            self.speed = turn / dt
            t.ud.update(a=a, time=t.time_update)
        return True

    def on_touch_up(self, t):
        if t.grab_current is not self:
            return False
        t.ungrab(self)
        if t.ud["moved"]:
            self.coast = Clock.schedule_interval(self.glide, 1 / 60)
        else:
            for b in self.items:
                if b.opacity > 0.5 and b.collide_point(*t.pos):
                    b.pulse()
                    App.get_running_app().run_command(b.text)
                    break
        return True


class Reactor(Widget):
    """Rotating status rings; theme colour when linked, red when not."""
    turn = 0

    def __init__(self, **kw):
        super().__init__(**kw)
        self.event = Clock.schedule_interval(self.spin, 1 / 30)

    def spin(self, dt):
        if not self.parent:
            return False
        app = App.get_running_app()
        c = app.color if app.hid and app.hid.getHostName() else RED
        self.turn = (self.turn + 60 * dt) % 360
        r = min(self.width, self.height) * 0.45
        x, y = self.center
        self.canvas.clear()
        with self.canvas:
            for k, (f, way) in enumerate(((1, 1), (0.76, -1.6), (0.52, 2.4))):
                Color(*c[:3], 0.9 - 0.2 * k)
                for part in (0, 120, 240):
                    a = self.turn * way + part
                    Line(circle=(x, y, r * f, a, a + 80), width=dp(2.5 - 0.6 * k))
            Color(*c[:3], 0.25 + 0.2 * math.sin(math.radians(self.turn * 3)))
            RoundedRectangle(pos=(x - r * 0.25, y - r * 0.25), size=(r / 2, r / 2), radius=[r / 4])


class NeoBoard(App):
    def build(self):
        self.title = "NEOBOARD"
        self.store = JsonStore(self.user_data_dir + "/settings.json")
        self.cfg = dict(DEFAULTS)
        if self.store.exists("cfg"):
            self.cfg.update(self.store.get("cfg"))
        self.mods, self.caps, self.fn = 0, False, False
        self.keys, self.repeat, self.last = {}, None, None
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
        self.refresh_keys()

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

    def refresh_keys(self):
        shifted = {v: k for k, v in SHIFTED.items()}
        for key, b in self.keys.items():
            shown = LABELS.get(key, key.title() if len(key) > 1 else key)
            if len(key) == 1 and key.isalpha():
                shown = key.upper() if bool(self.mods & SHIFT) != self.caps else key
            elif len(key) == 1 and self.mods & SHIFT:
                shown = shifted.get(key, shown)
            on = self.mods & MODS.get(key, 0) or (key == "FN" and self.fn) or (key == "CAPS" and self.caps)
            b.text = shown
            b.accent = RED if on or key in ("ESC", "ENTER") else None
            b.draw()
        self.tick()

    def hold(self, key):
        self.release()
        self.press(key)
        if key in ("BKSP", "DEL", "UP", "DOWN", "LEFT", "RIGHT"):
            def start(dt):
                self.repeat = Clock.schedule_interval(lambda d: self.press(key), 0.06)
            self.repeat = Clock.schedule_once(start, 0.4)

    def release(self):
        if self.repeat:
            self.repeat.cancel()
            self.repeat = None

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
        self.release()
        getattr(self, "page_" + page.lower())(root)
        if self.cfg["flash"] and page != self.last:
            root.opacity = 0
            Animation(opacity=1, duration=0.22).start(root)
        self.last = page
        if page == "Keys":
            self.dial.move(offset)

    def page_home(self, root):
        root.add_widget(self.text("Welcome, " + self.cfg["nick"], 30, size_hint_y=0.3))
        self.status = self.text("", 17)
        middle = BoxLayout()
        middle.add_widget(self.status)
        middle.add_widget(Reactor(size_hint_x=0.4))
        root.add_widget(middle)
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
        self.keys = {}
        for spec in rows:
            row = BoxLayout(spacing=dp(self.cfg["gap"]))
            for token in spec.split():
                key, _, width = token.partition(":")
                b = HudButton(font_size=sp(14), size_hint_x=float(width or 1))
                b.bind(on_press=lambda w, k=key: self.hold(k),
                       on_release=lambda w: self.release())
                self.keys[key] = b
                row.add_widget(b)
            board.add_widget(row)
        body.add_widget(board)
        root.add_widget(body)
        self.refresh_keys()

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
        for label, key in (("Vibrate", "vibrate"), ("Sound", "sound"), ("Animation", "flash"), ("Space clears", "clear")):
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
