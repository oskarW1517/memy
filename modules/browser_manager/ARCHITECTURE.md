# Browser manager (Block 2)

## Stack

- **Selenium 4** with **Selenium Manager** (`webdriver.Chrome()` — no manual chromedriver path)
- **System Chrome** (regular installed browser)
- **No** Playwright, anti-detect stacks, or fingerprint spoofing

## Profile persistence

```python
options.add_argument(f"--user-data-dir={chrome_user_data_dir(persona_id, mode)}")
```

| Mode | Profile directory |
| ---- | ----------------- |
| `authenticated` | `browser_profiles/{persona}/chrome-data` |
| `anonymous` | `browser_profiles/{persona}/chrome-data-anonymous` |

Separate native profiles — **no** cookie export/import or `driver.add_cookie()` persistence layers.

## Lifecycle

1. `scan_profile_locks` / `ensure_profile_unlocked`
2. `create_chrome_driver` (Selenium Manager resolves driver)
3. `apply_viewport` + light `random_sleep`
4. Scraper work
5. `driver.quit()` — profile remains on disk

## Crash recovery

If `SingletonLock` / related files exist:

- Stop safely (`ProfileLockError`)
- Print paths
- Prompt: retry / abort / show paths
- **Never** auto-delete profile or lock files

## Humanization (V1)

- `random_sleep`, `idle_pause`
- `pick_viewport` / `apply_viewport`
- `smooth_scroll` (incremental JS scroll)

Not implemented: fake mouse paths, fingerprint rotation, anti-detect browsers.
