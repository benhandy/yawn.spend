"""Package the simulated founder desk, separately from all site targets."""
import base64
import hashlib
import json
from pathlib import Path
import re

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STUDY = {"fieldwork": "Prepare a founder call", "protocol": "Lock the study",
         "cards": "Supervise the exercise", "proposition": "Decide what to fund"}
TOPICS = {
    "interview": "Conduct the interview", "tasks": "Compare workflows", "scorecard": "Grade evidence",
    "trust": "Participant trust sheet", "drafts": "Unsent outreach", "partners": "Design partners",
    "pricing": "Discuss pricing", "hypotheses": "Test a hypothesis", "segments": "Choose a segment",
    "providers": "Provider controls", "competition": "Alternatives", "positioning": "Explain the product",
    "decision": "Founder decisions", **STUDY,
}


def encode(data):
    return base64.b64encode(data).decode("ascii")


def digest(data):
    return "'sha256-" + encode(hashlib.sha256(data.encode()).digest()) + "'"


def build():
    guide = {}
    for key in TOPICS:
        raw = (ROOT.parent / "docs/research" / ("productivity82" if key in STUDY else "customer81") / (key + ".md")).read_text()
        html = markdown.markdown(raw, extensions=["tables", "sane_lists", "fenced_code"])
        # Source citations remain readable as text. Never follow a network link in a session.
        html = re.sub(r'<a href="([^"]+)">(.*?)</a>', r'\2 <small>〔\1〕</small>', html, flags=re.S)
        if re.search(r'<(?:script|style|iframe|img|a |form|input|object|embed|link|base|meta)', html, re.I):
            raise ValueError("Unexpected markup in " + key)
        guide[key] = html.replace('<table>', '<div class="scroll" role="region" aria-label="Comparison" tabindex="0"><table>').replace('</table>', '</table></div>')
    assets = dict(titles=TOPICS, guide=guide, cases=json.loads((HERE / 'scenarios.json').read_text()))
    code = 'const {titles,guide,cases}=' + json.dumps(assets).replace('<', r'\u003c') + ';\n'
    code += '\n'.join((HERE / (name + '.js')).read_text() for name in ('model', 'productivity', 'practice', 'pairs', 'economics', 'desk'))
    style = (HERE / 'desk.css').read_text().replace('FONT', encode((ROOT / 'web/inter.woff2').read_bytes()))
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'none'; "
              f"img-src data:; font-src data:; style-src {digest(style)}; script-src {digest(code)}")
    return ((HERE / 'desk.html').read_text().replace('POLICY', policy).replace('STYLE', style)
            .replace('MARK', encode((ROOT / 'web/mark.svg').read_bytes())).replace('SCRIPT', code))


if __name__ == '__main__':
    path = ROOT / 'reports/founder.html'
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Use a regular report path.')
    path.parent.mkdir(exist_ok=True)
    path.write_text(build())
    print(path)
