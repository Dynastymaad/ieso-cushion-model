@echo off
cd /d "%~dp0..\..\.."
if not exist nrg.json (
  echo nrg.json is missing in the Ontario-Cushion Model folder.
  echo Copy nrg.example.json to nrg.json, open it in Notepad and put in your NRGStream username and password, then run this again.
  pause
  exit /b 1
)
where python >nul 2>nul
if %errorlevel%==0 (python model\research\read_v6\get_nrg_units.py) else (py -3 model\research\read_v6\get_nrg_units.py)
pause
