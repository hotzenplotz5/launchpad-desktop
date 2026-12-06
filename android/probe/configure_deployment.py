"""Configure the isolated Qt 6.11.3 evaluation toolchain, not desktop runtime."""
from importlib.metadata import version
from pathlib import Path

import PySide6

P4A_COMMIT = "3762c88c56e3443efb8eba2a02a2604b680240fd"


def configure():
    if version("PySide6") != "6.11.3":
        raise RuntimeError("Review deployment compatibility for the new Qt version")
    path = Path(PySide6.__file__).parent / "scripts/deploy_lib/android/buildozer.py"
    source = path.read_text(encoding="utf-8")
    anchor = '        self.set_value("app", "p4a.branch", "develop")'
    if source.count(anchor) != 1 or '"p4a.commit"' in source:
        raise RuntimeError("Unexpected upstream deployment configuration")
    # Qt 6.11.3 target wheels require CPython 3.11, unlike current p4a develop.
    replacement = anchor + '\n' + f'        self.set_value("app", "p4a.commit", "{P4A_COMMIT}")'
    # Qt 6.11 Android Java bindings require a current Android platform.
    replacement += '\n        self.set_value("app", "android.api", "36")'
    replacement += '\n        self.set_value("app", "android.minapi", "28")'
    # The probe uses urllib, independently of Qt's inferred permissions.
    permission_anchor = '        permissions = ", ".join(permissions)'
    if source.count(permission_anchor) != 1:
        raise RuntimeError("Unexpected upstream permission configuration")
    updated = source.replace(anchor, replacement).replace(
        permission_anchor,
        '        permissions.add("android.permission.INTERNET")\n' + permission_anchor,
    )
    # Keep one dependency inventory for host and Android. No keyring extra.
    requirements = [
        line.strip()
        for line in Path(__file__).with_name("requirements-android.txt").read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip() and not line.startswith("#")
    ]
    requirements_anchor = '        self.set_value("app", "requirements", "python3,shiboken6,PySide6")'
    if updated.count(requirements_anchor) != 1:
        raise RuntimeError("Unexpected upstream requirements configuration")
    target_requirements = ",".join(["python3", "shiboken6", "PySide6", *requirements])
    updated = updated.replace(
        requirements_anchor,
        f'        self.set_value("app", "requirements", "{target_requirements}")',
    )
    ext_anchor = '        include_exts = f"{include_exts},qml,js"'
    if updated.count(ext_anchor) != 1:
        raise RuntimeError("Unexpected upstream asset configuration")
    updated = updated.replace(ext_anchor, '        include_exts = f"{include_exts},qml,js,pem"')
    compile(updated, str(path), "exec")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(updated, encoding="utf-8")
    temporary.replace(path)
    print(f"Evaluation p4a pin: {P4A_COMMIT}; API 36, min API 28")


if __name__ == "__main__":
    configure()
