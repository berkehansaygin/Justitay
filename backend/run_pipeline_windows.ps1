Set-Location $PSScriptRoot
. .\.venv\Scripts\Activate.ps1

python scraper.py
python clean_text.py
python insert_data.py
