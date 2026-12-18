# Development

Run these commands from the repository root. Use Python 3.13 and [uv](https://docs.astral.sh/uv/). Node.js and Chromium are needed for the browser checks.

```sh
uv venv --python 3.13
uv pip install -r requirements-qa.txt
.venv/bin/coverage run manage.py test oic.acceptance oic.quality tests --noinput
.venv/bin/coverage report
npm install --prefix data/qa --ignore-scripts axe-core@4.14.1
.venv/bin/python -m playwright install chromium
.venv/bin/python manage.py test checks.browser --noinput
```

The local default is SQLite. [CI](../.github/workflows/checks.yml) uses PostgreSQL for concurrent reservations, enforces 95.01% line coverage on the configured application code and exercises the browser, policy matrix, document validators and API schema. Set `OIC_SCREENSHOTS=1` on the browser test command to refresh the screenshots from the isolated test database.

Keep source, comments and documentation in English. German interface strings and help live in [the German locale](../oic/locale/de/). After changing the catalog, rebuild it with GNU gettext and run the language tests.

```sh
msgfmt --check-format -o oic/locale/de/LC_MESSAGES/django.mo oic/locale/de/LC_MESSAGES/django.po
.venv/bin/python manage.py test oic.quality.test_languages
```

## Reference material

Open `docs/index.html` locally to read the design guide with its diagrams. Run `python tools/render.py` with Pandoc installed to rebuild it. Add `--diagrams` to regenerate the SVGs with Graphviz. The standalone [scenario comparison](../demo/invoice-checks.html) runs in a browser without the application.

The [review cases](review/README.md) exercise the policy independently of Django. The [technical review](review/Technical-review.pdf) describes the assumptions behind them. The original reference files are preserved at the `referenz-0.1` tag.
