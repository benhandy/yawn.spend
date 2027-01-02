"""Only public parsing rules. No business metadata or example-specific advice."""
import json

from enterprise.daily_columns import HEADINGS
from opportunities import intake
from pilot import finance
from pilot.export_advice import GUIDES, LAYOUT

# These expressions use the common Python and ECMAScript ASCII subset.
RULES = json.dumps(dict(daily=HEADINGS, layout=LAYOUT, guides=GUIDES, aliases=intake.ALIASES, reserved=finance.RESERVED.pattern,
                        compact=finance.COMPACT.pattern, providers=intake.MAX_PROVIDERS,
                        rows=finance.MAX_ROWS), separators=(",", ":"))
