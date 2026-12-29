"""Entry point for Offline Watermark Remover (Windows Desktop GUI)."""

from ui.main_window import WatermarkRemoverApp


def main() -> None:
    app = WatermarkRemoverApp()
    app.mainloop()


if __name__ == "__main__":
    main()
