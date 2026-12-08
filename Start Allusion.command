#!/bin/bash
# Finder launches .command files in Terminal. Keep paths safe for spaces.
cd -- "$(dirname -- "$0")" || exit 1
printf '\nAllusion - Setup and Launch\n\n'
printf 'Allusion creates a private Python environment in this folder.\n'
printf 'First launch needs internet to install its research dependencies.\n\n'

launch_allusion() {
    "$1" bootstrap.py "${@:2}"
    result=$?
    if [ "$result" -ne 0 ]; then
        printf '\nSetup could not finish. Read the error above, then try again.\n'
        read -r -p 'Press Return to close. ' reply
    fi
    exit "$result"
}

# Finder does not load a user's shell profile. Include the usual python.org
# and Homebrew locations, without modifying the user's shell configuration.
for candidate in \
    "$PWD/.venv/bin/python" \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
    /opt/homebrew/bin/python3 /usr/local/bin/python3 \
    python3.12 python3.11 python3.13 python3
do
    # Avoid macOS's developer-tools stub when no standalone Python is installed.
    if [ "$candidate" = python3 ] && [ "$(command -v python3)" = /usr/bin/python3 ]; then
        continue
    fi
    if "$candidate" -c 'import sys, venv; sys.exit(sys.version_info < (3, 11, 5))' >/dev/null 2>&1; then
        launch_allusion "$candidate" "$@"
    fi
done

printf 'Install Python 3.12 from python.org, then open Start Allusion.command again.\n'
printf 'Download: https://www.python.org/downloads/macos/\n'
printf 'After installation, run Install Certificates.command in the Python folder\n'
printf 'inside Applications if Python reports certificate errors.\n\n'
read -r -p 'Open the Python download page now? [y/N] ' reply
case "$reply" in
    y|Y|yes|YES) /usr/bin/open 'https://www.python.org/downloads/macos/' ;;
esac
exit 1
