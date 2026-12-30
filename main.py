"""PyFoundry desktop launcher."""
import sys

from PySide6.QtWidgets import QApplication

from pyfoundry.design import theme
from pyfoundry.window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PyFoundry")
    app.setOrganizationName("WQZX")
    theme(app)
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
