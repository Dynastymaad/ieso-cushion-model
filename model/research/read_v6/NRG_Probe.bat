@echo off
cd /d "%~dp0..\..\.."
where python >nul 2>nul
if %errorlevel%==0 (python model\research\read_v6\nrg_probe_units.py) else (py -3 model\research\read_v6\nrg_probe_units.py)
pause
