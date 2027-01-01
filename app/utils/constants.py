from app import __version__

APP_TITLE = f"TextEditor {__version__}"
AUTOSAVE_INTERVAL = 300_000
FILE_FILTERS = (
    "Текстовые файлы (*.txt);;Python (*.py);;HTML (*.html *.htm);;"
    "CSS (*.css);;JavaScript (*.js);;JSON (*.json);;Markdown (*.md);;Все файлы (*)"
)
ENCODINGS = {
    "utf-8": "UTF-8", "cp1251": "Windows-1251", "cp1252": "Windows-1252",
    "latin-1": "ISO-8859-1", "utf-16-le": "UTF-16 LE", "utf-16-be": "UTF-16 BE",
    "utf-32-le": "UTF-32 LE", "utf-32-be": "UTF-32 BE",
}
