"""Private standard streams for the independent Node provider's credential check."""
import json
import sys

from django.conf import settings
from django.http import QueryDict

from enterprise import issuer, stage_factors


def main():
    directory, port, origin, callback = issuer.configuration()
    if not stage_factors.required():
        raise RuntimeError("Use an isolated factor trial")
    settings.configure()
    challenges = stage_factors.Challenges(issuer.DIRECTORY, directory / "prover.json")
    print(json.dumps(dict(accounts=issuer.DIRECTORY, port=port, origin=origin, callback=callback,
                          client=issuer.CLIENT, acr=stage_factors.CLASS, amr=stage_factors.METHODS)), flush=True)
    for line in sys.stdin:
        fields = QueryDict(json.loads(line))
        subject = fields.get("subject")
        accepted = (len(fields.getlist("subject")) == 1 and subject in issuer.DIRECTORY
                    and challenges.accept(subject, fields))
        print(json.dumps(subject if accepted else None), flush=True)


if __name__ == "__main__":
    main()
