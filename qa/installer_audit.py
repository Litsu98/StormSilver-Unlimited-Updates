"""Build a standalone candidate; run real installer/uninstaller only on an ephemeral runner."""
import hashlib
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import types
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "installer/StormSilverUnlimited.iss"
SETUP_URL = "https://navioaleix.pro/stormsilver-auth/downloads/StormSilver-Unlimited-Setup.exe"
SETUP_SHA = "016fb4cfdaf6805e56716fe5babb4b1800fb624eedb6e00db9a29b1e39c97d13"
PATCH_SHA = "ccce7a45a5f5ccc311616700ebb455ce546e5a66a50d9089ae7b37c9c962e864"
NATIVE_SHA = "63c4e6a1c4a8ab18924b63ed00e8259419b17ff0841a94704912d4aa9a3acc9b"
QA_URL = "https://raw.githubusercontent.com/Litsu98/StormSilver-Unlimited-Updates/c590136386358a413fb257b047c372f2c091ac7f"
VERSION = "1.0.35"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(url, path, sha):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as remote, path.open("wb") as target:
                shutil.copyfileobj(remote, target, 4 * 1024 * 1024)
            assert digest(path) == sha, path.name
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(3)


def compile_installer(source, out, template=TEMPLATE, version=VERSION):
    compilers = [Path(os.environ["LOCALAPPDATA"])/"Programs/Inno Setup 6/ISCC.exe",
                 Path(os.environ["ProgramFiles(x86)"])/"Inno Setup 6/ISCC.exe"]
    compiler = next((p for p in compilers if p.is_file()), None) or shutil.which("iscc")
    assert compiler, "ISCC.exe missing"
    out.mkdir()
    with (out/"compile.log").open("wb") as log:
        result = subprocess.run([compiler, "/Q", "/DSourceDir="+str(source), "/DOutputDir="+str(out),
                                 "/DAppVersion="+version, str(template)], stdout=log, stderr=subprocess.STDOUT, timeout=1800)
    if result.returncode:
        raise RuntimeError((out/"compile.log").read_bytes()[-2000:])
    setup = out / "StormSilver-Unlimited-Setup.exe"
    assert setup.is_file()
    print("Compiled", version, setup.stat().st_size, digest(setup), flush=True)
    return setup


def build(work, base, manifest, archive):
    from PyInstaller.archive.readers import CArchiveReader
    stage = work/"payload"
    stage.mkdir()
    for folder in ("bin", "ui", "data"):
        shutil.copytree(base/folder, stage/folder, copy_function=os.link)
    for name in ("StormSilverUnlimited.exe", "StormSilver-Unlimited-Launcher.exe", "launcher-config.json", "version.json"):
        shutil.copy2(base/name, stage/name)
    assert json.loads((stage/"version.json").read_bytes())["version"] in ("1.0.25","1.0.34")
    meta = json.loads(manifest.read_bytes())
    assert meta["version"] == VERSION and meta["package"]["sha256"] == digest(archive) == PATCH_SHA
    mod = types.ModuleType("qa_installer_updater")
    mod.__file__ = str(stage/"StormSilverUnlimited.exe")
    sys.modules[mod.__name__] = mod
    loader = CArchiveReader(mod.__file__).open_embedded_archive("PYZ.pyz")
    exec(loader.extract("updater"), mod.__dict__)
    meta["package"]["url"] = archive.as_uri()
    release = mod._parse_manifest(json.dumps(meta).encode(), manifest.as_uri())
    mod.apply_update(stage, stage/"tools", release, None)
    assert digest(stage/"bin/tournament-engine.exe") == NATIVE_SHA
    assert digest(stage/"bin/pokesoulsilver.exe") == meta["engine_sha256"]
    # Inno stores source timestamps. Give generated files the release time.
    timestamp = datetime.datetime.fromisoformat(meta["released_at"]).timestamp()
    os.utime(stage/"version.json", (timestamp, timestamp))
    with zipfile.ZipFile(archive) as patch:
        for item in patch.infolist():
            if not item.is_dir():
                with patch.open(item) as payload:
                    assert digest(stage/item.filename) == hashlib.file_digest(payload, "sha256").hexdigest()
                os.utime(stage/item.filename, (timestamp, timestamp))
    assert {p.name for p in stage.iterdir()} == {"bin", "data", "ui", "StormSilverUnlimited.exe",
        "StormSilver-Unlimited-Launcher.exe", "launcher-config.json", "version.json"}
    return compile_installer(stage, work/"candidate")


def verify_installed_payload(stage, root):
    """Compare every packaged player's file with its reinstalled bytes."""
    manifest_hash = hashlib.sha256()
    seen = 0
    for source in sorted(stage.rglob("*")):
        if not source.is_file():
            continue
        rel = source.relative_to(stage)
        expected = digest(source)
        actual = root / rel
        assert actual.is_file() and actual.stat().st_size == source.stat().st_size, rel
        assert digest(actual) == expected, rel
        manifest_hash.update(rel.as_posix().encode("utf-8") + b"\0" + bytes.fromhex(expected))
        seen += 1
    assert seen > 60000, seen
    return {"files_compared": seen, "file_tree_sha256": manifest_hash.hexdigest()}


def do_install(exe, root):
    subprocess.run([exe, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/NOICONS",
                    "/TASKS=", "/CURRENTUSER", "/DIR="+str(root)], check=True, timeout=900)
    assert (root/"StormSilverUnlimited.exe").is_file()


def uninstall(root):
    unins, = root.glob("unins*.exe")
    subprocess.run([unins, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=900)
    for _ in range(120):
        if not (root/"StormSilverUnlimited.exe").exists() and not unins.exists():
            return
        time.sleep(1)
    raise AssertionError("Uninstall did not finish")


def exercise(legacy, candidate, root, work):
    marker = root/"save/seeds/Jugadora Núñez/test run"
    marker.mkdir(parents=True)
    for name, content in (("tournament.sav", bytes(range(256))*2048), ("rules.bin", b"seed rules"),
                          ("seed.txt", b"synthetic test seed"), ("active.sst", b"SST synthetic")):
        (marker/name).write_bytes(content)
    before = {p.name:digest(p) for p in marker.iterdir()}
    def unchanged(label):
        assert {p.name:digest(p) for p in marker.iterdir()} == before, label
        print(label, "all four protected files match", flush=True)
    do_install(candidate, root)
    unchanged("upgraded over old uninstall log")
    uninstall(root)
    unchanged("uninstalled upgraded installation")
    do_install(candidate, root)
    unchanged("reinstalled after uninstall")
    receipt={"candidate_sha256":digest(candidate),"candidate_size":candidate.stat().st_size,
             "legacy_sha256":digest(legacy),"saved_files":before,"uninstall_reinstall":"passed"}
    (work/"verified.json").write_text(json.dumps(receipt,indent=2))


def hosted(small):
    assert os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
    work = Path(os.environ["RUNNER_TEMP"])/"storm-uninstall"
    work.mkdir()
    root = work/"installed"
    if small:
        initial = work/"fixture";initial.mkdir()
        (initial/"StormSilverUnlimited.exe").write_bytes(b"fixture")
        # Same AppId and legacy deletion rule. Avoid executing either fixture shortcut.
        old = TEMPLATE.read_text(encoding="utf-8-sig").replace("UninstallLogMode=overwrite","UninstallLogMode=append")
        old = old.replace("[UninstallDelete]", '[UninstallDelete]\nType: filesandordirs; Name: "{app}\\save"')
        old = old.replace("; Flags: uninsneveruninstall", "")
        old_template = TEMPLATE.with_name("legacy-fixture.iss")
        old_template.write_text(old, encoding="utf-8-sig")
        legacy = compile_installer(initial, work/"legacy", old_template, "1.0.25")
        candidate = compile_installer(initial, work/"candidate")
        do_install(legacy, root)
    else:
        legacy=work/"official.exe"
        download(SETUP_URL, legacy, SETUP_SHA)
        do_install(legacy,root)
        assert json.loads((root/"version.json").read_bytes())["version"]=="1.0.25"
        manifest=work/"release-manifest.json"
        with urllib.request.urlopen(QA_URL+"/release-manifest.json",timeout=60) as f:
            manifest.write_bytes(f.read())
        package=work/"StormSilver-Unlimited-Update-1.0.35.zip"
        download(QA_URL+"/"+package.name, package, PATCH_SHA)
        candidate=build(work,root,manifest,package)
    exercise(legacy,candidate,root,work)
    if not small:
        assert json.loads((root/"version.json").read_bytes())['version']==VERSION
        assert digest(root/"bin/tournament-engine.exe")==NATIVE_SHA
        receipt = json.loads((work/"verified.json").read_bytes())
        receipt.update(verify_installed_payload(work/"payload", root))
        (work/"verified.json").write_text(json.dumps(receipt, indent=2))
    print((work/"verified.json").read_text(), flush=True)


if __name__=="__main__":
    if sys.argv[1]=="build":
        build(*(Path(s).resolve() for s in sys.argv[2:]))
    else:
        hosted(sys.argv[1]=="fixture")
