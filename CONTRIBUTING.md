# Contributing

Thanks for contributing to **Watermark Studio**.

## Local Development Setup
1. Install Python **3.12** (64-bit) on Windows.
2. Install dependencies:
   ```powershell
   pip install -r src\requirements.txt
   pip install onnxruntime rapidocr-onnxruntime windnd pyinstaller
   ```
3. Place `lama_fp32.onnx` (Apache 2.0, `Carve/LaMa-ONNX`) inside `models\lama_fp32.onnx`.
4. Run the app from source:
   ```powershell
   python src\app.py
   ```

## Verification Before Submitting Changes
Run the offline test suite and confirm all checks pass:
```powershell
python src\run_tests.py
```

## Rebuild Standalone EXE
Run `build_exe.bat` to rebuild `dist\WatermarkStudio\WatermarkStudio.exe` with the icon, assets, RapidOCR, and LaMa AI model bundled.

## Code Guidelines
- Keep **100% offline** runtime guarantees — never add telemetry, cloud APIs, or outbound requests.
- Keep heavy processing on background threads so the CustomTkinter UI stays responsive.
- Never commit `build/`, `dist/`, `*.spec`, or `models/*.onnx`.
