#!/bin/sh
# Recompile le bootloader Windows de PyInstaller depuis ses sources
# (Linux + mingw-w64). Un bootloader recompilé n'a pas la « signature »
# du bootloader standard, partagé par tous les exe PyInstaller y compris
# des logiciels malveillants : moins de faux positifs antivirus.
# La version DOIT être celle installée par construire_exe.bat.
set -e
VERSION=6.22.3
pip download --no-binary :all: --no-deps "pyinstaller==$VERSION"
tar xzf "pyinstaller-$VERSION.tar.gz"
cd "pyinstaller-$VERSION/bootloader"
CC=x86_64-w64-mingw32-gcc python3 ./waf all --target-arch=64bit
cp ../PyInstaller/bootloader/Windows-64bit-intel/*.exe ../../
cd ../.. && sha256sum *.exe > SHA256SUMS.txt
