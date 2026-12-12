"""Build the Windows program, which runs without Python.

Run in a new virtual environment, so that nothing unnecessary is included:

    python -m pip install --upgrade pip
    python -m pip install . --group build
    python packaging/build_windows.py

The result is a folder and a ZIP file of it in ``dist``.
"""

import re
import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
RESOURCES = ROOT / "src" / "acorn_image" / "gui" / "resources"
NAME = "Acorn Image"
# Qt is used under the LGPL, not under the commercial licence it also comes with.
LICENCE_FILE = re.compile(
    r"(licen[cs]e(?!Ref-Qt-Commercial)|copying|notice)[^/]*$", re.IGNORECASE
)

# Parts of the libraries that the program never uses.
EXCLUDED_MODULES = ("tkinter", "PySide6.QtNetwork", "matplotlib")
EXCLUDED_FILES = ("opengl32sw.dll", "PySide6/translations/*")


def main() -> None:
    """Build the program, add the licences and pack everything."""
    version = distribution("acorn-image").version
    dist, work = ROOT / "dist", ROOT / "build"
    folder = dist / NAME
    PyInstaller.__main__.run(
        [
            str(ROOT / "src" / "acorn_image" / "__main__.py"),
            f"--name={NAME}",
            "--windowed",
            "--noconfirm",
            "--clean",
            f"--icon={RESOURCES / 'acorn.ico'}",
            f"--add-data={RESOURCES}:acorn_image/gui/resources",
            "--copy-metadata=acorn-image",
            *(f"--exclude-module={module}" for module in EXCLUDED_MODULES),
            f"--distpath={dist}",
            f"--workpath={work}",
            f"--specpath={work}",
        ]
    )
    for pattern in EXCLUDED_FILES:
        for file in folder.rglob(pattern):
            file.unlink()
    add_licences(folder)
    archive = shutil.make_archive(
        str(dist / f"Acorn-Image-{version}-windows"), "zip", dist, NAME
    )
    unpacked = sum(file.stat().st_size for file in folder.rglob("*") if file.is_file())
    packed = Path(archive).stat().st_size
    print(f"{archive}: {packed / 1e6:.0f} MB, unpacked {unpacked / 1e6:.0f} MB")


def add_licences(folder: Path) -> None:
    """Copy the licences of everything in the program next to it."""
    shutil.copy(ROOT / "LICENSE", folder / "LICENSE.txt")
    licences = folder / "licenses"
    shutil.copytree(ROOT / "packaging" / "licenses", licences)
    libraries = sorted(dependencies("acorn-image") - {"acorn-image"} | {"pyinstaller"})
    lines = []
    for library in libraries:
        package = distribution(library)
        lines.append(f"{package.name} {package.version}")
        for file in package.files or ():
            if LICENCE_FILE.search(file.as_posix()) and file.suffix not in {".py"}:
                target = licences / package.name / "_".join(file.parts)
                target.parent.mkdir(exist_ok=True)
                shutil.copy(Path(str(file.locate())), target)
    python = Path(sys.base_prefix) / "LICENSE.txt"
    (licences / "Python").mkdir()
    shutil.copy(python, licences / "Python")
    lines.append(f"Python {sys.version.split()[0]}")
    with (licences / "README.txt").open("a", encoding="utf-8") as file:
        file.write("Included:\n\n" + "".join(f"    {line}\n" for line in lines))


def dependencies(name: str) -> set[str]:
    """Return a package and everything it needs, without optional extras."""
    found: set[str] = set()
    waiting = [name]
    while waiting:
        current = re.sub(r"[-_.]+", "-", waiting.pop()).lower()
        if current in found:
            continue
        found.add(current)
        for requirement in distribution(current).requires or ():
            if "extra ==" not in requirement:
                waiting.append(re.split(r"[^\w.-]", requirement, maxsplit=1)[0])
    return found


if __name__ == "__main__":
    main()
