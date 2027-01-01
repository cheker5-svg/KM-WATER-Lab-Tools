# KM WATER Lab Tools — WaterLab Units

**Initial release (0.1.0).** Licensed under [MIT](LICENSE). [Русская версия](README.ru.md).

An independent Python library and command-line tool for preserving laboratory measurement semantics when standardizing exported water-analysis tables. An inequality is not a measurement, a range is not its midpoint, and a missing field is not zero. No network access or runtime dependencies.

## Quick start (Python 3.10+)

From the extracted project directory, without installation:

```sh
python -m waterlab_units examples/synthetic.csv
python -m waterlab_units examples/synthetic.json -o normalized.json --strict
python -m waterlab_units data.csv --delimiter ';' --output-format csv -o normalized.csv
python -m unittest discover -s tests -v
```

For installation inside an environment you control: `python -m pip install .`, then use `waterlab-units --help`. Build uses setuptools; runtime uses only the standard library. The project is not published to a package index. On Windows, use `py -3` if `python` is unavailable.

Input is UTF-8 CSV (optional BOM, headers `indicator,result,unit`) or a JSON array of records with the same keys. Quote CSV decimal commas when using comma delimiters, or supply `--delimiter ';'`. Extra columns, including source identifiers/methods, are retained unchanged in `original`. Use strings for measurement values in JSON to retain exact decimal precision. Numeric JSON inputs may lose lexical precision; floating input is warned. Separate laboratory uncertainty columns are preserved but are not automatically merged. No OCR is done.

```python
from waterlab_units import normalize_record
r = normalize_record({"indicator": "Synthetic analyte", "result": "<0,042",
                      "unit": "мг/дм³", "method": "synthetic"}, row=1)
assert r["normalized"]["upper"] == "0.042"
assert r["normalized"]["value"] is None
assert r["normalized"]["operator"] == "lt"
```

## Interpretation contract

| Input | Meaning retained |
|---|---|
| `1,250` or `1.250` | exact decimal text `1.250` |
| `<0,042`, `≥2.1` | distinct lower/upper endpoint and strict/inclusive operator |
| `1.2–2.8` | range endpoints; no midpoint and no implicit closed/open claim |
| `1.50 ± 0.10` | value plus stated uncertainty, not a confidence interval |
| blank, ND, illegible string | raw value kept; parsed numeric fields null, warning |
| mg/dm³ or мг/дм³ | mg/L, exact identity of volume units |
| mg O₂/L or мгО₂/л | mg O2/L; separate reporting basis |
| °Ж, °dH, °fH, °eH, mmol/L | stay distinct; no factor applied across hardness scales |
| degrees, градусы, ° | scale unspecified; no inference from the printed limit |
| Nitrate as N, аммиак по азоту, mg N/L | N reporting basis; no conversion to NH₃, NH₄, NO₂, NO₃ |
| Nitrate as NO3 or mg NO₃/L | explicitly reported NO3 basis; no conversion to N |
| bare Nitrate or NH4 label with mg/L | basis unspecified; no guess |
| conflicting explicit basis | warning; unresolved basis |
| NTU, FNU, ЕМФ | preserved as distinct, no numeric conversion |

The parser accepts ASCII digits, one decimal separator, signs and the documented operators. Thousands grouping, exponent notation, qualitative statements, mixed units, and unfamiliar tokens are not interpreted. If a number like `1,000` is intended as a thousands-grouped integer, convert the input in a verified preprocessing step: this parser treats commas as decimals. No case folding of SI prefixes (e.g. Mg is not mg). Unit recognition is a small explicit whitelist, not a universal unit system. The nutrient detector is deliberately limited to common Russian/English names and formula tokens. A recognized unit is not proof of correct chemistry. Review the original and warnings.

## Output and CLI behavior

JSON output is an array containing four fields per row: `original` (input fields), `normalized` (`kind`, `value`, `lower`, `upper`, `uncertainty`, `operator`, `unit`, `basis`), `provenance` (1-based data-row index, normalization steps), `warnings` (machine-readable codes). Decimal values are strings; absent numeric values are null. CSV output has those same four columns, each cell containing serialized JSON to avoid flattening structured data or directly exporting formula-like raw spreadsheet cells. Decode cells as JSON when consuming CSV.

CLI defaults to stdout and never overwrites an existing output file. Use `-` for stdin/stdout and `--input-format` with stdin. Exit codes: 0 processed; 1 input/output error; 2 warnings when `--strict` is used (or invalid CLI arguments). Strict mode still writes the complete output. Duplicate CSV headers, inconsistent CSV field counts, invalid JSON structure, duplicate JSON keys, and nonstandard JSON NaN/Infinity are rejected. Keep raw source files; this tool does not verify how laboratory data was obtained.

## Scientific rationale

- [BIPM SI Brochure](https://www.bipm.org/en/publications/si-brochure): the litre is a cubic decimetre. The identical denominator changes only notation, not the numerical result.
- [US EPA, Water Quality eXchange nutrient reporting guidance, p. 4](https://www.epa.gov/sites/default/files/2017-06/documents/wqx_nutrient_best_practices_guide.pdf#page=4): nutrient data require explicit reported species/basis. The tool preserves that distinction; no molecular mass conversion or chemical equilibrium calculation.
- [Rosstandart, GOST 31865-2012](https://protect.gost.ru/gost/details/36648840-1df5-4a6c-9fba-10ef2402a43d) defines a water-hardness unit; [UK Drinking Water Inspectorate](https://www.dwi.gov.uk/consumers/learn-more-about-your-water/water-hardness-hard-water/) uses CaCO₃ reporting. Those are different conventions, so an unspecified "degrees" label cannot establish a scale. This version deliberately avoids converting hardness scales.

All examples and tests are fabricated from scratch. No regulatory limits, water-safety determinations, classification, treatment equipment, or dosing recommendations are included. Results need professional verification for any health, regulatory or engineering use. Data is processed locally, but the output contains original data and should be handled as sensitively as the input.

## Release status

Initial standalone release. The library is not the KM WATER Android application and does not include that application's sources or data. It is an early-stage tool, not a certified laboratory or engineering product. See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).
