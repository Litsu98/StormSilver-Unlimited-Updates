"""Exercise only public player files in a disposable Windows runner."""
import hashlib
import json
import marshal
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import types
import urllib.request

from PyInstaller.archive.readers import CArchiveReader

work = Path(os.environ["RUNNER_TEMP"]) / "storm-player-audit"
work.mkdir()
install = work / "Storm Silver"
driver = sys.argv[1]
manifest = json.loads(Path("release-manifest.json").read_bytes())
installer_versions = {
    "016fb4cfdaf6805e56716fe5babb4b1800fb624eedb6e00db9a29b1e39c97d13": "1.0.25",
    "daed78845572132c4a6f874245926810ad8d1fccb266d1053ec517349d13a425": "1.0.35",
}
native_sha256 = "63c4e6a1c4a8ab18924b63ed00e8259419b17ff0841a94704912d4aa9a3acc9b"

def download(url, dest, expected):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(request, timeout=90) as stream, dest.open("wb") as target:
                shutil.copyfileobj(stream, target, 1024 * 1024)
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(3)
    with dest.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    assert digest in expected, (dest.name, digest)
    return digest

def module(archive, name):
    result = types.ModuleType(name)
    result.__file__ = str(install / "StormSilverUnlimited.exe")
    sys.modules[name] = result
    exec(archive.open_embedded_archive("PYZ.pyz").extract(name), result.__dict__)
    return result

print(platform.platform(), os.environ.get("ImageVersion"), driver, flush=True)
setup = work / "setup.exe"
setup_digest = download("https://navioaleix.pro/stormsilver-auth/downloads/StormSilver-Unlimited-Setup.exe", setup,
         installer_versions)
subprocess.run([setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/NOICONS",
                "/TASKS=", "/DIR=" + str(install)], check=True, timeout=600)
archive = CArchiveReader(str(install / "StormSilverUnlimited.exe"))
updater = module(archive, "updater")
old = updater.load_local_version(install)["version"]
assert old == installer_versions[setup_digest], (old, setup_digest)
print("Verified public installer", setup_digest, old, flush=True)
public = updater.fetch_latest_release(install)
assert public.version == manifest["version"], public.version
assert updater.is_newer(public.version, old) or public.version == old
if public.version != old:
    updater.apply_update(install, install/"tools", public, None)
print("Public installer / launcher channel", old, public.version, flush=True)
version = manifest["version"]
assert updater.load_local_version(install)["version"] == version
player = work / "Entrenadora Núñez 山田"
player.mkdir()
seed = player / "seed"
meta = work / "metadata"
meta.mkdir()
(meta / "rand_meta.json").write_bytes(archive.extract(next(k for k in archive.toc if k.endswith("rand_meta.json"))))
module(archive, "full_randomizer")._prepare_account_seed(install, meta, seed, "ace1de230000cafe", None)
assert (seed / "rules.bin").stat().st_size > 100_000
engine = install / "bin/tournament-engine.exe"
with engine.open("rb") as native_file:
    installed_digest = hashlib.file_digest(native_file, "sha256").hexdigest()
assert installed_digest == native_sha256, installed_digest
print("Verified public native engine", installed_digest, flush=True)
mesa = work / "mesa.7z"
download("https://github.com/pal1000/mesa-dist-win/releases/download/26.3.1/mesa3d-26.3.1-release-msvc.7z",
         mesa, {"64e84cf13d67dd354640bf443ed0445e6a83afd06a5729f0750b3744d633b3f1"})
seven_zip = shutil.which("7z") or str(Path(os.environ["ProgramFiles"]) / "7-Zip/7z.exe")
subprocess.run([seven_zip, "x", "-y", str(mesa), "x64/opengl32.dll", "x64/libgallium_wgl.dll", "x64/dxil.dll"],
               cwd=work, check=True, timeout=120)
env = dict(os.environ, APPDATA=str(player), LOCALAPPDATA=str(player), SDL_VIDEO_DRIVER="windows")
settings = dict(UI="rml", RENDERER="native", NATIVE_THREAD=0, NATIVE_3D_CONTEXT="caller", RENDER2D="gpu",
                PRESENTATION="widescreen", WINDOW_SIZE="640x360", FULLSCREEN="off", HIDDEN=1, NATIVE_FIELD=1,
                NATIVE_REFRESH_HZ=60, INTERPOLATION="on", R2D_EXACT_CACHE=1, RTC_FIXED_UNIX=946756800,
                STORM_EXPERIMENTAL=1, STORM_LEVELCAP_EXPERIMENTAL=1, STORM_STORY_LEVELCAP=1,
                TOURNAMENT_SESSION=1, TOURNAMENT_MANUAL_SAVE=1, FIRST_START_MENU=1, QA_SETTINGS_ISOLATED=1,
                DETERMINISTIC=1, DATA=seed/"data", RANDOMIZER=seed/"rules.bin", SAVE=player/"game.sav",
                UI_ASSETS=install/"ui/assets", UI_DOCUMENTS=install/"ui/documents", START_TRACE=1, GL_CHECK=1,
                AUTOPRESS="180-185:a,520-524:a,780-784:a", ONLINE_SERVER="")
env.update({"SOULSILVER_"+key: str(value) for key,value in settings.items()})
def game(label, overrides):
    log = work/(label+".log")
    with log.open("wb") as stream:
        result = subprocess.run([engine], env=dict(env, **overrides), cwd=player, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=540)
    lines = log.read_text(encoding="utf-8", errors="replace")
    for line in lines.splitlines():
        if any(s in line for s in ("graphics adapter", "pc: GL ", "is required", "init failed", "pc oak:", "offline audio clock", "vblank limit", "compatibility, CPU raster")):
            print(label, line, flush=True)
    return result.returncode, lines
system_code, system_text = game("system", {"SOULSILVER_FRAMES":"90", "SDL_AUDIO_DRIVER":"dummy"})
pics = work/"pictures"
pics.mkdir()
software = dict(SDL_OPENGL_LIBRARY=str(work/"x64/opengl32.dll"), PATH=str(work/"x64")+os.pathsep+env["PATH"],
                GALLIUM_DRIVER="llvmpipe" if driver=="llvmpipe" else "d3d12", LIBGL_ALWAYS_SOFTWARE="1",
                SDL_AUDIO_DRIVER="audit-missing-audio", SOULSILVER_FRAMES="1100", SOULSILVER_UI_VIDEO_DIR=str(pics),
                SOULSILVER_UI_VIDEO_START="800", SOULSILVER_UI_VIDEO_END="1040", SOULSILVER_UI_VIDEO_STRIDE="240")
code, text = game("fresh", software)
assert code == 0 and all(s in text for s in ("pc oak:", "offline audio clock", "vblank limit 1100")), text[-1600:]
expected = "llvmpipe" if driver == "llvmpipe" else "D3D12 (Microsoft"
assert any("graphics adapter" in line and expected in line for line in text.splitlines())
frames=sorted(pics.glob("*.ppm"))
assert len(frames)==2
ink_counts=[]
for f in frames:
    with f.open("rb") as src:
        assert src.readline().strip()==b"P6"
        w,h=map(int,src.readline().split())
        assert src.readline().strip()==b"255"
        pixels=src.read()
        assert len(pixels)==3*w*h and len(set(pixels[::97]))>60, f.name
        # Inside Oak's light dialogue panel, away from its frame and cursor.
        box=b"".join(pixels[3*(y*w+11*w//100):3*(y*w+60*w//100)] for y in range(785*h//1000,89*h//100))
        ink=sum(max(box[i:i+3])<120 for i in range(0,len(box),3))
        light=sum(min(box[i:i+3])>185 for i in range(0,len(box),3))
        assert ink>=12 and light>0.8*len(box)/3, (f.name,ink,light)
        ink_counts.append(ink)
assert ink_counts[1]>ink_counts[0]*1.35, ink_counts
print("Visible Spanish dialogue ink, pages 1 and 2", ink_counts, flush=True)
supervisor=types.ModuleType("audit_supervisor")
supervisor.__file__=str(install/"bin/pokesoulsilver.exe")
# Reading only this dependency-free function avoids starting account or network services.
script=marshal.loads(CArchiveReader(supervisor.__file__).extract("tournament_launcher"))
checked=next(c for c in script.co_consts if isinstance(c, types.CodeType) and c.co_name=="checked_exit")
checked_exit=types.FunctionType(checked,{"Path":Path})
def require_driver_explanation(code, text):
    assert code==1 and "OpenGL 3.3 is required" in text, text[-1800:]
    (work/"ultimo-fallo.log").write_text("Storm Silver | menu | 0x00000001\n"+text,encoding="utf-8")
    try:
        checked_exit(code,work)
    except RuntimeError as err:
        assert "OpenGL 3.3" in str(err)
    else:
        raise AssertionError("Missing graphics capability was not reported")
code,text=game("no-gl",dict(SDL_AUDIO_DRIVER="dummy",SOULSILVER_FRONTEND_NOGL="1",SOULSILVER_FRAMES="90"))
require_driver_explanation(code, text)
if system_code:
    require_driver_explanation(system_code, system_text)
else:
    assert "vblank limit 90" in system_text
print("PASS",version,platform.release(),driver,"new randomized profile, rendered opening, missing audio and OpenGL diagnosis")
