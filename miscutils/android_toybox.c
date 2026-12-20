/* Additional Android commands from AOSP Toybox. Licensed under GPLv2. */
//config:config ANDROID_TOYBOX
//config:	bool "Additional Android Toybox commands"
//config:	default n
//config:	depends on STATIC && !SELINUX
//config:	help
//config:	Build with scripts/build-android.sh and the Android NDK. Use
//config:	Toybox for Android SELinux commands without changing the options
//config:	of existing BusyBox applets.

//kbuild:lib-$(CONFIG_ANDROID_TOYBOX) += android_toybox.o

//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(:, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(acpi, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(chcon, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(dhcp, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(file, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(fmt, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(getconf, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(getenforce, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(gpiodetect, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(gpiofind, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(gpioget, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(gpioinfo, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(gpioset, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(help, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(iconv, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(iorenice, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(iotop, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(load_policy, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(log, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(memeater, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(nbd_client, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(prlimit, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(readelf, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(restorecon, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(runcon, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(sendevent, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(setenforce, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(sha224sum, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(toybox, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(uclampset, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))
//applet:IF_ANDROID_TOYBOX(APPLET_ODDNAME(ulimit, android_toybox, BB_DIR_USR_BIN, BB_SUID_DROP, android_toybox))

//usage:#define android_toybox_trivial_usage "--help"
//usage:#define android_toybox_full_usage ""

#include "libbb.h"

extern int brutal_toybox_entry(int argc, char **argv);

int android_toybox_main(int argc, char **argv) MAIN_EXTERNALLY_VISIBLE;
int android_toybox_main(int argc, char **argv)
{
	argv[0] = (char *)applet_name;
	return brutal_toybox_entry(argc, argv);
}
