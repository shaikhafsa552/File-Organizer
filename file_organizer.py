import json
import logging
import os
import shutil
from datetime import datetime

FILE_TYPES = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp"],
    "Documents": [".pdf", ".docx", ".txt", ".doc", ".pptx", ".xlsx"],
    "Videos": [".mp4", ".mkv", ".avi", ".mov"],
    "Audio": [".mp3", ".wav", ".aac"],
    "Code": [".py", ".java", ".c", ".cpp", ".html", ".css", ".js"],
    "Archives": [".zip", ".rar", ".7z"],
}

EXT_TO_CATEGORY = {
    ext: cat for cat, exts in FILE_TYPES.items() for ext in exts
}

LOG_NAME = "organizer.log"
HISTORY_NAME = ".organizer_history.json"
# Files the script creates itself; never move these
PROTECTED = {LOG_NAME, HISTORY_NAME}

log = logging.getLogger("organizer")


def setup_logging(folder_path):
    """Log to both the console and organizer.log inside the folder."""
    log.setLevel(logging.INFO)
    log.handlers.clear()

    fmt = logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s",
                            datefmt="%Y-%m-%d %H:%M:%S")

    file_handler = logging.FileHandler(
        os.path.join(folder_path, LOG_NAME), encoding="utf-8"
    )
    file_handler.setFormatter(fmt)

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(message)s"))

    log.addHandler(file_handler)
    log.addHandler(console)


def unique_path(path):
    """Return a non-colliding path by appending (1), (2), ..."""
    base, ext = os.path.splitext(path)
    counter = 1
    while os.path.exists(path):
        path = f"{base} ({counter}){ext}"
        counter += 1
    return path


def load_history(folder_path):
    path = os.path.join(folder_path, HISTORY_NAME)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        log.warning("History file unreadable; starting fresh.")
        return []


def save_history(folder_path, history):
    path = os.path.join(folder_path, HISTORY_NAME)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)


def organize_files(folder_path, dry_run=False):
    moves = []

    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)

        if not os.path.isfile(file_path) or filename in PROTECTED:
            continue

        ext = os.path.splitext(filename)[1].lower()
        category = EXT_TO_CATEGORY.get(ext, "Others")

        dest_folder = os.path.join(folder_path, category)
        dest_path = unique_path(os.path.join(dest_folder, filename))

        if dry_run:
            log.info(f"[Preview] {filename} -> {category}/")
        else:
            try:
                os.makedirs(dest_folder, exist_ok=True)
                shutil.move(file_path, dest_path)
            except OSError as e:
                log.error(f"Failed to move {filename}: {e}")
                continue
            log.info(f"Moved: {filename} -> {category}/")
            moves.append({"from": file_path, "to": dest_path})

    if dry_run:
        log.info("Preview finished. Nothing was moved.")
        return

    if moves:
        history = load_history(folder_path)
        history.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "moves": moves,
        })
        save_history(folder_path, history)

    log.info(f"Done. {len(moves)} file(s) moved.")


def undo_last_run(folder_path):
    history = load_history(folder_path)
    if not history:
        log.info("Nothing to undo.")
        return

    run = history.pop()
    log.info(f"Undoing run from {run['timestamp']} "
             f"({len(run['moves'])} file(s))")

    restored = 0
    for move in reversed(run["moves"]):
        src, original = move["to"], move["from"]

        if not os.path.exists(src):
            log.warning(f"Missing, skipped: {src}")
            continue

        # Don't overwrite something that now sits at the original spot
        target = unique_path(original)
        try:
            shutil.move(src, target)
        except OSError as e:
            log.error(f"Failed to restore {src}: {e}")
            continue

        log.info(f"Restored: {os.path.basename(target)}")
        restored += 1

    # Remove category folders left empty by the undo
    for category in list(FILE_TYPES) + ["Others"]:
        folder = os.path.join(folder_path, category)
        if os.path.isdir(folder) and not os.listdir(folder):
            os.rmdir(folder)

    save_history(folder_path, history)
    log.info(f"Undo complete. {restored} file(s) restored.")


def clean_path(raw):
    return raw.strip().strip('"').strip("'")


if __name__ == "__main__":
    print("================================")
    print("   AUTOMATED FILE ORGANIZER")
    print("================================")

    folder = clean_path(input("Enter folder path: "))
    if not os.path.isdir(folder):
        print("Invalid folder path!")
        raise SystemExit(1)

    setup_logging(folder)

    print("\n1) Organize files")
    print("2) Preview only")
    print("3) Undo last run")
    choice = input("Choose (1/2/3): ").strip()

    if choice == "1":
        organize_files(folder)
    elif choice == "2":
        organize_files(folder, dry_run=True)
    elif choice == "3":
        undo_last_run(folder)
    else:
        print("Invalid choice.")
