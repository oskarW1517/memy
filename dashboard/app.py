"""
Flask dashboard — Block 9.

Block 0: minimal stub only; routes added in later blocks.
"""

from __future__ import annotations

from flask import Flask, render_template_string

app = Flask(__name__)

_STUB_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Meme Engine</title>
</head>
<body>
  <h1>Meme Engine Dashboard</h1>
  <p>Block 0 skeleton — dashboard UI arrives in Block 9.</p>
</body>
</html>
"""


@app.route("/")
def index() -> str:
    return render_template_string(_STUB_HTML)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
