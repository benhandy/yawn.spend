"""One bounded daily snapshot, never inferred from invoices or payment records."""
import csv
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
import re

from django import forms

from .agent import day, quantity


class Policy(forms.Form):
    scope = forms.RegexField(label="Provider / account / contract", max_length=72,
                             regex=r"[A-Za-z0-9][A-Za-z0-9 ._/-]*\Z",
                             help_text="Use a fictional reference, never a credential.")
    kind = forms.ChoiceField(label="Measure", choices=[("USD", "USD spending"), ("credits", "Credits")])
    limit = quantity("Approved budget or included credits")
    rate = quantity("USD per excess credit · credits only, optional", price=True)
    start = day("First UTC day")
    end = day("Last UTC day")
    threshold = forms.IntegerField(label="Warn when usage reaches (%)", min_value=1, max_value=100, initial=90)
    lead_days = forms.IntegerField(label="Time to act (UTC days)",
        min_value=0, max_value=14, initial=3, required=False,
        help_text="0–14 calendar days, including weekends and holidays. Allow for partial days and local cutoffs. Over 3 days may trigger earlier, more frequent reviews.")
    interval = forms.TypedChoiceField(label="Check every", coerce=int, initial=60,
        choices=[(1, "Minute"), (15, "15 minutes"), (60, "Hour"), (1440, "24 hours")])
    catch_up = forms.BooleanField(required=False, label="Catch up on late local files",
        help_text="Check at midnight UTC and at least every 15 minutes while days are missing, up to 7 days after close. File errors slow retries. No live provider access.")
    export_time = forms.RegexField(
        required=False, regex=r"\A(?:[01][0-9]|2[0-3]):[0-5][0-9]\Z",
        label="Extra file check · UTC", widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        help_text="For a 24-hour schedule without catch-up. Pick a time just after your daily file usually arrives. Late files wait for the next check.")
    freshness = forms.IntegerField(label="Allowed reporting delay (days)", min_value=0, max_value=7, initial=0,
        help_text="Use 0 to require data through yesterday. Allow up to 7 extra days.")
    agree = forms.BooleanField(label="I checked these terms for one fictional account. The workspace owner is responsible.")

    def clean_lead_days(self):
        value = self.cleaned_data["lead_days"]
        return 3 if value is None else value

    def clean(self):
        data = super().clean()
        if data.get("export_time") and (data.get("interval") != 1440 or data.get("catch_up")):
            self.add_error("export_time", "Clear this time or choose 24 hours and turn off catch-up.")
        if data.get("kind") == "USD":
            if data.get("rate"):
                self.add_error("rate", "Leave this empty for a monetary budget.")
            if len(data.get("limit", "").partition(".")[2]) > 2:
                self.add_error("limit", "Use at most two decimal places for USD.")
        if "limit" in data and Decimal(data["limit"]) <= 0:
            self.add_error("limit", "Enter a positive approved amount.")
        if "start" in data and "end" in data and not 0 <= (data["end"]-data["start"]).days <= 365:
            self.add_error("end", "Choose a cycle of one to 366 days.")
        return data

    def values(self):
        return {k: v.isoformat() if isinstance(v, date) else v
                for k, v in self.cleaned_data.items() if k != "agree" and (k != "export_time" or v)}


def sample_policy(today):
    start = today - timedelta(days=14)
    return dict(scope="Northstar / production", kind="USD", limit="180000", rate="",
                start=start.isoformat(), end=(start+timedelta(days=29)).isoformat(),
                interval=1, threshold=95, freshness=0, paused=False, synthetic=True)


def sample_rows(policy, today):
    start = date.fromisoformat(policy["start"])
    return [[(start + timedelta(days=i)).isoformat(), "4500" if i < 7 else "8000" if i < 14 else "5000"]
            for i in range(min(30, (today - start).days))]


def snapshot(upload, policy):
    if not upload or not upload.name.lower().endswith(".csv") or upload.size > 65536:
        raise ValueError("Choose a UTF-8 CSV of at most 64 KiB.")
    try:
        reader = csv.reader(StringIO(upload.read().decode("utf-8-sig"), newline=""), strict=True)
        if next(reader, []) != ["date", "scope", "unit", "amount"]:
            raise ValueError("Use exactly these columns in order — date,scope,unit,amount.")
        rows = []
        for i, record in enumerate(reader, 2):
            if len(record) != 4 or i > 367:
                raise ValueError(f"Check row {i}. Use four columns and at most 366 complete days.")
            when, scope, unit, value = record
            if (scope, unit) != (policy["scope"], policy["kind"]):
                raise ValueError(f"Row {i} has a different scope or unit. Keep accounts and units separate.")
            expected = date.fromisoformat(policy["start"]) + timedelta(days=i-2)
            if when != expected.isoformat():
                raise ValueError(f"Expected {expected} on row {i}. Check for a gap or repeated day.")
            places = 2 if unit == "USD" else 6
            if not re.fullmatch(rf"[0-9]{{1,12}}(?:\.[0-9]{{1,{places}}})?", value):
                raise ValueError(f"Check the amount on row {i}. Use unsigned daily usage in the selected unit.")
            normalized = format(Decimal(value).normalize(), "f")
            rows.append([when, normalized])
    except (csv.Error, UnicodeError, OverflowError):
        raise ValueError("Check the CSV encoding, dates and quoting.") from None
    if not rows:
        raise ValueError("Include at least one complete UTC day.")
    return rows
