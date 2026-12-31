#!/system/bin/sh
# Sourced by the Magisk / KernelSU Next module installer.
[ -n "$MODPATH" ] && [ -f "$MODPATH/module.prop" ] || abort "! Missing module directory"

case "$(getprop ro.product.cpu.abi)" in
    arm64-v8a)   binary=busybox8 ;;
    armeabi-v7a) binary=busybox7 ;;
    x86_64)      binary=busybox64 ;;
    x86)         binary=busybox86 ;;
    *) abort "! Unsupported device ABI" ;;
esac

if [ ! -d /data/adb/modules/busybox-brutal ]; then
    [ ! -d /data/adb/modules/busybox-ndk ] || abort "! Uninstall busybox-ndk and reboot first"
    for path in /system/xbin/busybox /system/bin/busybox /vendor/bin/busybox; do
        [ ! -e "$path" ] || abort "! Existing BusyBox found at $path"
    done
fi

src="$MODPATH/system/xbin"
dest=/system/xbin
[ -d "$dest" ] || dest=/system/bin
mkdir -p "$MODPATH$dest" || abort "! Cannot create $dest"
bb="$MODPATH$dest/busybox"
mv "$src/$binary" "$bb" || abort "! Missing $binary"
rm -f "$src/busybox7" "$src/busybox8" "$src/busybox86" "$src/busybox64"
if [ "$dest" = /system/bin ]; then
    rmdir "$src" || abort "! Unexpected files in xbin"
fi
set_perm "$bb" 0 0 0755

# Use relative links so that they survive the modules_update directory rename.
applets=$("$bb" --list) || abort "! Cannot run $binary"
[ -n "$applets" ] || abort "! Empty applet list"
while IFS= read -r applet; do
    # These shell builtins work through BusyBox. Their link names can
    # prevent KernelSU from mounting the module overlay.
    case "$applet" in ''|busybox|su|toybox|:|'[['|*/*|.|..) continue ;; esac
    if [ "$dest" = /system/bin ] && { [ -e "$dest/$applet" ] || [ -L "$dest/$applet" ]; }; then
        continue
    fi
    ln -s busybox "$MODPATH$dest/$applet" || abort "! Cannot link $applet"
done <<EOF
$applets
EOF
ui_print "- Installed $binary in $dest. Reboot to activate."
