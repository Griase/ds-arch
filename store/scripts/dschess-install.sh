#!/bin/sh
# Runs inside Arch: installs what DS Chess needs. GNU Chess is the bot, pycairo draws the board, python-chess knows the rules.
set -e
echo "Installing GNU Chess and the board drawing library..."
pacman -S --noconfirm --needed gnuchess python-cairo python-pip
echo "Installing the chess rules library..."
mkdir -p /usr/local/lib/dschess-deps
python3 -m pip install --break-system-packages --quiet --upgrade --target /usr/local/lib/dschess-deps chess==2.1.0
python3 -c "import sys; sys.path.insert(0, '/usr/local/lib/dschess-deps'); import chess; print('python-chess', chess.__version__)"
echo "Done. Open DS Chess from the menu or the store."
