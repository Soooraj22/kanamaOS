#!/bin/sh
# Wayland-first smooth rendering & Firefox Wayland acceleration
export MOZ_ENABLE_WAYLAND=1
export QT_QPA_PLATFORM="wayland;xcb"
export GDK_BACKEND="wayland,x11"
