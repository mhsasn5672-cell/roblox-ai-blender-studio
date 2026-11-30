#!/usr/bin/env bash
set -e
sudo apt-get update -qq
sudo apt-get install -y -qq ffmpeg xvfb curl xz-utils mesa-utils python3-pil python3-numpy libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6 libice6 libfontconfig1 libx11-6 libxext6 libgl1-mesa-dri
sudo mkdir -p /opt/blender
sudo chown -R "$USER":"$(id -gn)" /opt/blender
