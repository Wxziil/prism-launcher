[app]
title = iOS Camera
package.name = ioscamera
package.domain = org.example
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0.0

# Только необходимые библиотеки. Никаких жестких версий Python.
requirements = python3,kivy==2.3.0,plyer,pyjnius,android

orientation = portrait
fullscreen = 1
android.permissions = CAMERA, WRITE_EXTERNAL_STORAGE, READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 24
# Собираем только под 64-битные телефоны (это в 2 раза быстрее)
android.archs = arm64-v8a
android.accept_sdk_license = True

# ЭТА СЕКЦИЯ РЕШАЕТ ОШИБКУ EOFError
[buildozer]
warn_on_root = 0
