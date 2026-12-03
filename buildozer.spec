[app]
title = Neon Rift II
package.name = neonrift2
package.domain = org.neonrift
source.dir = .
source.include_exts = py,json,txt
source.exclude_dirs = .git,.github,.buildozer,bin,__pycache__
version = 2.5.0
requirements = python3,pygame,sdl2
orientation = landscape
fullscreen = 1
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE
android.api = 35
android.minapi = 23
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.branch = v2026.05.09
p4a.bootstrap = sdl2
[buildozer]
log_level = 2
warn_on_root = 1
