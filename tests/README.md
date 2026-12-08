# tests

```
python -m unittest discover -s tests -v
```

`test_deliverables.py` rebuilds the ten scenes from `content/*.json` and asserts the
placement rules behind the acceptance criteria (bands, type floor, margins, no
overlap, member-count variable, no phone number, closed-door speakers, ink limit).
The `PrintedFiles` cases additionally read `out/pdf/*.pdf` and check the boxes and
colour operators; they skip themselves when the PDFs are not built yet.
