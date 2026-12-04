[app]
title = Prism Launcher
package.name = prismlauncher
package.domain = org.prism
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0,pyjnius,android
p4a.branch = v2024.01.21
orientation = portrait
fullscreen = 0
android.permissions = QUERY_ALL_PACKAGES
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
android.manifest.launch_mode = singleTask
android.manifest.intent_filters = intent_filters.xml

[buildozer]
log_level = 2
warn_on_root = 1
