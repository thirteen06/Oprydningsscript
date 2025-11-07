# v3_move_files.py
from pathlib import Path
import shutil
import time

# --- Indstillinger ---
DOWNLOADS = Path.home() / "Downloads copy"        # eller test: Path.home() / "Desktop" / "TestDownloads"
DRY_RUN = False                                 # sæt til False når du er klar til at flytte
MIN_AGE_DAYS = 4                              # fx 3 for kun at flytte filer ældre end 3 dage

# --- Rekursiv scanning ---
RECURSIVE = True  # True = kig i alle undermapper, False = kun topniveau

def list_files(base: Path) -> list[Path]:
    """Returnér en liste over filer i base (rekursivt hvis valgt)."""
    if RECURSIVE:
        return [p for p in base.rglob('*') if p.is_file()]
    else:
        return [p for p in base.iterdir() if p.is_file()]

# --- Endelser -> kategori ---
EXT_GROUPS = {
    "Billeder": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".svg", ".heic", ".webp", ".raw", ".tif"},
    "PDF": {".pdf"},
    "Videoer": {".mp4", ".mov", ".avi", ".mkv", ".webm"},
    "Dokumenter": {".txt", ".rtf", ".doc", ".docx", ".odt", ".pages"},
    "Regneark": {".csv", ".xls", ".xlsx", ".numbers"},
    "Præsentationer": {".ppt", ".pptx", ".odp"},
    "Arkiver": {".zip", ".rar", ".7z", ".gz", ".tar", ".bz2"},
    "Musik": {".mp3", ".wav", ".aac", ".flac", ".ogg", ".wma"},
    "Kodefiler": {".py", ".js", ".html", ".css", ".java", ".c", ".cpp", ".rb", ".php", ".sh", ".go", ".rs"},
    "Designfiler": {".psd", ".ai", ".indd", ".xd", ".eps", ".idml"},
    "Extra": {".joboptions", ".atn", ".abr", ".ase",}
}
# --- Review-område (kræver manuel gennemgang) ---
REVIEW_DIR = DOWNLOADS / "_Slettes"

REVIEW_RULES = {
    "Installere": {".dmg", ".pkg", ".exe"},                 # mac + evt. Windows
    "Fonts":      {".ttf", ".otf", ".woff", ".woff2"},
    "TRASH_EXTS": {".txt", ".inf", ".afm", ".pfm", ".pfb", ".json", ".xml", ".md", ".url", ".lnk", ".ds_store", ".ini", ".log", ".csv",
    ".map", ".wasm", ".node", ".bin", ".scpt", ".yml", ".yaml", ".icns"} }
# --- Mapper vi ALDRIG sletter ved navn (afledt af dine regler) ---
# # --- Undergrupper i Designfiler (lægger filer i Designfiler/<under-mappe>) ---
DESIGN_SUBGROUPS = {
    "Brushes": {".abr", ".tpl"},                 # Photoshop brushes/presets
    "Paletter": {".ase", ".aco"},                # Adobe/Photoshop/Illustrator swatches
    "PDF-presets": {".joboptions"},              # InDesign/Acrobat eksport-indstillinger
    "Actions": {".atn"},                         # Photoshop actions (valgfrit)
}
KEEP_DIR_NAMES = set(EXT_GROUPS.keys()) | {REVIEW_DIR.name} | set(REVIEW_RULES.keys())
# Eksempel: {"Billeder","PDF",...,"_Slettes senere eller gennemgås","Installere","Fonts"}

def review_subfolder_for_ext(ext: str) -> Path | None:
    """Returnér en undermappe i _Review hvis endelsen kræver gennemgang, ellers None."""
    ext = ext.lower()
    for sub, exts in REVIEW_RULES.items():
        if ext in exts:
            return REVIEW_DIR / sub
    return None
# --- Spring målmapper/_Review over ---
SKIP_DIRS = (
    {DOWNLOADS / name for name in EXT_GROUPS.keys()}
    | {REVIEW_DIR}
    | {REVIEW_DIR / sub for sub in REVIEW_RULES.keys()}
    | {REVIEW_DIR / "_TrashCandidates"}
    | {REVIEW_DIR / "_Unknown"}
    | {DOWNLOADS / "Designfiler" / sub for sub in DESIGN_SUBGROUPS.keys()}   # ← NYT
)

def is_in_skip_dirs(path: Path) -> bool:
    """Returnér True hvis filen allerede ligger i en målmappe eller i _Review."""
    # Prøv Python 3.9+'s is_relative_to – ellers fallback
    try:
        for d in SKIP_DIRS:
            if path.resolve().is_relative_to(d.resolve()):
                return True
    except AttributeError:
        for d in SKIP_DIRS:
            try:
                path.resolve().relative_to(d.resolve())
                return True
            except Exception:
                pass
    return False

def folder_for_extension(ext: str) -> str:
    ext = ext.lower()
    for folder, extensions in EXT_GROUPS.items():
        if ext in extensions:
            return folder
    return "Andet"
def design_subfolder_for_ext(ext: str) -> Path | None:
    """Returnér sti til Designfiler/<under-mappe> hvis ext matcher en undergruppe, ellers None."""
    ext = ext.lower()
    for sub, exts in DESIGN_SUBGROUPS.items():
        if ext in exts:
            return DOWNLOADS / "Designfiler" / sub
    return None
def resolve_conflict(dest_dir: Path, filename: str) -> Path:
    """Sørg for ikke at overskrive: returnér en ledig sti i dest_dir."""
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem = Path(filename).stem          # 'photo'
    suffix = Path(filename).suffix      # '.jpg'
    i = 1
    while True:
        new_name = f"{stem} ({i}){suffix}"
        candidate = dest_dir / new_name
        if not candidate.exists():
            return candidate
        i += 1
def dir_effectively_empty(d: Path) -> bool:
    """True hvis mappen er 'tom' (ignorerer skjulte filer som .DS_Store)."""
    if not d.is_dir():
        return False
    for p in d.iterdir():
        if p.name.startswith("."):
            continue
        return False
    return True
def detect_extension(p: Path) -> str:
    """
    Returnér en robust filendelse i lowercase:
    - Samler .tar.gz som én 'endelse' ('.tar.gz')
    - Ellers almindelig .suffix
    """
    suffs = [s.lower() for s in p.suffixes]
    if len(suffs) >= 2 and suffs[-2:] == ['.tar', '.gz']:
        return '.tar.gz'
    return p.suffix.lower()
def remove_empty_dirs_by_name_rule(base: Path) -> int:
    """
    Slet alle TOMME mapper under 'base', undtagen:
      - roden (base)
      - mapper hvis NAVN er i KEEP_DIR_NAMES
    Returnerer antal (ville) slettede mapper.
    """
    dirs = sorted((p for p in base.rglob("*") if p.is_dir()),
                  key=lambda p: len(p.parts), reverse=True)
    removed = 0
    for d in dirs:
        if d.resolve() == base.resolve():
            continue
        if d.name in KEEP_DIR_NAMES:
            continue
        if dir_effectively_empty(d):
            if DRY_RUN:
                print(f"[TEST] SLET mappe: {d}")
            else:
                try:
                    d.rmdir()
                    print(f"[SLETTET] {d}")
                except OSError:
                    pass
            removed += 1
    return removed

print("Scanner:", DOWNLOADS)
files = list_files(DOWNLOADS)   # snapshot af alle filer (inkl. undermapper)
for item in files:
        # Spring filer over der allerede ligger i en målmappe eller i _Review
    if is_in_skip_dirs(item):
        continue

    if not item.is_file():
        continue

    # --- Aldersfilter (valgfrit) ---
    if MIN_AGE_DAYS > 0:
        age_seconds = time.time() - item.stat().st_mtime
        if age_seconds < MIN_AGE_DAYS * 86400:
            continue

         # robust endelse (lowercase, håndterer fx .tar.gz)
    ext = detect_extension(item)

    # Hvis helt uden endelse → parkér i _Unknown
    if ext == "":
        dest_dir = REVIEW_DIR / "_Unknown"
    else:
        # Først: særlige review-typer (Installere/Fonts)
        review_target = review_subfolder_for_ext(ext)
        if review_target:
            dest_dir = review_target
        else:
            # Ellers: almindelig kategori
            folder = folder_for_extension(ext)
            if folder == "Designfiler":
                # Prøv en Designfiler-undergruppe (Brushes/Paletter/PDF-presets/Actions)
                maybe_sub = design_subfolder_for_ext(ext)
                dest_dir = maybe_sub if maybe_sub else (DOWNLOADS / folder)
            else:
                dest_dir = DOWNLOADS / folder

            # (valgfrit debug)
            # if folder == "Andet":
            #     print(f"[INFO] Ukendt endelse: {ext} for fil: {item.name}")

    if DRY_RUN:
        print(f"[TEST] {item.name} → {dest_dir}")
        continue

    dest_dir.mkdir(parents=True, exist_ok=True)
    final_path = resolve_conflict(dest_dir, item.name)
    shutil.move(str(item), str(final_path))
    print(f"[FLYT] {item.name} → {final_path}")

# --- Slet tomme mapper til sidst ---
deleted = remove_empty_dirs_by_name_rule(DOWNLOADS)
if DRY_RUN:
    print(f"[TEST] Ville slette {deleted} tomme mapper (undtagen: {', '.join(sorted(KEEP_DIR_NAMES))}).")
else:
    print(f"Slettede {deleted} tomme mapper (undtagen: {', '.join(sorted(KEEP_DIR_NAMES))}).")
print("Færdig.")
