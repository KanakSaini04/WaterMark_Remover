# Security & Privacy Policy

## 100% Offline Guarantee
Watermark Studio is designed so **nothing leaves your PC**:
- Zero cloud APIs or external server uploads.
- Zero telemetry, analytics, or update checks.
- All detection (OpenCV, RapidOCR), inpainting (LaMa ONNX, OpenCV), PDF cleaning (PyMuPDF), and metadata scrubbing execute strictly on your local machine.

## File Safety
- Source files are never overwritten unless you explicitly choose the same filename during `EXPORT`.
- Exported images encode raw pixel arrays directly (dropping foreign `EXIF`, `XMP`, `IPTC`, and PNG text metadata).
- Exported PDFs are rebuilt into a fresh document and scrubbed with `garbage=4, clean=True` so deleted text/annotations and prior revision history are not retained.

## Supported Versions
| Version | Supported |
| :--- | :--- |
| `1.0.x` | Yes |

## Reporting a Vulnerability
Please report security issues privately via the repository's GitHub Security Advisory tab rather than opening a public issue with sensitive sample files.
