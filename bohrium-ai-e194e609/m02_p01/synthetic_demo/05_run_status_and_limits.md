# Synthetic Demo Run Status & Limitations (M02)

- **Scope Notice**: This directory records a live local run on an invented synthetic `.docx` fixture (`SYNTHETIC_DEMO_01`) generated in a temporary directory and deleted immediately after parsing. It is **NOT** `P01_公开开发案例.docx` and **NOT** any pre-baked C01/C02/C03 answer.
- **Final Status**: `COMPLETED` (guard overall: `PASS`, PASS=3/3, BLOCK=0).
- **Missing Public Material**: Official CLI dataset `paper2arm-task-ai-e194e609-34be03f4` v1 includes only `C01/C02/C03` `input.json` and `common/` docs, with no `.docx` files.
- **Reproducibility Command**: `python3 -B tests/smoke_test.py && python3 -B tests/adversarial_test.py`
