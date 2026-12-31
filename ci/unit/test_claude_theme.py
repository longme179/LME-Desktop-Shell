"""Unit tests for the Claude editorial surface theme catalog and WCAG contrast."""
import json
import pathlib
import re
import shutil
import subprocess
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _luminance(hex_color: str) -> float:
    r = int(hex_color[1:3], 16) / 255.0
    g = int(hex_color[3:5], 16) / 255.0
    b = int(hex_color[5:7], 16) / 255.0
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast(fg: str, bg: str) -> float:
    l1, l2 = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _load_theme_logic_claude_defaults() -> dict:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("node binary is required to verify ThemeLogic.js parity")
    script = (
        "const fs = require('fs');"
        "const vm = require('vm');"
        "const src = fs.readFileSync(process.argv[1], 'utf8').replace(/^\\s*\\.pragma\\b.*$/gm, '');"
        "const ctx = vm.createContext({});"
        "vm.runInContext(src, ctx);"
        "process.stdout.write(JSON.stringify(vm.runInContext('DEFAULT_CLAUDE_THEMES', ctx)));"
    )
    proc = subprocess.run(
        [node, "-e", script, str(REPO_ROOT / "qml/theme/ThemeLogic.js")],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


class ClaudeThemeCatalogTests(unittest.TestCase):
    def test_claude_theme_tokens_complete_valid_and_contrasting(self):
        theme_path = REPO_ROOT / "config/claude-theme.json"
        self.assertTrue(theme_path.is_file(), "config/claude-theme.json must exist")
        doc = json.loads(theme_path.read_text(encoding="utf-8"))
        self.assertEqual(doc.get("version"), 1)
        self.assertIn("light", doc)
        self.assertIn("dark", doc)

        token_catalog = json.loads((REPO_ROOT / "config/theme-tokens.json").read_text(encoding="utf-8"))
        required_tokens = {
            token
            for group in token_catalog["colors"]
            for token in group["tokens"]
        } | {"accent"}

        for mode in ("light", "dark"):
            palette = doc[mode]
            self.assertIsInstance(palette, dict)
            missing = required_tokens - set(palette.keys())
            self.assertEqual(missing, set(), f"Missing tokens in claude-theme.{mode}: {sorted(missing)}")
            for key, value in palette.items():
                self.assertIsInstance(value, str, f"{mode}.{key} must be a hex string")
                self.assertRegex(value, HEX_RE, f"{mode}.{key}={value!r} must be #RRGGBB")

            self.assertGreaterEqual(_contrast(palette["text"], palette["panel"]), 10.0, f"{mode} text on panel")
            self.assertGreaterEqual(_contrast(palette["text"], palette["cardFill"]), 9.0, f"{mode} text on cardFill")
            self.assertGreaterEqual(_contrast(palette["text"], palette["primaryContainer"]), 7.0, f"{mode} text on primaryContainer")
            self.assertGreaterEqual(_contrast(palette["muted"], palette["panel"]), 4.5, f"{mode} muted on panel")
            self.assertGreaterEqual(_contrast(palette["muted"], palette["cardFill"]), 4.5, f"{mode} muted on cardFill")
            self.assertGreaterEqual(_contrast(palette["workspaceText"], palette["workspaceActive"]), 10.0, f"{mode} workspace")
            self.assertGreaterEqual(_contrast(palette["onPrimary"], palette["accent"]), 3.0, f"{mode} onPrimary on accent")
            self.assertGreaterEqual(_contrast(palette["onPrimary"], palette["buttonSelected"]), 3.5, f"{mode} onPrimary on buttonSelected")
            self.assertGreaterEqual(_contrast(palette["buttonText"], palette["buttonFill"]), 9.0, f"{mode} buttonText")

        self.assertEqual(doc["light"]["background"].lower(), "#faf9f5")
        self.assertEqual(doc["light"]["cardFill"].lower(), "#ffffff")
        self.assertEqual(doc["light"]["accent"].lower(), "#c6613f")
        self.assertEqual(doc["dark"]["background"].lower(), "#141413")
        self.assertEqual(doc["dark"]["panel"].lower(), "#1d1c1b")
        self.assertEqual(doc["dark"]["cardFill"].lower(), "#262523")
        self.assertEqual(doc["dark"]["buttonFill"].lower(), "#30302e")
        self.assertEqual(doc["dark"]["accent"].lower(), "#d97757")
        self.assertEqual(doc["dark"]["buttonSelected"].lower(), "#c96442")
        self.assertGreater(_luminance(doc["light"]["panel"]), 0.85)
        self.assertLess(_luminance(doc["dark"]["panel"]), 0.05)

    def test_claude_surface_ladder_is_monotonic(self):
        doc = json.loads((REPO_ROOT / "config/claude-theme.json").read_text(encoding="utf-8"))
        light = doc["light"]
        dark = doc["dark"]
        self.assertLess(_luminance(light["surfaceContainer"]), _luminance(light["panel"]))
        self.assertLess(_luminance(light["panel"]), _luminance(light["cardFill"]))
        self.assertLess(_luminance(dark["surfaceContainer"]), _luminance(dark["panel"]))
        self.assertLess(_luminance(dark["panel"]), _luminance(dark["cardFill"]))
        self.assertLess(_luminance(dark["cardFill"]), _luminance(dark["buttonFill"]))

    def test_theme_logic_defaults_match_claude_theme_catalog(self):
        doc = json.loads((REPO_ROOT / "config/claude-theme.json").read_text(encoding="utf-8"))
        defaults = _load_theme_logic_claude_defaults()
        self.assertEqual(defaults.get("light"), doc["light"])
        self.assertEqual(defaults.get("dark"), doc["dark"])


if __name__ == "__main__":
    unittest.main()
