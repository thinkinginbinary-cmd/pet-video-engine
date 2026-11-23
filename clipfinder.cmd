@echo off
rem Clip finder launcher. Example: clipfinder find --subject "golden retriever" --run golden-test
set "PYTHONPATH=%~dp0tools"
"%~dp0tools\.venv\Scripts\python.exe" -m clipfinder %*
