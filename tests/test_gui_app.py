import builtins

import pytest

from csv_bank_categorizer.gui import app


def test_parser_accepts_optional_files():
    args = app.build_parser().parse_args(["s.csv", "--rules", "r.toml", "--delimiter", ";"])
    assert (args.csv, args.rules, args.delimiter) == ("s.csv", "r.toml", ";")
    empty = app.build_parser().parse_args([])
    assert empty.csv is None and empty.rules is None


def test_main_explains_how_to_install_pyside6(monkeypatch, capsys):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("PySide6"):
            raise ImportError("no PySide6")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    assert app.main([]) == 2
    assert "pip install" in capsys.readouterr().err


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        app.main(["--version"])
    assert exc.value.code == 0
    assert "0.2.0" in capsys.readouterr().out
