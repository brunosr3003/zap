#!/bin/sh
# Monta o Zap.app e o Sessoes.app e põe em ~/Applications.
set -e; cd "$(dirname "$0")"; P="zap.py sessoes.py config.py nucleo.py servidor.py janela.py pesquisa.py"
for f in $P; do /usr/bin/python3 -c 'import sys;compile(open(sys.argv[1]).read(),sys.argv[1],"exec")' $f; done
/usr/bin/python3 -B test_nucleo.py
mkdir -p build ~/Applications; swiftc -O mic.swift -o mic & swiftc -O voz.swift -o voz & swiftc -O app.swift -o build/janela & wait
monta() { # nome arquivo motor id
A=build/$2.app; mkdir -p $A/Contents/MacOS $A/Contents/Resources; cp build/janela $A/Contents/MacOS/$2
cp mic voz $P janela.html sessoes.html README.md $A/Contents/Resources/
cat > $A/Contents/Info.plist <<X
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleName</key><string>$1</string><key>CFBundleExecutable</key><string>$2</string><key>CFBundleIdentifier</key><string>$4</string><key>ZapMotor</key><string>$3</string>
<key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>1.0</string><key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSMicrophoneUsageDescription</key><string>Para ouvir quando você chama e gravar o que você fala.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict></dict></plist>
X
codesign --force --deep -s - $A; rsync -a --delete $A/ ~/Applications/$2.app/; echo "instalado em ~/Applications/$2.app"; }
monta Zap Zap zap.py local.bruno.zap; monta "Sessões" Sessoes sessoes.py local.bruno.sessoes
