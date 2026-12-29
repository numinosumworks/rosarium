#!/bin/sh
# Installs Rosarium as a system service on Debian or Ubuntu.
#
# Use: sudo sh install.sh [--file RELEASE]
#
# It downloads the newest release for this processor, or takes the one in RELEASE. Nothing from a
# release runs before its signature and its checksum are checked.
set -eu
export LC_ALL=C

# The public half of the key that signs releases. It is empty until the first release.
PUBLIC_KEY=''
RELEASES=https://github.com/numinosumworks/rosarium/releases/latest/download

fail() {
    echo "Rosarium was not installed: $1" >&2
    exit 1
}

[ "$(id -u)" = 0 ] || fail "run it as an administrator: sudo sh install.sh"
[ -n "$PUBLIC_KEY" ] || fail "there is no release yet"
[ "$(uname -s)" = Linux ] && [ -d /run/systemd/system ] || fail "it needs Linux with systemd"
for program in openssl sha256sum; do command -v "$program" > /dev/null || fail "$program is missing: apt install openssl coreutils"; done
for program in git ssh ssh-keygen ssh-keyscan; do command -v "$program" > /dev/null || fail "$program is missing: apt install git openssh-client"; done
case "$(. /etc/os-release && echo "$ID $VERSION_ID")" in
    'debian 12' | 'debian 13' | 'ubuntu 24.04' | 'ubuntu 26.04') ;;
    *) echo "This system is not one that Rosarium is tested on: Debian 12 and 13, Ubuntu 24.04 and 26.04" >&2 ;;
esac

suffix=
case $(uname -m) in
    x86_64)
        processor=x86_64
        for part in avx2 bmi1 bmi2 fma; do grep -qw "$part" /proc/cpuinfo || suffix=-older; done
        ;;
    aarch64)
        processor=arm64
        grep -qw asimddp /proc/cpuinfo || suffix=-older
        ;;
    *) fail "there is no release for the processor $(uname -m)" ;;
esac

# Not in /tmp, where some servers allow no program to run.
work=$(mktemp -d /usr/local/lib/rosarium-install.XXXXXX)
trap 'rm -r "$work"' EXIT
case ${1:-} in
    '')
        command -v curl > /dev/null || fail "curl is missing: apt install curl"
        curl --fail --silent --show-error --location --proto '=https' --output "$work/release" "$RELEASES/rosarium-linux-$processor$suffix.release" || fail "the download did not work"
        ;;
    --file)
        [ $# = 2 ] || fail "use: sudo sh install.sh [--file RELEASE]"
        cp -- "$2" "$work/release" || fail "$2 cannot be read"
        ;;
    *) fail "use: sudo sh install.sh [--file RELEASE]" ;;
esac

# The first five lines are signed, the sixth is the signature, and the rest is the program.
head -n 5 "$work/release" > "$work/text"
sed -n '6{s/^signature //p;q;}' "$work/release" | head -c 200 | openssl base64 -d -A > "$work/signature" 2> /dev/null || true
printf '%s\n' '-----BEGIN PUBLIC KEY-----' "$PUBLIC_KEY" '-----END PUBLIC KEY-----' > "$work/key"
openssl pkeyutl -verify -pubin -inkey "$work/key" -rawin -in "$work/text" -sigfile "$work/signature" > /dev/null 2>&1 || fail "the signature is wrong. The file is not from the maker of Rosarium, or it was changed"
[ "$(sed -n 1p "$work/text")" = 'rosarium release 1' ] || fail "the file is not a release of Rosarium"
[ "$(sed -n 3p "$work/text")" = "processor $processor" ] || fail "the release is for another processor"
tail -n +7 "$work/release" > "$work/rosarium"
[ "sha256 $(sha256sum "$work/rosarium" | cut -d ' ' -f 1)" = "$(sed -n 5p "$work/text")" ] || fail "the program in the release is damaged"

chmod 0755 "$work/rosarium"
"$work/rosarium" version > /dev/null || fail "the program does not run on this processor"
"$work/rosarium" install
