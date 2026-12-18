[app]
title = تعمیرات موبایل (مدیر)
package.name = mobilerepairbookowner
package.domain = org.mrbook
source.dir = .
source.include_exts = py,zip,png
version = 1.0
requirements = python3,pyjnius,android
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
android.permissions = INTERNET
android.api = 33
android.minapi = 29
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True
p4a.bootstrap = webview
p4a.port = 5000

[buildozer]
log_level = 2
warn_on_root = 0
