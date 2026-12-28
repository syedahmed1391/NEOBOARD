[app]
title = NEOBOARD
package.name = neoboard
package.domain = org.neoboard
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3,kivy==2.3.0,pyjnius,android
orientation = landscape
fullscreen = 1
android.add_src = java
android.permissions = BLUETOOTH,BLUETOOTH_ADMIN,BLUETOOTH_CONNECT,BLUETOOTH_ADVERTISE,VIBRATE
android.api = 33
android.minapi = 28
android.archs = arm64-v8a,armeabi-v7a
android.accept_sdk_license = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
