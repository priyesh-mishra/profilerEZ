#!/usr/bin/env python3
"""
profilerEZ – Reddit user profiler bot
Run: python main.py
"""

import logging
import sys

import config
from bot import run

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("profilerEZ.log"),
    ],
)

if __name__ == "__main__":
    try:
        config.validate()
    except EnvironmentError as e:
        print(f"\n❌ Configuration error:\n{e}\n")
        sys.exit(1)

    run()
