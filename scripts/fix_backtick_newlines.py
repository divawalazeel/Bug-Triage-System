from pathlib import Path

PATH = Path("data/bugs.csv")
text = PATH.read_text()
if "`n" in text:
    PATH.write_text(text.replace("`n", "\n"))
