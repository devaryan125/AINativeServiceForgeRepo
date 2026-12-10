@echo off
REM ServiceForge Orchestration CLI Wrapper for Windows
REM Convenience script for running the forge.py orchestrator
REM
REM Usage:
REM   forge.bat "develop this feature: add login"    (Natural prompt - recommended)
REM   forge.bat develop "add login"                  (Command format)
REM   forge.bat status                                (Status command)

python -m pipeline.forge %*
