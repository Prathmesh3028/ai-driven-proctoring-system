from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SebConfig:
    start_url: str
    allow_quit: bool = True
    show_taskbar: bool = False


def generate_seb_plist_xml(cfg: SebConfig) -> bytes:
    """
    Generates a minimal SEB config (plist XML) for Safe Exam Browser.
    This is intentionally minimal for competition demos.
    """
    allow_quit = "<true/>" if cfg.allow_quit else "<false/>"
    show_taskbar = "<true/>" if cfg.show_taskbar else "<false/>"

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>startURL</key>
  <string>{cfg.start_url}</string>

  <key>allowQuit</key>
  {allow_quit}

  <!-- Hardening (best-effort; exact keys vary by SEB version) -->
  <key>showTaskBar</key>
  {show_taskbar}
  <key>showReloadButton</key>
  <false/>
  <key>showURL</key>
  <false/>
  <key>allowPrint</key>
  <false/>
  <key>allowScreenCapture</key>
  <false/>
</dict>
</plist>
"""
    return xml.encode("utf-8")

