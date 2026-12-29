#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
export MONO_PATH="${SE_BIN64:-$HOME/.steam/steam/steamapps/common/SpaceEngineers/Bin64}"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/CheckEngine.exe"; rmdir "$tmp"' EXIT
mcs -lib:"$MONO_PATH" -r:Sandbox.Game.dll,Sandbox.Common.dll,VRage.Render.dll,VRage.dll,VRage.Library.dll,VRage.Math.dll,VRage.Game.dll \
    -r:/usr/lib/mono/4.5/Facades/netstandard.dll -out:"$tmp/CheckEngine.exe" tools/CheckEngine.cs
mono "$tmp/CheckEngine.exe"
