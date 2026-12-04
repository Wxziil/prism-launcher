# -*- coding: utf-8 -*-
"""Prism Launcher — Material You лаунчер для Android (Kivy)."""
import colorsys, json, os, re, time, zlib
from io import BytesIO
from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.carousel import Carousel
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex as hx, platform

try:
    from jnius import autoclass
    LANG = "ru" if autoclass("java.util.Locale").getDefault().getLanguage() in ("ru", "uk") else "en"
except Exception:
    LANG = "ru" if os.environ.get("LANG", "").lower().startswith(("ru", "uk")) else "en"


def tr(ru, en):
    return ru if LANG == "ru" else en


DAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"] if LANG == "ru" else ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = (["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
           "октября", "ноября", "декабря"] if LANG == "ru" else
          ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])

# ───── цвета (Material You) ─────
def _rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def tone(h, s, l):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0., min(1., l)), max(0., min(1., s)))
    return "#%02x%02x%02x" % (int(r * 255 + .5), int(g * 255 + .5), int(b * 255 + .5))


def make_theme(seed, dark):
    h, _, s = colorsys.rgb_to_hls(*_rgb(seed))
    s = max(.35, min(.9, s))
    if dark:
        return dict(bg=tone(h, .22, .07), surface_hi=tone(h, .18, .16), surface_top=tone(h, .18, .21),
                    on_surface=tone(h, .12, .91), on_variant=tone(h, .10, .72), primary=tone(h, s, .78),
                    container=tone(h, s * .8, .29), on_container=tone(h, s, .90),
                    wp=(tone(h, .50, .13), tone(h + .06, .45, .23), tone(h + .12, .50, .09)))
    return dict(bg=tone(h, .30, .97), surface_hi=tone(h, .28, .90), surface_top=tone(h, .28, .86),
                on_surface=tone(h, .15, .11), on_variant=tone(h, .10, .32), primary=tone(h, s, .40),
                container=tone(h, s * .9, .86), on_container=tone(h, s, .15),
                wp=(tone(h, .65, .84), tone(h + .05, .60, .74), tone(h + .10, .65, .90)))


def gradient(cols):
    t = Texture.create(size=(1, 3), colorfmt="rgb")
    t.blit_buffer(b"".join(bytes(int(v * 255) for v in _rgb(c)) for c in reversed(cols)), colorfmt="rgb")
    t.mag_filter = "linear"
    return t


def pill(w, color, r):
    with w.canvas.before:
        Color(*hx(color))
        rr = RoundedRectangle(pos=w.pos, size=w.size, radius=[r])
    w.bind(pos=lambda *_: setattr(rr, "pos", w.pos), size=lambda *_: setattr(rr, "size", w.size))


def btn(text, cb, bg, fg, r=None, **kw):
    b = Button(text=text, background_normal="", background_down="", background_color=(0, 0, 0, 0),
               color=hx(fg), **kw)
    pill(b, bg, r or dp(18))
    b.bind(on_release=lambda *_: cb())
    return b


# ───── приложения ─────
DEMO = ["Browser", "Calendar", "Calculator", "Camera", "Clock", "Contacts", "Files", "Gallery", "Mail",
        "Maps", "Messages", "Music", "Notes", "Phone", "Photos", "Settings", "Weather", "Video"]
ANDROID = platform == "android"


def act():
    return autoclass("org.kivy.android.PythonActivity").mActivity


def scan_apps():
    out = []
    if ANDROID:
        try:
            a = act()
            pm = a.getPackageManager()
            Intent = autoclass("android.content.Intent")
            i = Intent(Intent.ACTION_MAIN)
            i.addCategory(Intent.CATEGORY_LAUNCHER)
            for ri in pm.queryIntentActivities(i, 0).toArray():
                p = ri.activityInfo.packageName
                if p != a.getPackageName():
                    out.append(dict(id=p, name=str(ri.loadLabel(pm).toString()), pkg=p))
        except Exception:
            out = []
    if not out:
        out = [dict(id="demo:" + n, name=n, pkg=None) for n in DEMO]
    seen, res = set(), []
    for a in sorted(out, key=lambda x: x["name"].lower()):
        if a["id"] not in seen:
            seen.add(a["id"])
            res.append(a)
    return res


_tex = {}


def icon_tex(a):
    p = a["pkg"]
    if not p or not ANDROID:
        return None
    if p in _tex:
        return _tex[p]
    t = None
    try:
        Bitmap = autoclass("android.graphics.Bitmap")
        d = act().getPackageManager().getApplicationIcon(p)
        bmp = Bitmap.createBitmap(96, 96, Bitmap.Config.ARGB_8888)
        d.setBounds(0, 0, 96, 96)
        d.draw(autoclass("android.graphics.Canvas")(bmp))
        s = autoclass("java.io.ByteArrayOutputStream")()
        bmp.compress(Bitmap.CompressFormat.PNG, 100, s)
        t = CoreImage(BytesIO(bytes(b & 0xFF for b in s.toByteArray())), ext="png").texture
    except Exception:
        pass
    _tex[p] = t
    return t


def launch(a):
    if a["pkg"] and ANDROID:
        it = act().getPackageManager().getLaunchIntentForPackage(a["pkg"])
        if it:
            act().startActivity(it)


ACCENTS = ["#4F7CFF", "#6750A4", "#B3261E", "#E8710A", "#2E7D32", "#00897B", "#C2185B", "#795548"]
SHAPES = {"circle": .5, "squircle": .36, "round": .22, "square": .08}
DEF = dict(theme="dark", seed=ACCENTS[0], cols=4, rows=5, icon=56, shape="squircle", clock=True,
           labels=True, search=True, home=None, dock=None, hidden=[])


# ───── виджеты ─────
class Glyph(FloatLayout):
    def __init__(self, L, app, **kw):
        super().__init__(**kw)
        self.L, self.app = L, app
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        self.canvas.before.clear()
        self.clear_widgets()
        if self.width < 2:
            return
        L = self.L
        sz = min(self.width, self.height, dp(L.cfg["icon"]))
        x, y = self.center_x - sz / 2, self.center_y - sz / 2
        tex = icon_tex(self.app)
        with self.canvas.before:
            if tex:
                Color(1, 1, 1, 1)
                Rectangle(texture=tex, pos=(x, y), size=(sz, sz))
                return
            h = (zlib.crc32(self.app["name"].encode()) % 360) / 360.0
            dark = L.cfg["theme"] == "dark"
            bg, fg = tone(h, .55, .32 if dark else .82), tone(h, .65, .88 if dark else .26)
            Color(*hx(bg))
            RoundedRectangle(pos=(x, y), size=(sz, sz), radius=[sz * SHAPES[L.cfg["shape"]]])
        m = re.search(r"\w", self.app["name"], re.UNICODE)
        self.add_widget(Label(text=(m.group(0) if m else "?").upper(), bold=True,
                              font_size=sz * .42, color=hx(fg)))


class Tile(BoxLayout):
    def __init__(self, L, app, tap, long, labels=True, **kw):
        super().__init__(orientation="vertical", padding=dp(3), **kw)
        self.tap, self.long, self._job = tap, long, None
        self.add_widget(Glyph(L, app))
        if labels:
            lb = Label(text=app["name"], font_size=sp(11), size_hint_y=None, height=dp(20),
                       color=hx(L.th["on_surface"]), shorten=True, shorten_from="right")
            lb.bind(size=lambda w, v: setattr(w, "text_size", (v[0], None)))
            self.add_widget(lb)

    def on_touch_down(self, t):
        if not self.collide_point(*t.pos):
            return False
        t.grab(self)
        self.fired = False
        self._job = Clock.schedule_once(self._lp, .5)
        return True

    def _lp(self, *_):
        self.fired = True
        self.long()

    def on_touch_move(self, t):
        if t.grab_current is self and self._job and (abs(t.x - t.ox) > dp(10) or abs(t.y - t.oy) > dp(10)):
            self._job.cancel()
            self._job = None
        return t.grab_current is self

    def on_touch_up(self, t):
        if t.grab_current is self:
            t.ungrab(self)
            if self._job:
                self._job.cancel()
                self._job = None
                if not self.fired:
                    self.tap()
            return True
        return False


class Launcher(FloatLayout):
    def __init__(self, path, **kw):
        super().__init__(**kw)
        self.path, self.cfg = path, json.loads(json.dumps(DEF))
        try:
            with open(path, encoding="utf-8") as f:
                self.cfg.update(json.load(f))
        except Exception:
            pass
        self.apps = scan_apps()
        self.by = {a["id"]: a for a in self.apps}
        self.defaults()
        self.bg = None
        self.bind(pos=self.fit, size=self.fit)
        self.build()
        Clock.schedule_interval(self.tick, 1)
        Window.bind(on_keyboard=lambda w, k, *a: k == 27)  # «назад» не закрывает лаунчер

    # данные
    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False)
        except Exception:
            pass

    def defaults(self):
        c = self.cfg
        if c["home"] is None or c["dock"] is None:
            pri = ["phone", "browser", "chrome", "firefox", "messages", "camera", "mail", "files", "music", "settings"]
            rank = lambda a: next((i for i, k in enumerate(pri) if k in a["name"].lower()), 99)
            r = sorted(self.apps, key=rank)
            c["dock"], c["home"] = [a["id"] for a in r[:4]], [a["id"] for a in r[4:16]]
        ok = lambda l: [i for i in l if i in self.by]
        c["home"], c["dock"], c["hidden"] = ok(c["home"]), ok(c["dock"]), ok(c["hidden"])

    @property
    def th(self):
        return make_theme(self.cfg["seed"], self.cfg["theme"] == "dark")

    def fit(self, *_):
        if self.bg:
            self.bg.pos, self.bg.size = self.pos, self.size

    # главный экран
    def build(self):
        self.clear_widgets()
        th, c = self.th, self.cfg
        Window.clearcolor = hx(th["bg"])
        self.canvas.before.clear()
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self.bg = Rectangle(texture=gradient(th["wp"]), pos=self.pos, size=self.size)
        box = BoxLayout(orientation="vertical", padding=[dp(10), dp(30), dp(10), dp(14)], spacing=dp(8))
        self.clk = None
        if c["clock"]:
            self.clk = Label(text="", markup=True, halign="left", valign="middle", color=hx(th["on_surface"]),
                             size_hint_y=None, height=dp(140))
            self.clk.bind(size=lambda w, v: setattr(w, "text_size", v))
            box.add_widget(self.clk)
            self.tick()
        car = Carousel(direction="right", loop=False)
        per = c["cols"] * c["rows"]
        ids = c["home"]
        for p in range(max(1, -(-len(ids) // per))):
            g = GridLayout(cols=c["cols"], rows=c["rows"])
            for aid in ids[p * per:(p + 1) * per]:
                a = self.by[aid]
                g.add_widget(Tile(self, a, lambda a=a: launch(a), lambda a=a: self.menu(
                    [(tr("Убрать с экрана", "Remove"), lambda: self.remove(a["id"])),
                     (tr("Скрыть", "Hide"), lambda: self.hide(a["id"]))]), c["labels"]))
            car.add_widget(g)
        box.add_widget(car)
        dock = BoxLayout(size_hint_y=None, height=dp(84), padding=dp(8))
        pill(dock, th["surface_hi"], dp(32))
        for aid in c["dock"][:4]:
            a = self.by[aid]
            dock.add_widget(Tile(self, a, lambda a=a: launch(a), lambda a=a: self.menu(
                [(tr("Убрать из дока", "Remove"), lambda: self.remove(a["id"])),
                 (tr("Скрыть", "Hide"), lambda: self.hide(a["id"]))]), False))
        box.add_widget(dock)
        if c["search"]:
            box.add_widget(btn(tr("Поиск приложений", "Search apps"), self.drawer, th["surface_top"],
                               th["on_variant"], dp(26), size_hint_y=None, height=dp(52)))
        self.add_widget(box)

    def tick(self, *_):
        if self.clk:
            n = time.localtime()
            self.clk.text = "[size=%d]%s[/size]\n[size=%d]%s, %d %s[/size]" % (
                int(sp(54)), time.strftime("%H:%M", n), int(sp(14)), DAYS[n.tm_wday], n.tm_mday, MONTHS[n.tm_mon - 1])

    # шторка приложений
    def drawer(self):
        th, c = self.th, self.cfg
        mv = ModalView(size_hint=(1, 1), background="", background_color=hx(th["bg"]), overlay_color=(0, 0, 0, 0))
        root = BoxLayout(orientation="vertical", padding=[dp(12), dp(30), dp(12), dp(8)], spacing=dp(8))
        ti = TextInput(hint_text=tr("Поиск приложений", "Search apps"), multiline=False, size_hint_y=None,
                       height=dp(52), padding=[dp(18), dp(15)], background_normal="", background_active="",
                       background_color=hx(th["surface_top"]), foreground_color=hx(th["on_surface"]),
                       hint_text_color=hx(th["on_variant"]), cursor_color=hx(th["primary"]))
        sv = ScrollView()

        def fill(*_):
            q = ti.text.strip().lower()
            vis = [a for a in self.apps if a["id"] not in c["hidden"]]
            apps = sorted([a for a in vis if q in a["name"].lower()],
                          key=lambda a: not a["name"].lower().startswith(q))
            g = GridLayout(cols=c["cols"], size_hint_y=None, row_default_height=dp(c["icon"] + 34),
                           row_force_default=True)
            g.bind(minimum_height=g.setter("height"))
            for a in apps:
                g.add_widget(Tile(self, a, lambda a=a: (mv.dismiss(), launch(a)), lambda a=a: self.menu(
                    [(tr("На главный экран", "Add to home"), lambda: (mv.dismiss(), self.to_home(a["id"]))),
                     (tr("В док", "Add to dock"), lambda: (mv.dismiss(), self.to_dock(a["id"]))),
                     (tr("Скрыть", "Hide"), lambda: (mv.dismiss(), self.hide(a["id"])))]), True))
            sv.clear_widgets()
            sv.add_widget(g)
        ti.bind(text=fill)
        fill()
        root.add_widget(ti)
        root.add_widget(sv)
        mv.add_widget(root)
        mv.open()

    def menu(self, items):
        th = self.th
        mv = ModalView(size_hint=(.72, None), height=dp(54 * len(items) + 16), background="",
                       background_color=hx(th["surface_top"]), overlay_color=(0, 0, 0, .45))
        b = BoxLayout(orientation="vertical", padding=dp(8))
        for lab, cb in items:
            b.add_widget(btn(lab, lambda cb=cb: (mv.dismiss(), cb()), th["surface_top"], th["on_surface"]))
        mv.add_widget(b)
        mv.open()

    # действия
    def commit(self):
        self.save()
        self.build()

    def remove(self, aid):
        for k in ("home", "dock"):
            self.cfg[k] = [i for i in self.cfg[k] if i != aid]
        self.commit()

    def hide(self, aid):
        self.cfg["hidden"].append(aid)
        self.remove(aid)

    def to_home(self, aid):
        for k in ("home", "dock"):
            self.cfg[k] = [i for i in self.cfg[k] if i != aid]
        self.cfg["home"].append(aid)
        self.commit()

    def to_dock(self, aid):
        self.remove(aid)
        if len(self.cfg["dock"]) >= 4:
            self.cfg["home"].append(self.cfg["dock"].pop(0))
        self.cfg["dock"].append(aid)
        self.commit()

    # настройки (долгое нажатие по пустому месту / кнопка внизу шторки)
    def settings(self):
        mv = ModalView(size_hint=(1, 1), background="", overlay_color=(0, 0, 0, 0))
        sv = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(16), dp(34), dp(16), dp(20)], spacing=dp(8))
        col.bind(minimum_height=col.setter("height"))
        sv.add_widget(col)
        mv.add_widget(sv)
        mv.bind(on_dismiss=lambda *_: self.commit())

        def setv(k, v):
            self.cfg[k] = v
            render()

        def render():
            th, c = self.th, self.cfg
            mv.background_color = hx(th["bg"])
            col.clear_widgets()

            def head(t):
                l = Label(text=t.upper(), bold=True, color=hx(th["primary"]), size_hint_y=None, height=dp(34),
                          halign="left")
                l.bind(size=lambda w, v: setattr(w, "text_size", v))
                col.add_widget(l)

            def chips(opts, cur, key):
                r = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
                for v, lab in opts:
                    s = v == cur
                    r.add_widget(btn(lab, lambda v=v: setv(key, v), th["container"] if s else th["surface_hi"],
                                     th["on_container"] if s else th["on_surface"]))
                col.add_widget(r)

            on_off = [(True, tr("Вкл", "On")), (False, tr("Выкл", "Off"))]
            head(tr("Тема", "Theme"))
            chips([("dark", tr("Тёмная", "Dark")), ("light", tr("Светлая", "Light"))], c["theme"], "theme")
            head(tr("Акцентный цвет", "Accent"))
            for rowc in (ACCENTS[:4], ACCENTS[4:]):
                r = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
                for a in rowc:
                    r.add_widget(btn("OK" if a == c["seed"] else "", lambda a=a: setv("seed", a), a, "#ffffff"))
                col.add_widget(r)
            head(tr("Столбцов", "Columns"))
            chips([(i, str(i)) for i in (3, 4, 5, 6)], c["cols"], "cols")
            head(tr("Строк", "Rows"))
            chips([(i, str(i)) for i in (3, 4, 5, 6, 7)], c["rows"], "rows")
            head(tr("Размер иконок", "Icon size"))
            chips([(i, str(i)) for i in (40, 48, 56, 64, 72)], c["icon"], "icon")
            head(tr("Форма иконок", "Icon shape"))
            chips([("circle", tr("Круг", "Circle")), ("squircle", tr("Сквиркл", "Squircle")),
                   ("round", tr("Скругл.", "Round")), ("square", tr("Квадрат", "Square"))], c["shape"], "shape")
            head(tr("Виджет часов", "Clock"))
            chips(on_off, c["clock"], "clock")
            head(tr("Подписи", "Labels"))
            chips(on_off, c["labels"], "labels")
            head(tr("Строка поиска", "Search bar"))
            chips(on_off, c["search"], "search")
            head(tr("Скрытые приложения", "Hidden apps"))
            for h in c["hidden"]:
                a = self.by.get(h)
                if a:
                    col.add_widget(btn(a["name"] + "  —  " + tr("показать", "show"),
                                       lambda h=h: (c["hidden"].remove(h), render()), th["surface_hi"],
                                       th["on_surface"], size_hint_y=None, height=dp(44)))
            col.add_widget(btn(tr("Сбросить главный экран", "Reset home layout"),
                               lambda: (c.update(home=None, dock=None), self.defaults(), render()),
                               th["surface_top"], th["on_surface"], size_hint_y=None, height=dp(48)))
        render()
        mv.open()

    def on_touch_down(self, t):
        t.ud["long"] = Clock.schedule_once(lambda *_: self.settings(), .8)
        return super().on_touch_down(t)

    def on_touch_move(self, t):
        j = t.ud.get("long")
        if j and (abs(t.x - t.ox) > dp(10) or abs(t.y - t.oy) > dp(10)):
            j.cancel()
        return super().on_touch_move(t)

    def on_touch_up(self, t):
        j = t.ud.get("long")
        if j:
            j.cancel()
        dy, dx = t.y - t.oy, t.x - t.ox
        if dy > dp(90) and abs(dx) < dy * .6:  # свайп вверх
            self.drawer()
        return super().on_touch_up(t)


class PrismLauncher(App):
    title = "Prism Launcher"

    def build(self):
        return Launcher(os.path.join(self.user_data_dir, "config.json"))


if __name__ == "__main__":
    PrismLauncher().run()
