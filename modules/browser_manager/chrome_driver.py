from __future__ import annotations

from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.webdriver import WebDriver

from modules.browser_manager.config import BrowserConfig, load_browser_config
from modules.browser_manager.persona import chrome_user_data_dir
from modules.browser_manager.session_mode import BrowserSessionMode

def build_chrome_options(
    persona_id: str,
    mode: BrowserSessionMode,
    config: BrowserConfig | None = None,
) -> Options:
    cfg = config or load_browser_config()
    profile_path: Path = chrome_user_data_dir(persona_id, mode)

    options = Options()
    options.add_argument(f"--user-data-dir={profile_path}")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--disable-dev-shm-usage")

    if not cfg.headed:
        raise ValueError(
            "Headless mode is disabled in V1 (PRD requires headed browser)."
        )

    return options

def create_chrome_driver(
    persona_id: str,
    mode: BrowserSessionMode,
    config: BrowserConfig | None = None,
) -> WebDriver:
    cfg = config or load_browser_config()
    options = build_chrome_options(persona_id, mode, cfg)

    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(cfg.page_load_timeout_sec)
    driver.set_script_timeout(cfg.script_timeout_sec)
    return driver
