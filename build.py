# Blockliner: build.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""
Blockliner Build Script (cross-platform)
=========================================
Builds a distributable binary for whichever OS it's run on:

  - Windows -> Blockliner.exe                (PyInstaller --onefile --windowed)
  - Linux   -> dist/Blockliner (ELF binary)   (PyInstaller --onefile)
              + Blockliner-x86_64.AppImage    (wraps the binary)
              + blockliner_<version>_amd64.deb and blockliner-<version>-1.x86_64.rpm (--target linux-all, needs fpm;
                the .rpm is for Fedora/RHEL: dnf install ./file.rpm)
  - macOS   -> dist/Blockliner.app + dist/Blockliner-macOS-<AppleSilicon|Intel>.zip  (a real app bundle, zipped for download;
               unsigned, so the first launch is right-click > Open)

Usage:
    python build.py                  # auto: best default for this OS
    python build.py --target exe     # force PyInstaller onefile build only
    python build.py --target appimage  # Linux only: binary + AppImage
    python build.py --target linux-all  # Linux only: binary + AppImage + .deb + .rpm
    python build.py --target packages   # Linux only: binary + .deb + .rpm (no AppImage)
    python build.py --target binary-only  # skip AppImage step on Linux
    python build.py --target macapp   # macOS only: Blockliner.app + Blockliner-macOS-<kind>.zip

Run this from inside your activated venv (see setup_venv.sh / setup_venv.bat).
"""

import argparse
import os
import platform
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

# Windows' console defaults to a legacy codepage (cp1252 etc.) that
# can't print characters like ✓/⚠/✗ used throughout this script's
# progress messages - this crashed the GitHub Actions Windows build
# with UnicodeEncodeError the moment it tried to print a checkmark.
# Forcing stdout/stderr to UTF-8 fixes it regardless of platform.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

APP_NAME = "Blockliner"
MAIN_SCRIPT = "main.py"
LOGO_CANDIDATES = ["logo.png", "logo.jpg", "logo.jpeg"]

# Folders that get bundled into the built binary alongside main.py.
# V2: the old top-level shared-core .py "blocks" folder is gone -
# each language pack now has its own languages/<lang>/blocks/*.json
# (one file per block). --add-data bundles the whole "languages" tree
# recursively, so those per-block files travel with it automatically
# with no changes needed here. Add more folders here as the project grows.
EXTRA_DATA_DIRS = ["languages", "nodes", "extensions", "ui_packs"]

# Individual files (not whole folders) bundled the same way as
# EXTRA_DATA_DIRS above. concepts.json is the master universal-concept
# vocabulary main.py loads at startup (Phase 1) - it has to ship
# alongside main.py itself, same as logo.* already does below.
EXTRA_DATA_FILES = ["concepts.json", "LICENSE.md", "NOTICE.md", "feedback.json", "blockliner_mcp.py"]

ROOT = Path(__file__).parent.resolve()
DIST_DIR = ROOT / "dist"
BUILD_TOOLS_DIR = ROOT / "build_tools"
APPIMAGE_TOOL = BUILD_TOOLS_DIR / "appimagetool.AppImage"
APPIMAGETOOL_URL = "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"


def find_logo():
    """Find whichever logo file exists next to build.py. PIL opens any
    of these regardless of extension, so a JPG works everywhere a PNG
    would for icon conversion - the AppImage icon specifically needs a
    real .png on disk though, so that one spot converts if needed."""
    for name in LOGO_CANDIDATES:
        p = ROOT / name
        if p.exists():
            return p
    return None


def banner(text):
    print("\n" + "=" * 60)
    print(f" {text}")
    print("=" * 60)


def ensure_pyinstaller():
    try:
        import PyInstaller  # noqa: F401

        print("✓ PyInstaller found")
    except ImportError:
        print("✗ PyInstaller not found, installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("✓ PyInstaller installed")


def existing_data_dirs():
    """Only bundle data dirs that actually exist, and warn about the rest."""
    found = []
    for name in EXTRA_DATA_DIRS:
        p = ROOT / name
        if p.is_dir():
            found.append(name)
        else:
            print(f"⚠ Data folder '{name}' not found next to build.py, skipping")
    return found


def existing_data_files():
    """Only bundle data files that actually exist, and warn about the rest."""
    found = []
    for name in EXTRA_DATA_FILES:
        p = ROOT / name
        if p.is_file():
            found.append(name)
        else:
            print(f"⚠ Data file '{name}' not found next to build.py, skipping")
    return found


def make_windows_icon():
    """Convert the logo -> logo.ico for the Windows exe. Returns path or None."""
    logo_path = find_logo()
    icon_path = ROOT / "logo.ico"
    if not logo_path:
        print(f"⚠ No logo file found ({', '.join(LOGO_CANDIDATES)}) - building without an icon")
        return None
    if icon_path.exists():
        return icon_path
    try:
        from PIL import Image

        img = Image.open(logo_path)
        img.save(icon_path, format="ICO", sizes=[(256, 256)])
        print(f"✓ Created {icon_path.name}")
        return icon_path
    except Exception as e:
        print(f"⚠ Could not create .ico: {e}")
        return None


def make_mac_icon():
    """Convert the logo -> logo.icns for the macOS app bundle. Returns path or None."""
    logo_path = find_logo()
    icon_path = ROOT / "logo.icns"
    if not logo_path:
        print("⚠ No logo file found - building the app without an icon")
        return None
    if icon_path.exists():
        return icon_path
    try:
        from PIL import Image

        img = Image.open(logo_path).convert("RGBA")
        img.save(icon_path, format="ICNS")
        print(f"✓ Created {icon_path.name}")
        return icon_path
    except Exception as e:
        print(f"⚠ Could not create .icns: {e}")
        return None


def run_pyinstaller(windowed: bool, icon_path: Path | None, mac_app: bool = False):
    """Run PyInstaller --onefile and return the path to the built binary."""
    ensure_pyinstaller()

    sep = ";" if platform.system() == "Windows" else ":"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        # a macOS .app is built as a folder bundle (starts faster than a one-file app)
        "--onedir" if mac_app else "--onefile",
        f"--name={APP_NAME}",
        "--clean",
        "--noconfirm",
    ]
    if windowed:
        cmd.append("--windowed")
    if mac_app:
        cmd.append("--osx-bundle-identifier=com.somore100.blockliner")

    if icon_path and icon_path.exists():
        cmd.append(f"--icon={icon_path}")

    # Bundle top-level helper module and data folders, using the
    # correct separator for this OS (this is what broke on Linux before).
    ui_py = ROOT / "ui.py"
    if ui_py.exists():
        cmd.append(f"--add-data={ui_py}{sep}.")

    for d in existing_data_dirs():
        cmd.append(f"--add-data={ROOT / d}{sep}{d}")

    for f in existing_data_files():
        cmd.append(f"--add-data={ROOT / f}{sep}.")

    logo_path = find_logo()
    if logo_path:
        cmd.append(f"--add-data={logo_path}{sep}.")

    cmd.extend(
        [
            "--hidden-import=tkinter",
            "--hidden-import=tkinter.ttk",
            "--hidden-import=PIL",
            "--hidden-import=PIL.Image",
            "--hidden-import=PIL.ImageTk",
            "--hidden-import=PIL._tkinter_finder",  # ImageTk looks it up by name: without it no picture is shown
        ]
    )

    cmd.append(str(ROOT / MAIN_SCRIPT))

    banner("Running PyInstaller")
    print("Command:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=ROOT)

    if mac_app:
        binary_name = f"{APP_NAME}.app"
    else:
        binary_name = f"{APP_NAME}.exe" if platform.system() == "Windows" else APP_NAME
    binary_path = DIST_DIR / binary_name
    if not binary_path.exists():
        raise RuntimeError(f"Expected build output at {binary_path} but it's missing")

    if binary_path.is_dir():
        print(f"✓ Built {binary_path}")
    else:
        size_mb = binary_path.stat().st_size / (1024 * 1024)
        print(f"✓ Built {binary_path}  ({size_mb:.1f} MB)")
    return binary_path


def package_mac_app(app_path: Path):
    """Put the version into the bundle, sign it ad hoc (Apple Silicon refuses unsigned code;
    this is not a developer signature, so Gatekeeper still asks once) and zip it with `ditto`,
    which keeps the permissions and links a plain zip would lose. Returns the zip path."""
    import plistlib

    try:
        from about_info import APP_VERSION

        plist_path = app_path / "Contents" / "Info.plist"
        with open(plist_path, "rb") as f:
            info = plistlib.load(f)
        info["CFBundleShortVersionString"] = APP_VERSION
        info["CFBundleVersion"] = APP_VERSION
        info["NSHumanReadableCopyright"] = "Copyright (c) 2026-2027 somore100"
        info["CFBundleDocumentTypes"] = [
            {
                "CFBundleTypeName": "Source code or Blockliner project",
                "CFBundleTypeRole": "Editor",
                "LSHandlerRank": "Alternate",
                "LSItemContentTypes": ["public.source-code", "public.json"],
            }
        ]
        with open(plist_path, "wb") as f:
            plistlib.dump(info, f)
        print(f"✓ App version set to {APP_VERSION}")
    except Exception as e:
        print(f"⚠ Could not write the version into Info.plist: {e}")
    try:
        subprocess.check_call(["codesign", "--force", "--deep", "--sign", "-", str(app_path)])
        print("✓ Signed ad hoc")
    except Exception as e:
        print(f"⚠ Ad-hoc signing failed (the app may not open on Apple Silicon): {e}")
    # one zip per kind of Mac: the build runs on each, so each zip only runs on its own kind
    kind = "Intel" if platform.machine() in ("x86_64", "AMD64") else "AppleSilicon"
    zip_path = DIST_DIR / f"{APP_NAME}-macOS-{kind}.zip"
    if zip_path.exists():
        zip_path.unlink()
    subprocess.check_call(["ditto", "-c", "-k", "--keepParent", str(app_path), str(zip_path)])
    print(f"✓ Zipped {zip_path}  ({zip_path.stat().st_size / (1024 * 1024):.1f} MB)")
    return zip_path


# what "Open with" offers Blockliner for (it never makes itself the default)
MIME_TYPES = (
    "text/x-python", "text/x-python3", "text/x-csrc", "text/x-chdr", "text/x-c++src", "text/x-c++hdr", "text/x-csharp",
    "text/javascript", "application/javascript", "text/x-java", "text/rust", "text/x-go", "text/html", "application/json",
)  # fmt: skip


def desktop_entry(command):
    """The .desktop file of the packages: `%F` hands over the chosen files, MimeType lists what "Open with" shows it for."""
    return (
        f"[Desktop Entry]\nType=Application\nName={APP_NAME}\nExec={command} %F\n"
        f"Icon={APP_NAME.lower()}\nCategories=Development;\nTerminal=false\nMimeType={';'.join(MIME_TYPES)};\n"
    )


def has_libfuse2():
    """Check whether libfuse.so.2 is available (required by appimagetool
    itself, since it's also an AppImage). Newer Ubuntu/Mint/Pop!_OS bases
    (22.04+) don't ship it by default."""
    try:
        result = subprocess.run(["ldconfig", "-p"], capture_output=True, text=True, check=False)
        return "libfuse.so.2" in result.stdout
    except FileNotFoundError:
        # ldconfig itself missing - assume unknown, let it try normally
        return True


def ensure_appimagetool():
    if APPIMAGE_TOOL.exists():
        return APPIMAGE_TOOL
    BUILD_TOOLS_DIR.mkdir(exist_ok=True)
    print(f"Downloading appimagetool from {APPIMAGETOOL_URL} ...")
    try:
        urllib.request.urlretrieve(APPIMAGETOOL_URL, APPIMAGE_TOOL)
    except Exception as e:
        raise RuntimeError(
            "Could not download appimagetool (no network access?). "
            "Download it manually from "
            "https://github.com/AppImage/AppImageKit/releases and place it at "
            f"{APPIMAGE_TOOL}"
        ) from e
    APPIMAGE_TOOL.chmod(APPIMAGE_TOOL.stat().st_mode | stat.S_IEXEC)
    print("✓ appimagetool ready")
    return APPIMAGE_TOOL


def build_appimage(binary_path: Path):
    """Wrap the already-built Linux binary into a .AppImage."""
    banner("Building AppImage")

    appdir = DIST_DIR / "AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)
    (appdir / "usr" / "bin").mkdir(parents=True)

    # 1. Copy the PyInstaller binary in.
    target_bin = appdir / "usr" / "bin" / APP_NAME
    shutil.copy2(binary_path, target_bin)
    target_bin.chmod(target_bin.stat().st_mode | stat.S_IEXEC)

    # 2. Icon - AppImage requires one at the AppDir root, and
    # conventionally expects a real .png regardless of what format the
    # source logo is in, so convert if it's a JPG.
    logo_path = find_logo()
    icon_dest = appdir / f"{APP_NAME.lower()}.png"
    if logo_path and logo_path.suffix.lower() == ".png":
        shutil.copy2(logo_path, icon_dest)
    elif logo_path:
        try:
            from PIL import Image

            Image.open(logo_path).convert("RGBA").save(icon_dest, format="PNG")
            print(f"✓ Converted {logo_path.name} -> {icon_dest.name} for the AppImage icon")
        except Exception as e:
            print(f"⚠ Could not convert {logo_path.name} to PNG: {e}")
            icon_dest = None
    else:
        print(f"⚠ No logo file found ({', '.join(LOGO_CANDIDATES)}) - AppImage will build without a custom icon")
        icon_dest = None

    # 3. .desktop file (required by appimagetool).
    (appdir / f"{APP_NAME}.desktop").write_text(desktop_entry(APP_NAME))

    # 4. AppRun - the entrypoint appimagetool executes.
    apprun_content = f"""#!/bin/sh
HERE="$(dirname "$(readlink -f "${{0}}")")"
exec "$HERE/usr/bin/{APP_NAME}" "$@"
"""
    apprun_path = appdir / "AppRun"
    apprun_path.write_text(apprun_content)
    apprun_path.chmod(apprun_path.stat().st_mode | stat.S_IEXEC)

    # 5. Run appimagetool.
    tool = ensure_appimagetool()
    output_path = DIST_DIR / f"{APP_NAME}-x86_64.AppImage"
    cmd = [str(tool), str(appdir), str(output_path)]
    env = dict(os.environ)
    env["ARCH"] = "x86_64"

    # appimagetool is itself an AppImage, so it needs libfuse.so.2 to run.
    # Ubuntu/Mint/Pop!_OS 22.04+ don't ship it by default -> fall back to
    # extract-and-run instead of failing outright.
    if not has_libfuse2():
        print(
            "⚠ libfuse2 not found - appimagetool would normally fail to launch.\n"
            "  Falling back to APPIMAGE_EXTRACT_AND_RUN=1 for this build.\n"
            "  To avoid this fallback in future, install it with one of:\n"
            "    sudo apt install libfuse2      (Mint / older Pop!_OS)\n"
            "    sudo apt install libfuse2t64   (Ubuntu 24.04+ based systems)"
        )
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"

    try:
        subprocess.check_call(cmd, env=env)
    except subprocess.CalledProcessError as e:
        print(
            "⚠ appimagetool failed. If the error mentions FUSE, either:\n"
            "  - install libfuse2 or libfuse2t64 (see above), or\n"
            "  - re-run with: APPIMAGE_EXTRACT_AND_RUN=1 python build.py --target appimage"
        )
        raise e

    print(f"✓ Built {output_path}")
    return output_path


def build_linux_packages(binary_path: Path):
    """A .deb (apt/dpkg) and an .rpm (dnf/rpm) from the built binary, with fpm (gem install fpm; the rpm
    one also needs the rpmbuild tool). The binary goes to /usr/bin/blockliner."""
    banner("Building .deb and .rpm")
    if shutil.which("fpm") is None:
        print("✗ fpm not found. Install it: sudo apt-get install ruby rpm && sudo gem install fpm")
        sys.exit(1)
    sys.path.insert(0, str(ROOT))
    from about_info import APP_VERSION

    root = DIST_DIR / "pkgroot"
    if root.exists():
        shutil.rmtree(root)
    (root / "usr" / "bin").mkdir(parents=True)
    (root / "usr" / "share" / "applications").mkdir(parents=True)
    exe = root / "usr" / "bin" / APP_NAME.lower()
    shutil.copy2(binary_path, exe)
    exe.chmod(0o755)
    (root / "usr" / "share" / "applications" / f"{APP_NAME.lower()}.desktop").write_text(desktop_entry(APP_NAME.lower()))
    logo = find_logo()
    if logo and logo.suffix.lower() == ".png":
        icons = root / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps"
        icons.mkdir(parents=True)
        shutil.copy2(logo, icons / f"{APP_NAME.lower()}.png")
    # Every PyInstaller program starts with the same prebuilt bootloader, so they all have the same GNU build ID. rpmbuild
    # would list /usr/lib/.build-id/<that id> as a file of the package, and dnf then refuses to install it next to any
    # other PyInstaller program. There is no debug information to find through those links, so there are none.
    extra = {"deb": [], "rpm": ["--rpm-rpmbuild-define", "_build_id_links none"]}
    for kind in ("deb", "rpm"):
        subprocess.run(
            [
                "fpm",
                "-s",
                "dir",
                "-t",
                kind,
                *extra[kind],
                "-n",
                APP_NAME.lower(),
                "-v",
                APP_VERSION,
                "--description",
                "Blockliner - a visual block-based code builder",
                "--license",
                "see LICENSE.md",
                "--url",
                "https://github.com/somore100/Blockliner",
                "-p",
                str(DIST_DIR),
                "-C",
                str(root),
                "usr",
            ],
            check=True,
        )
    shutil.rmtree(root)
    for f in sorted(DIST_DIR.glob("blockliner*")):
        if f.suffix in (".deb", ".rpm"):
            print(f"✓ {f.name}")


def main():
    parser = argparse.ArgumentParser(description="Build Blockliner for this platform.")
    parser.add_argument(
        "--target",
        choices=["auto", "exe", "appimage", "binary-only", "macapp", "linux-all", "packages"],
        default="auto",
        help="auto: best default for this OS. exe: Windows onefile exe. "
        "appimage: Linux onefile binary + .AppImage. "
        "linux-all: binary + .AppImage + .deb + .rpm. packages: binary + .deb + .rpm. "
        "binary-only: just the raw PyInstaller onefile binary. "
        "macapp: macOS only, a Blockliner.app bundle zipped as Blockliner-macOS-<kind>.zip.",
    )
    args = parser.parse_args()

    system = platform.system()  # "Windows", "Linux", "Darwin"
    banner(f"Building {APP_NAME} - detected OS: {system}")

    if args.target == "auto":
        target = "exe" if system == "Windows" else ("appimage" if system == "Linux" else "macapp")
        print(f"--target auto -> using '{target}' for {system}")
    else:
        target = args.target

    if target in ("appimage", "linux-all", "packages") and system != "Linux":
        print(f"✗ --target {target} is only supported on Linux")
        sys.exit(1)

    if target == "macapp" and system != "Darwin":
        print("✗ --target macapp is only supported on macOS")
        sys.exit(1)

    windowed = True  # GUI app, no console window
    if system == "Windows":
        icon_path = make_windows_icon()
    elif target == "macapp":
        icon_path = make_mac_icon()
    else:
        icon_path = None

    binary_path = run_pyinstaller(windowed=windowed, icon_path=icon_path, mac_app=(target == "macapp"))

    if target == "macapp":
        package_mac_app(binary_path)

    if target in ("appimage", "linux-all"):
        build_appimage(binary_path)
    if target in ("linux-all", "packages"):
        build_linux_packages(binary_path)

    banner("✓ Build complete")
    print(f"Output directory: {DIST_DIR}")
    for f in sorted(DIST_DIR.iterdir()):
        if f.is_file() or f.suffix == ".app":
            print(f"  - {f.name}")


if __name__ == "__main__":
    main()
