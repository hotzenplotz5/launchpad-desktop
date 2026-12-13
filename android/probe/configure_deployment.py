"""Configure the isolated Qt 6.11.3 evaluation toolchain, not desktop runtime."""
from importlib.metadata import version
from pathlib import Path
import os
import shutil
import subprocess


P4A_COMMIT = "3762c88c56e3443efb8eba2a02a2604b680240fd"


def replace_once(path, anchor, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(anchor) != 1:
        raise RuntimeError("Unexpected upstream source: " + str(path.name))
    path.write_text(source.replace(anchor, replacement), encoding="utf-8")


def patch_gradle_retry(source):
    """Retry only an observed Maven Central HTTP 429 at Gradle assembly."""
    anchor = ('            output = shprint(gradlew, "clean", gradle_task, _tail=20,\n'
              '                             _critical=True, _env=env)')
    if source.count(anchor) != 1:
        raise RuntimeError("Unexpected pinned p4a Gradle assembly")
    replacement = """            for gradle_attempt in range(2):
                try:
                    output = shprint(gradlew, "clean", gradle_task, _tail=20,
                                     _critical=False, _env=env)
                    break
                except sh.ErrorReturnCode as exc:
                    lines = (exc.stdout + exc.stderr).decode("utf-8", errors="replace").splitlines()
                    rate_limited = any("https://repo.maven.apache.org/" in line and
                                       ("status code 429" in line or "HTTP 429" in line)
                                       for line in lines)
                    if gradle_attempt or not rate_limited:
                        raise
                    warning("Maven Central HTTP 429; retrying only Gradle assembly once in 30 seconds")
                    from time import sleep
                    sleep(30)"""
    return source.replace(anchor, replacement)


def prepare_mobile_p4a(directory):
    # Keep the working 3.11 pin. Backport only the Qt JNI bridge from
    # upstream PRs 3308 (merged) and 3403 (open), in the isolated CI checkout.
    subprocess.run(["git", "init", str(directory)], check=True)
    subprocess.run(["git", "-C", str(directory), "fetch", "--depth=1",
                    "https://github.com/kivy/python-for-android.git", P4A_COMMIT], check=True)
    subprocess.run(["git", "-C", str(directory), "checkout", "--detach", "FETCH_HEAD"], check=True)
    actual = subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()
    if actual != P4A_COMMIT:
        raise RuntimeError("Unexpected p4a commit")
    root = directory / "pythonforandroid"
    toolchain = root / "toolchain.py"
    patched = patch_gradle_retry(toolchain.read_text(encoding="utf-8"))
    compile(patched, str(toolchain), "exec")
    toolchain.write_text(patched, encoding="utf-8")
    bootstraps = root / "bootstraps"
    java = bootstraps / "qt/build/src/main/java/org/kivy/android"
    for name in ("LpdBuildNotifications.java", "LpdCredentialCrypto.java",
                 "LpdUpdateInstaller.java", "LpdUpdateProvider.java", "LpdMonitorJob.java", "LpdPayload.java"):
        shutil.copyfile(Path(__file__).resolve().parents[1] / "mobile" / name, java / name)
    activity = java / "PythonActivity.java"
    replace_once(activity,
                 '        PythonUtil.unpackAsset(mActivity, "private", app_root_file, true);\n'
                 '        PythonUtil.unpackPyBundle(mActivity, getApplicationInfo().nativeLibraryDir + "/" + "libpybundle", app_root_file, false);',
                 '        LpdPayload.unpack(mActivity, app_root_file);\n'
                 '        setEnvironmentVariable("LPD_ANDROID_VERSION_CODE", Long.toString(LpdPayload.version(mActivity)));')
    # Only the display resource changes: keep p4a name, distribution,
    # application ID, APK filename and signer unchanged for existing updates.
    strings = bootstraps / "qt/build/templates/strings.tmpl.xml"
    replace_once(strings, '<string name="app_name">{{ args.name }}</string>',
                 '<string name="app_name">Launchpad App</string>')
    manifest = bootstraps / "qt/build/templates/AndroidManifest.tmpl.xml"
    number = int(os.environ.get("GITHUB_RUN_NUMBER", "0"))
    if 0 < number < 2000000000 - 100000:
        # Gradle defaultConfig overrides a manifest-only versionCode. Set
        # the shared p4a build argument before either template is rendered.
        build_script = bootstraps / "common/build/build.py"
        replace_once(build_script, "    version_code = 0\n    if not args.numeric_version:",
                     f'    args.numeric_version = "{100000 + number}"\n'
                     "    version_code = 0\n    if not args.numeric_version:")
        compile(build_script.read_text(encoding="utf-8"), str(build_script), "exec")
    replace_once(manifest, "        {% for l in args.android_used_libs %}",
                 '        <provider android:name="org.kivy.android.LpdUpdateProvider"\n'
                 '                  android:authorities="{{ args.package }}.lpd-update"\n'
                 '                  android:exported="false" android:grantUriPermissions="true" />\n'
                 '        <service android:name="org.kivy.android.LpdMonitorJob"\n'
                 '                 android:permission="android.permission.BIND_JOB_SERVICE"\n'
                 '                 android:exported="true" android:process=":lpd_monitor" />\n'
                 "        {% for l in args.android_used_libs %}")
    # Common PythonService nativeStart exists in the pinned Qt main library.
    # Its headless loader otherwise asks for SDL's unqualified libmain.so.
    utility = bootstraps / "common/build/src/main/java/org/kivy/android/PythonUtil.java"
    replace_once(utility, '        libsList.add("main");',
                 '        addLibraryIfExists(libsList, "main_.*", libsDir);')
    # Do not stamp a failed extraction as current; p4a would skip the retry.
    source = utility.read_text(encoding="utf-8")
    failure = '                    Log.v(TAG, msg);\n                }\n            }\n\n            try {'
    if source.count(failure) != 2:
        raise RuntimeError("Unexpected extraction failure branches")
    utility.write_text(source.replace(failure, failure.replace('                }\n            }', '                }\n                return;\n            }')), encoding="utf-8")
    relative = Path("build/jni/application/src")
    qt = bootstraps / "qt" / relative
    shutil.copyfile(bootstraps / "webview" / relative / "pyjniusjni.c", qt / "pyjniusjni.c")
    native_bridge = qt / "pyjniusjni.c"
    replace_once(native_bridge, "#include <jni.h>", "#include <jni.h>\n#include <stdlib.h>\n#include <string.h>")
    replace_once(native_bridge, "/* Library init */", "\n/* Native Qt threads have no app Java stack. Cache the app classloader\n * in JNI_OnLoad, as recommended by Android's JNI documentation. */\nstatic jobject lpd_app_loader;\nstatic jmethodID lpd_load_class;\n\nstatic void lpd_cache_loader(JNIEnv *env) {\n    jclass owner = (*env)->FindClass(env, \"org/kivy/android/LpdCredentialCrypto\");\n    if (!owner) {\n        (*env)->ExceptionClear(env);\n        LOGE(\"LPD_ANDROID_CLASSLOADER_UNAVAILABLE\");\n        return;\n    }\n    jclass cls = (*env)->FindClass(env, \"java/lang/Class\");\n    jclass loader_cls = (*env)->FindClass(env, \"java/lang/ClassLoader\");\n    jmethodID get_loader = (*env)->GetMethodID(env, cls, \"getClassLoader\",\n                                              \"()Ljava/lang/ClassLoader;\");\n    lpd_load_class = (*env)->GetMethodID(env, loader_cls, \"loadClass\",\n                                         \"(Ljava/lang/String;)Ljava/lang/Class;\");\n    jobject loader = (*env)->CallObjectMethod(env, owner, get_loader);\n    if ((*env)->ExceptionCheck(env)) {\n        (*env)->ExceptionClear(env);\n    } else if (loader && lpd_load_class) {\n        lpd_app_loader = (*env)->NewGlobalRef(env, loader);\n    }\n    if (loader) (*env)->DeleteLocalRef(env, loader);\n    (*env)->DeleteLocalRef(env, owner);\n    (*env)->DeleteLocalRef(env, cls);\n    (*env)->DeleteLocalRef(env, loader_cls);\n    LOGI(\"LPD_ANDROID_CLASSLOADER_%s\", lpd_app_loader ? \"READY\" : \"UNAVAILABLE\");\n}\n\nJNIEXPORT jclass JNICALL LpdFindClass(JNIEnv *env, const char *name) {\n    if (!lpd_app_loader ||\n        (strncmp(name, \"org/kivy/android/\", 17) != 0 &&\n         strncmp(name, \"org/jnius/\", 10) != 0)) {\n        return (*env)->FindClass(env, name);\n    }\n    size_t n = strlen(name);\n    char *dotted = malloc(n + 1);\n    if (!dotted) return (*env)->FindClass(env, name);\n    for (size_t i = 0; i <= n; ++i)\n        dotted[i] = name[i] == '/' ? '.' : name[i];\n    jstring java_name = (*env)->NewStringUTF(env, dotted);\n    free(dotted);\n    if (!java_name) return NULL;\n    jclass result = (jclass)(*env)->CallObjectMethod(env, lpd_app_loader,\n                                                   lpd_load_class, java_name);\n    (*env)->DeleteLocalRef(env, java_name);\n    return result;\n}\n" + "\n/* Library init */")
    replace_once(native_bridge, "    Android_JNI_SetupThread();\n\n    return JNI_VERSION_1_4;",
                 "    lpd_cache_loader(env);\n    Android_JNI_SetupThread();\n\n    return JNI_VERSION_1_4;")
    replace_once(qt / "Android.mk", "LOCAL_SRC_FILES := start.c", "LOCAL_SRC_FILES := start.c pyjniusjni.c")
    recipe = root / "recipes/pyjnius/__init__.py"
    replace_once(recipe, "from os.path import join", "from os.path import exists, join\nfrom pathlib import Path\nimport re")
    replace_once(recipe, "    def get_recipe_env(self, arch, **kwargs):",
                 "    def prebuild_arch(self, arch):\n        super().prebuild_arch(arch)\n        source = Path(self.get_build_dir(arch.arch)) / \"jnius\"\n        pyx = source / \"jnius.pyx\"\n        declaration = '''cdef extern from *:\n    \"\"\"\n    #ifdef __cplusplus\n    extern \"C\"\n    #endif\n    jclass LpdFindClass(JNIEnv *, const char *);\n    \"\"\"\n    jclass LpdFindClass(JNIEnv *, const char *) noexcept nogil\n\n'''\n        text = pyx.read_text(encoding=\"utf-8\")\n        if \"jclass LpdFindClass(\" in text:\n            return\n        anchor = 'include \"jnius_env.pxi\"'\n        if text.count(anchor) != 1:\n            raise RuntimeError(\"Unexpected pinned PyJNIus JNI environment\")\n        pyx.write_text(text.replace(anchor, declaration + anchor), encoding=\"utf-8\")\n        for filename in (\"jnius_export_func.pxi\", \"jnius_export_class.pxi\",\n                         \"jnius_utils.pxi\", \"jnius_conversion.pxi\", \"jnius_proxy.pxi\"):\n            path = source / filename\n            text = path.read_text(encoding=\"utf-8\")\n            text = re.sub(r\"(\\w+)\\[0\\]\\.FindClass\\(\\1,\", r\"LpdFindClass(\\1,\", text)\n            path.write_text(text, encoding=\"utf-8\")\n        info(\"Mobile app-classloader lookup enabled\")\n\n" + "    def get_recipe_env(self, arch, **kwargs):")
    # p4a already installs host build prerequisites and sets PYTHONPATH to
    # native host stdlib extensions. PEP517 isolation replaces that path;
    # the relocated host interpreter then cannot import math (run 47663139650).
    # Build only this recipe without a second venv, using its host prerequisites.
    replace_once(recipe, '    hostpython_prerequisites = ["Cython<3.2"]',
                 '    hostpython_prerequisites = ["Cython~=3.1.2", "wheel"]\n'
                 '    extra_build_args = ["--no-isolation"]')
    replace_once(recipe, "        # Taken from CythonRecipe", """        generic_main_libs = (
            join(self.ctx.bootstrap.build_dir, 'libs', arch.arch, 'libmain_{}.so'.format(arch.arch)),
            join(self.ctx.bootstrap.build_dir, 'obj', 'local', arch.arch, 'libmain_{}.so'.format(arch.arch)),
        )
        if any(exists(lib) for lib in generic_main_libs):
            env['PYJNIUS_ANDROID_LIBMAIN'] = 'main_{}'.format(arch.arch)

        # Taken from CythonRecipe""")
    replace_once(recipe, "            ' -L{}'.format(join(self.ctx.bootstrap.build_dir, 'obj', 'local',",
                 "            ' -L{}'.format(join(self.ctx.bootstrap.build_dir, 'libs', arch.arch)) +\n"
                 "            ' -L{}'.format(join(self.ctx.bootstrap.build_dir, 'obj', 'local',")
    replace_once(recipe.with_name("genericndkbuild_jnienv_getter.patch"),
                 "+        return ['main', 'log']",
                 "+        return [getenv('PYJNIUS_ANDROID_LIBMAIN', 'main'), 'log']")
    compile(recipe.read_text(encoding="utf-8"), str(recipe), "exec")
    subprocess.run(["git", "-C", str(directory), "diff", "--check"], check=True)
    print("Mobile-only p4a Qt JNI compatibility patch applied")


def patch_qt_load_order(source):
    """Make QtCore's JNI initialization precede all other Qt modules."""
    anchor = '        modules = ",".join(pysidedeploy_config.modules)'
    if source.count(anchor) != 1:
        raise RuntimeError("Unexpected upstream Qt module configuration")
    # PySide 6.11.3 AndroidConfig uses list(set(modls)). Merely resolving
    # ELF dependencies does not run JNI_OnLoad for those dependencies.
    # Core first, then stable alphabetical order (also dependency order
    # for the current app's Gui/Network/OpenGL/Qml/Quick/QuickControls2).
    replacement = ('        modules = ",".join(sorted(pysidedeploy_config.modules,\n'
                   '                                  key=lambda module: (module != "Core", module)))\n'
                   '        logging.info("Qt native load order: %s", modules)')
    return source.replace(anchor, replacement)


def configure():
    import PySide6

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
    mobile_p4a = os.environ.get("LPD_MOBILE_P4A")
    if mobile_p4a:
        directory = Path(mobile_p4a).resolve()
        prepare_mobile_p4a(directory)
        replacement += '\n' + f'        self.set_value("app", "p4a.source_dir", {str(directory)!r})'
    # The probe uses urllib, independently of Qt's inferred permissions.
    permission_anchor = '        permissions = ", ".join(permissions)'
    if source.count(permission_anchor) != 1:
        raise RuntimeError("Unexpected upstream permission configuration")
    permission_lines = '        permissions.add("android.permission.INTERNET")\n'
    if mobile_p4a:
        permission_lines += '        permissions.add("android.permission.POST_NOTIFICATIONS")\n'
        # Required by Android 14+ for a JobScheduler network constraint;
        # normal manifest permission, no runtime prompt.
        permission_lines += '        permissions.add("android.permission.ACCESS_NETWORK_STATE")\n'
        permission_lines += '        permissions.add("android.permission.REQUEST_INSTALL_PACKAGES")\n'
    updated = source.replace(anchor, replacement).replace(
        permission_anchor, permission_lines + permission_anchor,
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
    if mobile_p4a:
        # Pinned p4a Python3 recipe requires these optional native recipes
        # for _lzma and _bz2, used by publication_chain on real Debian archives.
        requirements.extend(("pyjnius", "liblzma", "libbz2"))
    target_requirements = ",".join(["python3", "shiboken6", "PySide6", *requirements])
    updated = updated.replace(
        requirements_anchor,
        f'        self.set_value("app", "requirements", "{target_requirements}")',
    )
    ext_anchor = '        include_exts = f"{include_exts},qml,js"'
    if updated.count(ext_anchor) != 1:
        raise RuntimeError("Unexpected upstream asset configuration")
    asset_extensions = "qml,js,pem,json" if mobile_p4a else "qml,js,pem"
    updated = updated.replace(ext_anchor, '        include_exts = f"{include_exts},' + asset_extensions + '"')
    updated = patch_qt_load_order(updated)
    compile(updated, str(path), "exec")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(updated, encoding="utf-8")
    temporary.replace(path)
    print(f"Evaluation p4a pin: {P4A_COMMIT}; API 36, min API 28")


if __name__ == "__main__":
    configure()
