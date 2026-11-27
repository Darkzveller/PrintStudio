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
VENV_PYTHON := $(VENV_DIR)/Scripts/python.exe
ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
.SHELLFLAGS := /C
endif
.PHONY: help setup check-python venv install reinstall run shell on off upgrade freeze info list-python clean clear rebuild select-python reset-python test demo doctor
help:
	@echo PrintStudio - Windows
	@echo make setup PY=3.11   Creer le venv et installer
	@echo make run             Lancer PrintStudio
	@echo make demo            Tester sans materiel
	@echo make doctor          Diagnostiquer les dependances
	@echo make test            Executer les tests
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
