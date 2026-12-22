"""PDF Manager - offline, verifiable PDF tools for Windows.

Design principles (see docs/DECISIONS.md):
  * originals are never modified; outputs are written atomically to new files
  * every lossy step is verified (structure, render, text, OCR, numbers) and
    rolled back to a safer result when a check fails
  * external engines run as separate, resource-limited processes
"""

__version__ = "1.1.0"
APP_NAME = "PDF Manager"
