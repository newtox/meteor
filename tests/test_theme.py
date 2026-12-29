from PySide6.QtCore import Qt

from tuxpad import theme


class App:
    scheme = Qt.ColorScheme.Light

    def styleHints(self):
        return self

    def colorScheme(self):
        return self.scheme


def test_system_theme_follows_the_desktop(monkeypatch):
    monkeypatch.setattr(theme.QApplication, "instance", staticmethod(App))
    assert theme.resolve_theme("system") == "light"
    monkeypatch.setattr(App, "scheme", Qt.ColorScheme.Dark)
    assert theme.resolve_theme("system") == "dark"
    assert theme.resolve_theme("light") == "light"
    assert theme.colors_for("system", "green")["accent"] == theme.colors_for("dark", "green")["accent"]
