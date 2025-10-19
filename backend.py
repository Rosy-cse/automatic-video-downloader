import json
from pathlib import Path
from yt_dlp import YoutubeDL, DownloadError
import logging
import shutil
from tqdm import tqdm

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("yt-downloader")

# --- Configuration ---
DOWNLOAD_DIR = Path.cwd() / "downloads"   # default download folder
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
INPUT_JSON = Path.cwd() / "input.json"    # JSON file with URLs

# --- Helpers ---
def ffmpeg_installed() -> bool:
    """Check if ffmpeg is available in PATH."""
    return shutil.which("ffmpeg") is not None

def ytdlp_download(url: str, dest_dir: Path) -> dict:
    """Download a single YouTube video with progress bar."""
    fmt = "bestvideo+bestaudio/best" if ffmpeg_installed() else "best"

    # Initialize progress bar
    pbar = tqdm(total=100, desc="Downloading", unit="%")

    def progress_hook(d):
        if d.get("status") == "downloading":
            total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            if total_bytes:
                pct = int(downloaded / total_bytes * 100)
                pbar.n = pct
                pbar.refresh()
        elif d.get("status") == "finished":
            pbar.n = 100
            pbar.refresh()
            pbar.close()

    opts = {
        "outtmpl": str(dest_dir / "%(title).200s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "format": fmt,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [progress_hook],
    }

    ydl = YoutubeDL(opts)
    try:
        info = ydl.extract_info(url, download=False)
        filename = ydl.prepare_filename(info)  # exact file yt-dlp will write
        ydl.download([url])
        return {"success": True, "url": url, "filename": str(Path(filename).resolve())}
    except DownloadError as de:
        pbar.close()
        return {"success": False, "url": url, "error": f"DownloadError: {repr(de)}"}
    except Exception as e:
        pbar.close()
        return {"success": False, "url": url, "error": f"Exception: {repr(e)}"}

# --- Main Execution ---
def main():
    if not INPUT_JSON.exists():
        logger.error(f"{INPUT_JSON} not found. Please create it with your YouTube URLs.")
        return

    with open(INPUT_JSON, "r") as f:
        try:
            data = json.load(f)
            urls = data.get("urls", [])
            if not urls:
                logger.error("No URLs found in input.json")
                return
        except Exception as e:
            logger.error(f"Failed to read input.json: {e}")
            return

    if ffmpeg_installed():
        logger.info("FFmpeg detected ✅ Will merge video+audio streams.")
    else:
        logger.warning("⚠️ FFmpeg not found. Downloading single-stream videos only.")

    logger.info(f"Found {len(urls)} URLs. Starting downloads...")
    for url in urls:
        logger.info(f"Starting download for: {url}")
        result = ytdlp_download(url, DOWNLOAD_DIR)
        if result.get("success"):
            logger.info(f"✅ Downloaded: {result.get('filename')}")
        else:
            logger.error(f"❌ Failed: {url} | Error: {result.get('error')}")

if __name__ == "__main__":
    main()
