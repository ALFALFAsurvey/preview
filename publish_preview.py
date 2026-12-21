"""
publish_preview.py
==================
Copies the last COMMITTED version of a branch to a separate GitHub repository
so others can review it as a web page. The live site is not touched.

The preview copy differs from the branch in these ways only:
  - every HTML page gets a tag asking search engines not to list it
  - README.md is replaced with a short staging notice
  - files in EXCLUDED_FILES are left out
  - an empty .nojekyll file is added, so GitHub serves the files as they are

Each run REPLACES everything in the preview repository, including its history,
with a single commit.

Usage:
    python publish_preview.py      # build and report only, while DRY_RUN = True
    Set DRY_RUN = False to push.
"""

import io
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
DRY_RUN = True

SOURCE_BRANCH = "beautify-homepage"
PREVIEW_REMOTE = "git@github.com:ALFALFAsurvey/preview.git"
PREVIEW_BRANCH = "main"

# Neutral author, so no personal name or email is published in the commit.
COMMIT_NAME = "ALFALFA preview"
COMMIT_EMAIL = "alfalfa-preview@example.invalid"

# The Google file proves ownership of the live site to Google; it has no use here.
EXCLUDED_FILES = ["googleded51f1018be5364.html"]

# A robots.txt inside a subfolder site is ignored by crawlers, so the request
# has to be on each page.
NOINDEX_TAG = b'<meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex">'

README_TEXT = """# Preview (staging only)

This repository is for staging potential future updates to the ALFALFA Legacy
website so they can be reviewed. Its content is a draft and may change or be
removed at any time.

The official site is https://alfalfasurvey.github.io/
"""

# Where to put the tag: after the first of these that a page contains.
INSERT_AFTER_PATTERNS = [rb"<head(\s[^>]*)?>", rb"<html(\s[^>]*)?>", rb"<!doctype[^>]*>"]


def run_git(arguments, folder):
    """Run a git command and stop if it fails."""
    return subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True).stdout


def add_noindex_tag(page_bytes):
    """Insert the tag. Works on raw bytes because old pages use mixed encodings."""
    for pattern in INSERT_AFTER_PATTERNS:
        match = re.search(pattern, page_bytes, re.IGNORECASE)
        if match:
            return page_bytes[:match.end()] + b"\n" + NOINDEX_TAG + page_bytes[match.end():]
    return NOINDEX_TAG + b"\n" + page_bytes


def build_preview(folder):
    """Fill the folder with the preview copy and return the number of tagged pages."""
    archive = run_git(["archive", SOURCE_BRANCH], REPO_ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as branch_files:
        branch_files.extractall(folder)

    for excluded_file in EXCLUDED_FILES:
        (folder / excluded_file).unlink(missing_ok=True)
    (folder / "README.md").write_text(README_TEXT)
    (folder / ".nojekyll").touch()

    tagged_pages = 0
    for page in folder.rglob("*"):
        if page.is_file() and page.suffix.lower() in (".html", ".htm"):
            page.write_bytes(add_noindex_tag(page.read_bytes()))
            tagged_pages += 1
    return tagged_pages


def main():
    with tempfile.TemporaryDirectory() as temporary_folder:
        folder = Path(temporary_folder)
        tagged_pages = build_preview(folder)
        total_megabytes = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6
        print(f"Built {SOURCE_BRANCH}: {tagged_pages} pages tagged, {total_megabytes:.0f} MB")
        if DRY_RUN:
            print("DRY_RUN = True: nothing was pushed.")
            return

        run_git(["init", "-q", "-b", PREVIEW_BRANCH], folder)
        # --force: include files even if the branch's .gitignore matches them
        run_git(["add", "--all", "--force"], folder)
        run_git(["-c", f"user.name={COMMIT_NAME}", "-c", f"user.email={COMMIT_EMAIL}",
                 "commit", "-q", "-m", "Staging copy for review"], folder)
        run_git(["push", "--force", PREVIEW_REMOTE, f"{PREVIEW_BRANCH}:{PREVIEW_BRANCH}"], folder)
        print(f"Pushed to {PREVIEW_REMOTE}")


if __name__ == "__main__":
    main()
