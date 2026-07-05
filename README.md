# 📂 SortAI — Smart File Organizer

> Stop staring at your messy Downloads folder. SortAI analyzes **file content** — not just names and extensions — to intelligently organize your files.

```
  BEFORE                              AFTER
  ──────                              ─────
  ~/Downloads/                        ~/Downloads/
  ├── IMG_2039.jpg                    ├── 📸 Photos/
  ├── report_final_v2.pdf             │   ├── vacation_beach_2024.jpg
  ├── IMG_2040.jpg                    │   └── family_dinner.jpg
  ├── homework.docx                   │
  ├── song.mp3                        ├── 📄 Documents/
  ├── vacation.jpg                    │   ├── Q4_Financial_Report.pdf
  ├── main.py                         │   └── Essay_Literature.docx
  ├── archive.zip                     │
  ├── screenshot_2024.png             ├── 🎵 Music/
  ├── notes.txt                       │   └── bohemian_rhapsody.mp3
  ├── old_report.pdf                  │
  ├── project.tar.gz                  ├── 💻 Code/
  ├── README.md                       │   └── webapp/main.py
  ├── random_file.dat                 │
  └── photo_of_cat.png                ├── 📦 Archives/
                                      │   ├── project_backup.zip
                                      │   └── source_code.tar.gz
                                      │
                                      └── 🗑️ Duplicates/
                                          └── report_final_v2 (copy 1).pdf
```

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **Content Analysis** | Reads inside files — EXIF from images, text from PDFs, metadata from media |
| **Smart Categorization** | Groups files by what they *are*, not what they're named |
| **Duplicate Detection** | SHA-256 hashing + content similarity scoring |
| **YAML Rules Engine** | Write custom rules to control exactly how files are sorted |
| **Dry-Run Mode** | Preview every action before touching a single file |
| **Undo Support** | Every operation is logged — reverse it with one command |
| **Watch Mode** | Monitors folders and auto-organizes new files in real-time |
| **HTML Reports** | Beautiful charts showing file breakdown, duplicates, and stats |

---

## 🚀 Quick Start

### Install

```bash
pip install sortai
```

Or from source:

```bash
git clone https://github.com/yourname/sortai.git
cd sortai
pip install -e .
```

### Scan a Directory

```bash
# See what's in your Downloads folder
sortai scan ~/Downloads

# Output a detailed report
sortai scan ~/Downloads --output report.html
```

### Organize Files

```bash
# Preview what would happen (dry-run)
sortai organize ~/Downloads --dry-run

# Actually move files
sortai organize ~/Downloads

# Use a custom rules file
sortai organize ~/Downloads --rules my_rules.yaml
```

### Find Duplicates

```bash
# List duplicate files
sortai duplicates ~/Downloads

# Auto-remove duplicates (keeps newest)
sortai duplicates ~/Downloads --remove
```

### View Stats

```bash
sortai stats ~/Downloads
```

### Watch Mode

```bash
# Auto-organize as new files arrive
sortai watch ~/Downloads

# With custom rules
sortai watch ~/Downloads --rules my_rules.yaml
```

### Undo

```bash
# Undo the last organize operation
sortai undo

# Undo a specific operation by ID
sortai undo --operation-id 3
```

---

## ⚙️ Configuration

Create `~/.sortai/config.yaml` or pass `--config` to any command:

```yaml
# Default destination base
output_dir: ~/Sorted

# Categories and their destination folders
categories:
  photos: ~/Sorted/Photos
  documents: ~/Sorted/Documents
  music: ~/Sorted/Music
  videos: ~/Sorted/Videos
  code: ~/Sorted/Code
  archives: ~/Sorted/Archives
  fonts: ~/Sorted/Fonts
  other: ~/Sorted/Other

# Duplicate handling
duplicates:
  enabled: true
  strategy: keep_newest  # keep_newest, keep_oldest, keep_largest
  trash_dir: ~/Sorted/.Duplicates

# Watch mode
watch:
  debounce_seconds: 5
  recursive: true

# Rules file
rules_file: ~/.sortai/rules.yaml
```

### Custom Rules (`rules.yaml`)

```yaml
rules:
  - name: "Screenshots"
    match:
      filename_regex: "Screenshot.*\\.png$"
    action:
      move_to: "~/Sorted/Screenshots"
      rename: "screenshot_{date}_{counter}.png"

  - name: "Work Documents"
    match:
      content_contains: ["confidential", "internal use only"]
    action:
      move_to: "~/Sorted/Work"
      tag: "work"

  - name: "Large Videos"
    match:
      extension: [".mp4", ".mkv", ".avi"]
      min_size_mb: 500
    action:
      move_to: "~/Sorted/Videos/Large"
```

---

## 📁 Project Structure

```
sortai/
├── sortai/
│   ├── __init__.py
│   ├── core.py          # Core scanning and organization engine
│   ├── cli.py           # Click-based CLI
│   ├── rules.py         # YAML rules engine
│   ├── report.py        # HTML report generator
│   ├── watcher.py       # Directory watcher
│   └── analyzers/
│       ├── __init__.py
│       ├── image.py     # Image analysis (EXIF, faces)
│       ├── document.py  # PDF/DOCX content extraction
│       ├── code.py      # Programming language detection
│       ├── media.py     # Audio/video metadata
│       └── archive.py   # Archive content preview
├── tests/
│   └── test_core.py
├── rules/
│   └── default.yaml
├── Dockerfile
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

Copyright (c) 2024

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
