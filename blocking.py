"""Other lighting programs that may fight over the same lights.

Windows can't tell which program holds a light, so this only knows which of these are running. Only
programs you tick are ever closed; a program that also runs fans or sound says so first.
"""
import csv
import io
import subprocess
import time

FANS = "also controls fans and pumps: they usually fall back to their built-in speed when it closes"
MOUSE = "also holds mouse, key and macro settings"
# name: (its programs, what you should know before closing it)
APPS = {
    "Hue Sync": (["HueSync.exe"], ""),
    "Corsair iCUE": (["iCUE.exe"], FANS),
    "Razer Synapse": (["Razer Synapse 3.exe", "RazerAppEngine.exe", "Razer Synapse Service Process.exe"], MOUSE),
    "SteelSeries GG": (["SteelSeriesGG.exe", "SteelSeriesEngine.exe", "SteelSeriesGGClient.exe"],
                       MOUSE + ", and Sonar's sound"),
    "Logitech G HUB": (["lghub.exe", "lghub_agent.exe"], MOUSE),
    "ASUS Aura / Armoury Crate": (["LightingService.exe", "ArmouryCrate.exe", "ArmouryCrate.UserSessionHelper.exe"], FANS),
    "MSI Center": (["MSI.CentralServer.exe", "MSI Center.exe", "LEDKeeper2.exe"], FANS),
    "Gigabyte RGB Fusion": (["RGBFusion.exe", "GCC.exe"], FANS),
    "NZXT CAM": (["NZXT CAM.exe"], FANS),
    "L-Connect": (["L-Connect 3.exe", "L-Connect-Service.exe"], FANS),
    "SignalRGB": (["SignalRgb.exe", "SignalRgbLauncher.exe"], "may also control fans"),
    "Artemis": (["Artemis.UI.Windows.exe"], ""),
}


def _quiet(*command):
    return subprocess.run(command, capture_output=True, text=True, errors="replace",
                          creationflags=subprocess.CREATE_NO_WINDOW)


def programs():
    rows = csv.reader(io.StringIO(_quiet("tasklist", "/FO", "CSV", "/NH").stdout))
    return {row[0].lower() for row in rows if row}


def running(names=None):
    """Which of the known lighting apps run right now."""
    names = programs() if names is None else names
    return [app for app, (exes, _) in APPS.items() if any(exe.lower() in names for exe in exes)]


def close(apps):
    """Ask these apps to close, and only end the ones that stay. Returns those that are still running."""
    exes = [exe for app in apps for exe in APPS[app][0]]
    if not exes:
        return []
    for exe in exes:
        _quiet("taskkill", "/IM", exe)
    end = time.monotonic() + 3
    while time.monotonic() < end and any(app in apps for app in running()):
        time.sleep(0.4)
    left = programs()
    for exe in exes:
        if exe.lower() in left:
            _quiet("taskkill", "/IM", exe, "/F")
    time.sleep(0.3)
    return [app for app in running() if app in apps]
