import os
from kivy.config import Config
Config.set('graphics', 'width', '360')
Config.set('graphics', 'height', '760')
Config.set('input', 'mouse', 'mouse,multitouch_on_demand')

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.uix.camera import Camera
from kivy.uix.switch import Switch
from kivy.uix.stencilview import StencilView
from kivy.uix.modalview import ModalView
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.properties import (
    NumericProperty, ListProperty, BooleanProperty,
    StringProperty, ObjectProperty
)
from kivy.graphics import Color, RoundedRectangle, Ellipse, Rectangle, Line
from kivy.storage.jsonstore import JsonStore
from kivy.utils import platform
from kivy.metrics import dp, sp
import time

# Запрос разрешений для Android
if platform == 'android':
    from android.permissions import request_permissions, Permission
    request_permissions([Permission.CAMERA, Permission.WRITE_EXTERNAL_STORAGE, Permission.READ_EXTERNAL_STORAGE])

Window.clearcolor = (0, 0, 0, 1)


class ZoomContainer(StencilView):
    scale = NumericProperty(1.0)
    inner = ObjectProperty(None)

    def __init__(self, inner_widget, **kw):
        super().__init__(**kw)
        self.inner = inner_widget
        self.add_widget(inner_widget)
        self.bind(pos=self._update, size=self._update, scale=self._update)

    def _update(self, *a):
        if not self.inner:
            return
        w, h = self.width * self.scale, self.height * self.scale
        self.inner.size = (w, h)
        self.inner.pos = (self.center_x - w / 2, self.center_y - h / 2)


class FlashOverlay(Widget):
    opacity = NumericProperty(0)
    tint = ListProperty([1, 1, 1, 1])

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas:
            self._c = Color(1, 1, 1, 0)
            self._r = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._u, size=self._u, opacity=self._u, tint=self._u)

    def _u(self, *a):
        self._c.rgba = (self.tint[0], self.tint[1], self.tint[2], self.opacity)
        self._r.pos = self.pos
        self._r.size = self.size


class RoundButton(ButtonBehavior, Widget):
    text = StringProperty("")
    bg_color = ListProperty([0.2, 0.2, 0.2, 0.7])
    fg_color = ListProperty([1, 1, 1, 1])
    font_size = NumericProperty(sp(14))

    def __init__(self, **kw):
        super().__init__(**kw)
        self.size_hint = (None, None)
        with self.canvas:
            self._bg = Color(*self.bg_color)
            self._circle = Ellipse(pos=self.pos, size=self.size)
        self._lbl = Label(text=self.text, color=self.fg_color,
                          bold=True, font_size=self.font_size)
        self.add_widget(self._lbl)
        self.bind(pos=self._u, size=self._u, text=self._u,
                  bg_color=self._u, fg_color=self._u)

    def _u(self, *a):
        self._circle.pos = self.pos
        self._circle.size = self.size
        self._lbl.pos = self.pos
        self._lbl.size = self.size
        self._lbl.text = self.text
        self._lbl.color = self.fg_color
        self._bg.rgba = self.bg_color


class ZoomButton(ButtonBehavior, Widget):
    level = NumericProperty(1.0)
    active = BooleanProperty(False)

    def __init__(self, level, **kw):
        super().__init__(**kw)
        self.level = level
        self.size_hint = (None, None)
        self.size = (dp(44), dp(44))
        with self.canvas:
            self._bg = Color(0.3, 0.3, 0.3, 0.55)
            self._circle = Ellipse(pos=self.pos, size=self.size)
        self._lbl = Label(text=f"{level:g}x", color=(1, 1, 1, 1),
                          bold=True, font_size=sp(11))
        self.add_widget(self._lbl)
        self.bind(pos=self._u, size=self._u, active=self._u)

    def _u(self, *a):
        self._circle.pos = self.pos
        self._circle.size = self.size
        self._lbl.pos = self.pos
        self._lbl.size = self.size
        self._lbl.text = f"{self.level:g}x"
        if self.active:
            self._bg.rgba = (1, 1, 1, 0.95)
            self._lbl.color = (0.05, 0.05, 0.05, 1)
        else:
            self._bg.rgba = (0.3, 0.3, 0.3, 0.55)
            self._lbl.color = (1, 1, 1, 1)


class ShutterButton(ButtonBehavior, Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.size_hint = (None, None)
        self.size = (dp(78), dp(78))
        with self.canvas:
            Color(1, 1, 1, 0.95)
            self._ring = Line(width=dp(3))
            Color(1, 1, 1, 1)
            self._fill = Ellipse()
        self.bind(pos=self._u, size=self._u)

    def _u(self, *a):
        r = min(self.width, self.height) / 2
        self._ring.circle = (self.center_x, self.center_y, r - dp(4))
        inset = dp(8)
        self._fill.pos = (self.x + inset, self.y + inset)
        self._fill.size = (self.width - inset * 2, self.height - inset * 2)


class SettingsView(ModalView):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.size_hint = (0.92, 0.88)
        self.background_color = (0, 0, 0, 0.55)
        self.background = ''

        root = FloatLayout()
        with root.canvas.before:
            Color(0.09, 0.09, 0.10, 1)
            self._bg = RoundedRectangle(pos=root.pos, size=root.size, radius=[dp(20)])
        root.bind(pos=lambda *a: setattr(self._bg, 'pos', root.pos),
                  size=lambda *a: setattr(self._bg, 'size', root.size))

        header = BoxLayout(size_hint=(1, None), height=dp(56),
                           pos_hint={'top': 1}, padding=[dp(16), 0])
        title = Label(text='Настройки', font_size=sp(20), bold=True,
                      halign='left', valign='middle')
        title.bind(size=title.setter('text_size'))
        close_btn = RoundButton(text='✕', size=(dp(36), dp(36)),
                                bg_color=[0.2, 0.2, 0.2, 0.85])
        close_btn.bind(on_release=lambda *_: self.dismiss())
        header.add_widget(title)
        header.add_widget(close_btn)
        root.add_widget(header)

        sv = ScrollView(size_hint=(1, 1), pos_hint={'y': 0})
        body = BoxLayout(orientation='vertical', padding=dp(16),
                         spacing=dp(14), size_hint_y=None)
        body.bind(minimum_height=body.setter('height'))

        body.add_widget(self._section_title('Уровни зума'))
        current_levels = app.get_setting('zoom_levels') or [0.5, 1.0, 2.0]
        for lvl in [0.5, 1.0, 2.0, 3.0, 5.0]:
            row = self._row(f"{lvl:g}x")
            sw = Switch(active=lvl in current_levels)
            sw.bind(active=lambda inst, val, l=lvl: self._on_zoom_toggle(l, val))
            row.add_widget(sw)
            body.add_widget(row)

        body.add_widget(self._section_title('Отображение'))
        for key, label in [('grid', 'Сетка'), ('sound', 'Звук затвора')]:
            row = self._row(label)
            sw = Switch(active=app.get_setting(key, key == 'sound'))
            sw.bind(active=lambda inst, val, k=key: app.set_setting(k, val))
            row.add_widget(sw)
            body.add_widget(row)

        body.add_widget(self._section_title('О программе'))
        info = Label(
            text=('iOS Camera (Python/Kivy)\n'
                  '• Анимации зума — визуальные\n'
                  '• 0.5x — имитация смены сенсора'),
            font_size=sp(12), color=(0.7, 0.7, 0.7, 1),
            halign='left', valign='middle'
        )
        info.bind(size=info.setter('text_size'))
        body.add_widget(info)

        sv.add_widget(body)
        root.add_widget(sv)
        self.add_widget(root)

    def _section_title(self, text):
        lbl = Label(text=text.upper(), font_size=sp(11), bold=True,
                    color=(0.6, 0.6, 0.65, 1), size_hint_y=None,
                    height=dp(24), halign='left', valign='middle')
        lbl.bind(size=lbl.setter('text_size'))
        return lbl

    def _row(self, label_text):
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        lbl = Label(text=label_text, font_size=sp(15),
                    halign='left', valign='middle')
        lbl.bind(size=lbl.setter('text_size'))
        row.add_widget(lbl)
        return row

    def _on_zoom_toggle(self, level, active):
        levels = list(self.app.get_setting('zoom_levels') or [0.5, 1.0, 2.0])
        if active and level not in levels:
            levels.append(level)
            levels.sort()
        elif not active and level in levels:
            levels.remove(level)
        if not levels:
            levels = [1.0]
        self.app.set_setting('zoom_levels', levels)


class CameraScreen(Screen):
    current_level = NumericProperty(1.0)
    flash_on = BooleanProperty(False)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._zoom_buttons = []
        self._build_ui()
        Clock.schedule_once(self._rebuild_zoom_buttons, 0.1)

    def _build_ui(self):
        root = FloatLayout()

        try:
            # Убрали жесткое разрешение, отдаем на откуп дефолтному
            self.camera = Camera(play=True)
        except Exception as e:
            print(f"Camera init failed: {e}")
            self.camera = Label(text='Камера недоступна', color=(0.4, 0.4, 0.4, 1))
            
        self.zoom_container = ZoomContainer(self.camera, size_hint=(1, 1))
        root.add_widget(self.zoom_container)

        self.flash_overlay = FlashOverlay(size_hint=(1, 1))
        root.add_widget(self.flash_overlay)

        top = BoxLayout(size_hint=(1, None), height=dp(60),
                        pos_hint={'top': 1}, padding=[dp(16), dp(8)])
        top.add_widget(Widget())
        settings_btn = RoundButton(text='⚙', size=(dp(42), dp(42)),
                                    bg_color=[0, 0, 0, 0.4],
                                    font_size=sp(18))
        settings_btn.bind(on_release=lambda *_: self.open_settings())
        top.add_widget(settings_btn)
        root.add_widget(top)

        self.zoom_bar = BoxLayout(
            orientation='horizontal', spacing=dp(10),
            size_hint=(None, None), height=dp(48),
            pos_hint={'center_x': 0.5, 'y': 0.16}
        )
        root.add_widget(self.zoom_bar)

        bottom = FloatLayout(size_hint=(1, None), height=dp(150),
                             pos_hint={'x': 0, 'y': 0})

        shutter = ShutterButton()
        shutter.pos_hint = {'center_x': 0.5, 'center_y': 0.55}
        shutter.bind(on_release=self._capture)
        bottom.add_widget(shutter)

        switch_btn = RoundButton(text='⟳', size=(dp(50), dp(50)),
                                  bg_color=[0, 0, 0, 0.4],
                                  font_size=sp(20))
        switch_btn.pos_hint = {'right': 0.92, 'center_y': 0.55}
        switch_btn.bind(on_release=self._switch_camera)
        bottom.add_widget(switch_btn)

        root.add_widget(bottom)
        self.add_widget(root)

    def _rebuild_zoom_buttons(self, *a):
        self.zoom_bar.clear_widgets()
        self._zoom_buttons.clear()
        levels = self.app.get_setting('zoom_levels') or [0.5, 1.0, 2.0]
        for lvl in levels:
            btn = ZoomButton(level=lvl)
            btn.bind(on_release=lambda b: self._on_zoom_tap(b))
            self._zoom_buttons.append(btn)
            self.zoom_bar.add_widget(btn)

        self.zoom_bar.width = len(levels) * dp(44) + (len(levels) - 1) * dp(10)

        if 1.0 in levels:
            self._set_active_level(1.0)
            self.current_level = 1.0
        elif levels:
            self._set_active_level(levels[0])
            self.current_level = levels[0]

    def _set_active_level(self, level):
        for b in self._zoom_buttons:
            b.active = abs(b.level - level) < 0.01

    def _on_zoom_tap(self, btn):
        new = btn.level
        old = self.current_level
        if abs(new - old) < 0.01:
            return

        self.current_level = new
        self._set_active_level(new)

        sensor_switch = (
            (old < 1.0) != (new < 1.0)
            or abs(old - 0.5) < 0.01
            or abs(new - 0.5) < 0.01
        )

        if sensor_switch:
            self._sensor_switch_animation(new)
        else:
            Animation(scale=new, duration=0.35,
                      t='out_quart').start(self.zoom_container)

    def _sensor_switch_animation(self, target_level):
        new_scale = 1.0 if target_level <= 0.5 else target_level
        Animation.cancel_all(self.zoom_container)
        self.flash_overlay.opacity = 0
        Animation(opacity=0.65, duration=0.12).start(self.flash_overlay)

        def _do_switch(*a):
            Animation(scale=new_scale, duration=0.18,
                      t='out_quad').start(self.zoom_container)
            Animation(opacity=0, duration=0.30,
                      t='out_quad').start(self.flash_overlay)

        Clock.schedule_once(_do_switch, 0.12)

    def _switch_camera(self, *a):
        try:
            self.camera.index = 1 - self.camera.index
        except Exception:
            pass

    def _trigger_flash(self):
        self.flash_overlay.tint = [1, 1, 1, 1]
        self.flash_overlay.opacity = 0
        Animation(opacity=0.75, duration=0.05).start(self.flash_overlay)
        Clock.schedule_once(
            lambda *a: Animation(opacity=0, duration=0.25).start(self.flash_overlay),
            0.05
        )

    def _capture(self, *a):
        self._trigger_flash()
        tex = getattr(self.camera, 'texture', None)
        if tex is None:
            return
        try:
            os.makedirs(self.app.photos_dir, exist_ok=True)
            name = f"IMG_{int(time.time() * 1000)}.png"
            path = os.path.join(self.app.photos_dir, name)
            tex.save(path)
        except Exception as e:
            print(f"Ошибка сохранения: {e}")

    def open_settings(self):
        SettingsView(self.app).open()


class IOSCameraApp(App):
    def build(self):
        self.store = JsonStore(self._store_path())
        self.photos_dir = self._photos_dir()

        sm = ScreenManager()
        self.camera_screen = CameraScreen(name='camera')
        sm.add_widget(self.camera_screen)
        return sm

    def _store_path(self):
        if platform == 'android':
            try:
                from android.storage import app_storage_path
                return os.path.join(app_storage_path(), 'settings.json')
            except Exception:
                pass
        return 'settings.json'

    def _photos_dir(self):
        if platform == 'android':
            try:
                from android.storage import primary_external_storage_path
                return os.path.join(primary_external_storage_path(), 'DCIM', 'IOSCamera')
            except Exception:
                pass
        return 'photos'

    def get_setting(self, key, default=None):
        if self.store.exists('settings'):
            data = self.store.get('settings')
            if key in data and data[key] is not None:
                return data[key]
        return default

    def set_setting(self, key, value):
        data = dict(self.store.get('settings')) if self.store.exists('settings') else {}
        data[key] = value
        self.store.put('settings', **data)
        if key == 'zoom_levels':
            self.camera_screen._rebuild_zoom_buttons()


if __name__ == '__main__':
    IOSCameraApp().run()
