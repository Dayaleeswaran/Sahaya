# Local vision assets

Keep synthetic document photos in `samples/` and generated test PDFs in `test_output/`.

- `forms/` holds the official DRP Form B template as `drp-form-b.pdf`, or service-specific templates named `nic_first_time.pdf`, `nic_lost.pdf`, and `nic_damaged.pdf`. Use templates that match the application's field coordinates.
- `fonts/` holds Noto Sinhala and Tamil `.ttf` files for PDF text shaping.

Git ignores these directories. Use synthetic documents and identity numbers when testing.
