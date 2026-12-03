#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ponto de entrada: python app_livro_caixa.py --planilha monitor.xlsx [--xmls lote.zip] [--config cliente.json]"""
import sys

from livro_caixa.cli import main

if __name__ == "__main__":
    sys.exit(main())
