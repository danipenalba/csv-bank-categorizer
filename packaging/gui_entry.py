"""Entry point used by PyInstaller (absolute import, because it runs as a plain script)."""

from csv_bank_categorizer.gui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
