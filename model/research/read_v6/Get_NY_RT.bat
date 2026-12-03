@echo off
cd /d "%~dp0"
where python >nul 2>nul && (python get_ny_rt.py) || (py -3 get_ny_rt.py)
pause
