# Adaptation du Makefile Python Windows de Darkzveller/Projet_python_makefile_example.
.DEFAULT_GOAL := help
PY_CONFIG := .make-python-version
-include $(PY_CONFIG)
PY ?= 3.11
PYTHON_LAUNCHER ?= py
VENV_DIR ?= py$(PY)
SRC ?= src/main.py
REQ ?= requirements.txt
LOCK_FILE ?= requirements.lock.txt
ARGS ?=
# Distribution Windows (NAPS2 reste une installation externe).
ISCC ?= C:/Program Files (x86)/Inno Setup 6/ISCC.exe
PYINSTALLER_REQ ?= pyinstaller>=6.11,<7
PYINSTALLER_FLAGS := --noconfirm --clean --windowed --copy-metadata PySide6 --copy-metadata PyMuPDF --copy-metadata Pillow
VENV_PYTHON := $(VENV_DIR)/Scripts/python.exe
ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
.SHELLFLAGS := /C
endif
.PHONY: help setup check-python venv install reinstall run shell on off upgrade freeze info list-python clean clear rebuild select-python reset-python test demo doctor build-tools build build-single installer release clean-build check-inno
help:
	@echo PrintStudio - Windows
	@echo make setup PY=3.11   Creer le venv et installer
	@echo make run             Lancer PrintStudio
	@echo make demo            Tester sans materiel
	@echo make doctor          Diagnostiquer les dependances
	@echo make test            Executer les tests
	@echo make build           Generer dist/PrintStudio/PrintStudio.exe
	@echo make build-single    Generer dist/PrintStudio_Portable.exe
	@echo make installer       Generer release/PrintStudio_Setup.exe
	@echo make release         Generer le portable et installateur
	@echo make clean-build     Supprimer les sorties de compilation
	@echo make shell / clean / rebuild / freeze / info / list-python
check-python:
	@$(PYTHON_LAUNCHER) -$(PY) --version >nul 2>&1 || (echo [ERREUR] Python $(PY) introuvable. Utilisez make list-python. & exit /b 1)
list-python:
	@$(PYTHON_LAUNCHER) -0p 2>nul || $(PYTHON_LAUNCHER) list
venv: check-python
	@if not exist "$(VENV_PYTHON)" ($(PYTHON_LAUNCHER) -$(PY) -m venv "$(VENV_DIR)" && "$(VENV_PYTHON)" -m pip install --upgrade pip setuptools wheel)
	@echo PY := $(PY)>"$(PY_CONFIG)"
select-python: check-python
	@echo PY := $(PY)>"$(PY_CONFIG)"
reset-python:
	@if exist "$(PY_CONFIG)" del /Q "$(PY_CONFIG)"
setup: install
	@echo [OK] Projet pret. Lancez make run
install: venv
	@"$(VENV_PYTHON)" -m pip install -r "$(REQ)"
reinstall: venv
	@"$(VENV_PYTHON)" -m pip install --upgrade --force-reinstall -r "$(REQ)"
upgrade: venv
	@"$(VENV_PYTHON)" -m pip install --upgrade pip setuptools wheel
freeze: venv
	@"$(VENV_PYTHON)" -m pip freeze > "$(LOCK_FILE)"
run: install
	@"$(VENV_PYTHON)" "$(SRC)" $(ARGS)
demo: install
	@"$(VENV_PYTHON)" "$(SRC)" --demo $(ARGS)
doctor: install
	@"$(VENV_PYTHON)" "$(SRC)" --doctor
test: install
	@"$(VENV_PYTHON)" -m unittest discover -s tests -v
shell: venv
	@powershell.exe -NoLogo -NoExit -ExecutionPolicy Bypass -Command "& '.\$(VENV_DIR)\Scripts\Activate.ps1'"
on: shell
off:
	@echo Tapez exit ou deactivate dans le terminal actif.
info:
	@echo Python $(PY) - Venv $(VENV_DIR) - Script $(SRC) - Requirements $(REQ)
clean:
	@if exist "$(VENV_DIR)" powershell.exe -NoProfile -Command "Remove-Item -LiteralPath '$(VENV_DIR)' -Recurse -Force"
clear: clean
rebuild: clean
	@$(MAKE) setup PY=$(PY)

# -----------------------------------------------------------------------------
# Compilation Windows : PyInstaller et Inno Setup
# -----------------------------------------------------------------------------
build-tools: install
	@"$(VENV_PYTHON)" -m pip install "$(PYINSTALLER_REQ)"

build: build-tools
	@"$(VENV_PYTHON)" -m PyInstaller $(PYINSTALLER_FLAGS) --onedir --name PrintStudio --distpath dist --workpath build "$(SRC)"
	@echo [OK] dist/PrintStudio/PrintStudio.exe

build-single: build-tools
	@"$(VENV_PYTHON)" -m PyInstaller $(PYINSTALLER_FLAGS) --onefile --name PrintStudio_Portable --distpath dist --workpath build "$(SRC)"
	@echo [OK] dist/PrintStudio_Portable.exe

# ISCC peut etre un chemin absolu ou ISCC.exe accessible dans PATH.
check-inno:
	@if not exist "$(ISCC)" (where "$(ISCC)" >nul 2>&1 || (echo [ERREUR] ISCC introuvable. Installez Inno Setup ou indiquez ISCC=chemin. & exit /b 1))

installer: check-inno build
	@"$(ISCC)" "installer.iss"
	@echo [OK] release/PrintStudio_Setup.exe

# Executions sequentielles, meme si make est appele avec -j.
release:
	@$(MAKE) installer PY=$(PY)
	@$(MAKE) build-single PY=$(PY)

clean-build:
	@if exist "build" rmdir /S /Q "build"
	@if exist "dist" rmdir /S /Q "dist"
	@if exist "release" rmdir /S /Q "release"
	@if exist "PrintStudio.spec" del /Q "PrintStudio.spec"
	@if exist "PrintStudio_Portable.spec" del /Q "PrintStudio_Portable.spec"
