#!/usr/bin/env python3
"""Puts ISOBUS_otthoni_proba.zip and ISOBUS_try_at_home.zip together: python csomagol.py

Builds every implement in csomag.json from its own repository at the commit given there, and takes the hub from its
latest release. A new version is a new commit in csomag.json, a new implement is a new entry and a bat file in files/hu and files/en.
Needs Windows, Visual Studio with C++, CMake, git, Python and the gh program.
"""
import argparse
import concurrent.futures
import json
import pathlib
import shutil
import subprocess
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
NAMES = {"hu": "ISOBUS_otthoni_proba", "en": "ISOBUS_try_at_home"}


def run(log, *command):
    with open(log, "a", encoding="utf-8") as output:
        if subprocess.run([str(c) for c in command], stdout=output, stderr=subprocess.STDOUT).returncode != 0:
            raise SystemExit("Failed, see %s" % log)


def build(item, work, extra):
    """Returns the program and the folder of its source."""
    source, folder, log = work / (item["name"] + "-src"), work / (item["name"] + "-build"), work / (item["name"] + ".log")
    log.unlink(missing_ok=True)
    if not source.exists():
        run(log, "git", "clone", "--no-checkout", item["repo"], source)
    run(log, "git", "-C", source, "fetch", "origin", item["commit"])
    run(log, "git", "-C", source, "checkout", "--detach", item["commit"])
    run(log, "cmake", "-S", source / item["source"], "-B", folder, "-Wno-dev", *item["cmake"], *extra)
    run(log, "cmake", "--build", folder, "--config", "Release", "--target", item["target"])
    print("Built", item["name"], flush=True)
    return next(folder.rglob("Release/%s.exe" % item["target"])), source


def download_hub(hub, folder):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    subprocess.run(["gh", "release", "download", "-R", hub["repo"], "-p", hub["asset"], "-D", str(folder)], check=True)
    archive = next(folder.glob("*.zip"))
    with zipfile.ZipFile(archive) as content:
        content.extractall(folder)
    print("Hub:", archive.name)
    return next(folder.rglob("can-tcp-hub.exe")).parent, archive.stem


def pack(language, work, package, built, hub, version):
    folder = work / NAMES[language]
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(HERE / "files" / language, folder)
    licenses = folder / "licenses"
    licenses.mkdir()
    shutil.copy(hub / "can-tcp-hub.exe", folder)
    for name in ("LICENSE", "THIRD_PARTY"):
        shutil.copy(next(hub.glob(name + "*")), licenses / ("can-tcp-hub-%s.txt" % name))
    shutil.copy(HERE / "AgIsoStack-LICENSE.txt", licenses)
    sources = ["The source code of the programs in this package", "", "can-tcp-hub.exe, WTFPL, %s" % version,
               "    https://github.com/" + package["hub"]["repo"]]
    for item, (program, source) in zip(package["implements"], built):
        shutil.copy(program, folder / (item[language] + ".exe"))
        for pattern in item.get("files", []):
            for path in source.glob(pattern):
                target = folder / path.relative_to(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(path, target)
        for name in item["licenses"]:
            shutil.copy(source / name, licenses / ("%s-%s.txt" % (item[language], pathlib.Path(name).name)))
        sources += ["", "%s.exe, %s" % (item[language], item["license"]),
                    "    %s/tree/%s" % (item["repo"], item["commit"])]
    sources += ["", "AgIsoStack++, MIT, is in all the implements", "    https://github.com/Open-Agriculture/AgIsoStack-plus-plus",
                "", "The programs come with no warranty, see the licenses folder.",
                "How the package was made: https://github.com/gunicsba/gunicsba.github.io/tree/main/ISOBUS/proba_csomag"]
    (folder / "SOURCES.txt").write_text("\n".join(sources) + "\n", encoding="utf-8-sig", newline="\r\n")

    archive = work / (NAMES[language] + ".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as target:
        for path in sorted(folder.rglob("*")):
            target.write(path, path.relative_to(work))
    print(archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--work", type=pathlib.Path, default=HERE / "build", help="folder for the sources, builds and the ZIP")
    parser.add_argument("--cmake", action="append", default=[], metavar="IMPLEMENT:OPTION", help="one more CMake option for an implement")
    arguments = parser.parse_args()
    work = arguments.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    package = json.loads((HERE / "csomag.json").read_text(encoding="utf-8"))
    implements = package["implements"]
    extra = {item["name"]: [o.split(":", 1)[1] for o in arguments.cmake if o.startswith(item["name"] + ":")] for item in implements}
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        built = list(pool.map(lambda item: build(item, work, extra[item["name"]]), implements))

    hub, version = download_hub(package["hub"], work / "hub")
    for language in NAMES:
        pack(language, work, package, built, hub, version)


if __name__ == "__main__":
    main()
