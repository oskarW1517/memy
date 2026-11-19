# browser_manager

Block 2 implementation. See [ARCHITECTURE.md](ARCHITECTURE.md) and [stage-notes/block-02.txt](../../stage-notes/block-02.txt).

```python
from modules.browser_manager import BrowserManager, BrowserSessionMode

manager = BrowserManager()
with manager.open_session("persona-1", BrowserSessionMode.AUTHENTICATED) as driver:
    driver.get("https://example.com")
```
