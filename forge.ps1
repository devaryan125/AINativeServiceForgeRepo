#!/usr/bin/env pwsh
# ServiceForge Orchestration CLI Wrapper for PowerShell
# Convenience script for running the forge.py orchestrator
#
# Usage:
#   ./forge.ps1 "develop this feature: add login"    # Natural prompt (recommended)
#   ./forge.ps1 develop "add login"                  # Command format
#   ./forge.ps1 status                                # Status command

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
python -m pipeline.forge $args
