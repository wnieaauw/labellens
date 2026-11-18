# decode_barcode on ArTe-Lab Medium Barcode 1D (real EAN-13 phone photos)

Only EAN-13, EAN-8 and UPC-A are read; a photo that gives two different codes is refused (counted as no read).

| Set | n | correct | no read | of which refused (2 codes) | wrong digits | ms p50 |
|---|---|---|---|---|---|---|
| Dataset1 (autofocus) | 214 | 97.2% | 2.8% | 0 | 0.0% | 42 |
| Dataset2 (no autofocus) | 213 | 17.8% | 81.7% | 2 | 0.5% | 36 |
| All | 427 | 57.6% | 42.2% | 2 | 0.2% | 36 |

A wrong read is worse than no read: the agent would look up a different product. Wrong reads: Foto(749).jpg (4902520242204 -> 0022514242202).
