# 极简桌面构建与签名

`assets/launcher/` 里是已在本机电视上跑通的极简桌面源码：原生 Android View，无第三方依赖、无资源文件、不联网、不申请权限。改包名/版本/界面后按下面流程重新生成 APK。

## 需要准备

| 工具 | 用途 | 说明 |
| --- | --- | --- |
| JDK 17+ | `javac`、`keytool` | JDK 17 编译 Android 4.3 兼容字节码用 `-source 8 -target 8 -cp android.jar`；JDK 17 已不接受 `-bootclasspath` |
| `aapt2` | 把 Manifest 编成二进制并生成资源 APK | Android SDK build-tools 或独立 aapt2 |
| `android.jar` | 编译期 Android API 存根 | 建议 API 18 或兼容版本 |
| `r8.jar` | 其中包含 `com.android.tools.r8.D8` | 也可直接用 Android SDK 的 `d8.bat` |
| Python 3 + `cryptography` | 运行 `scripts/sign_apk_v1.py` | 仅用标准库 + cryptography |

## 一键构建命令（PowerShell）

把下面变量改成你电脑上的真实路径，然后执行：

```powershell
$ErrorActionPreference = "Stop"

# 按实际路径修改
$repo    = "C:\path\to\letv-s40-air-l"
$aapt2   = "C:\Android\build-tools\34.0.0\aapt2.exe"
$jdk     = "C:\Program Files\Java\jdk-17\bin"
$android = "C:\Android\platforms\android-18\android.jar"
$r8      = "C:\Android\r8.jar"
$key     = "C:\keys\platform.pk8"
$cert    = "C:\keys\platform.x509.pem"

$build = Join-Path $env:TEMP "letv-launcher-build"
if (Test-Path $build) { Remove-Item -Recurse -Force $build }
New-Item -ItemType Directory -Path $build,(Join-Path $build "classes"),(Join-Path $build "dex") | Out-Null

$manifest = Join-Path $repo "assets\launcher\AndroidManifest.xml"
$java     = Join-Path $repo "assets\launcher\src\com\stv\launcher\activity\Launcher.java"

# 1) 生成仅含 Manifest 的资源 APK
& $aapt2 link -o (Join-Path $build "base.apk") --manifest $manifest -I $android --min-sdk-version 14 --target-sdk-version 18
if ($LASTEXITCODE -ne 0) { throw "aapt2 link 失败" }

# 2) 编译 Java
& (Join-Path $jdk "javac.exe") -source 8 -target 8 -encoding UTF-8 -cp $android -d (Join-Path $build "classes") $java
if ($LASTEXITCODE -ne 0) { throw "javac 失败" }

# 3) D8 生成 classes.dex
$classes = Get-ChildItem -Recurse (Join-Path $build "classes") -Filter *.class | ForEach-Object FullName
& (Join-Path $jdk "java.exe") -cp $r8 com.android.tools.r8.D8 --min-api 14 --lib $android --output (Join-Path $build "dex") @classes
if ($LASTEXITCODE -ne 0) { throw "d8 失败" }

# 4) 把 classes.dex 塞进资源 APK，生成未签名 APK
$py = @'
import zipfile, sys
base, dex, out = sys.argv[1:4]
zin = zipfile.ZipFile(base)
zout = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED)
for name in zin.namelist():
    if name == "classes.dex":
        continue
    zout.writestr(name, zin.read(name))
zout.writestr("classes.dex", open(dex, "rb").read())
zout.close(); zin.close()
print("wrote", out)
'@
$py | python - (Join-Path $build "base.apk") (Join-Path $build "dex\classes.dex") (Join-Path $build "unsigned.apk")

# 5) v1 平台签名
python (Join-Path $repo "scripts\sign_apk_v1.py") `
  (Join-Path $build "unsigned.apk") `
  (Join-Path $build "dex\classes.dex") `
  (Join-Path $build "launcher_signed.apk") `
  --key $key --cert $cert
if ($LASTEXITCODE -ne 0) { throw "签名失败" }

# 6) 自检
& (Join-Path $jdk "keytool.exe") -printcert -jarfile (Join-Path $build "launcher_signed.apk")
& $aapt2 dump badging (Join-Path $build "launcher_signed.apk") | Select-String "package:|launchable-activity"
```

预期输出包含：

- `package: name='com.stv.launcher' versionCode='20170510' versionName='1.0.3'`
- `leanback-launchable-activity: name='com.stv.launcher.activity.Launcher'`
- 证书 SHA-256 与 `references/device-notes.md` 里的平台证书一致。

构建说明：

- `d8` 可能提示 `Type java.util.Comparator was not found` / `java.lang.Runnable was not found`，这是 JDK17 的类库未作为 `--lib` 传入导致的脱糖警告，生成出的 dex 实测可在 Android 4.3 上运行；如需消除，可换 Android SDK 自带的 d8 或补传 JDK 类库。
- 如果 `aapt2 link` 报找不到资源，本桌面没有 `res/`，不需要 `-R`。
- 如果只是改桌面代码，以上流程即可；不要改 `versionCode` 低于 20170510，否则 `pm install -r` 会失败。

## 平台密钥

- 本机实测用的是一套公开的 **AOSP platform testkey**（`platform.pk8` / `platform.x509.pem`，CN=Android，SHA-256 见 `references/device-notes.md`）。
- 可以从 AOSP 源码的 `build/target/product/security/` 取得，或使用你设备的平台密钥；**本仓库不附带任何私钥**。
- `scripts/sign_apk_v1.py` 只做 v1 JAR 签名（Android 4.3 只认 v1），参数：
  ```text
  sign_apk_v1.py <base.apk> <classes.dex> <output.apk> --key platform.pk8 --cert platform.x509.pem
  ```
  内部会生成 `META-INF/MANIFEST.MF`、`META-INF/CERT.SF`、`META-INF/CERT.RSA`，并打印 `zip_ok=True`。
- 如果要在电视上安装后生效，还需要满足：
  - `package="com.stv.launcher"` 与原桌面一致；
  - `android:sharedUserId="android.uid.system"`；
  - 签名与原系统 `com.stv.launcher` 的签名一致（否则 `INSTALL_FAILED_UPDATE_INCOMPATIBLE` / `INSTALL_FAILED_SHARED_USER_INCOMPATIBLE`）；
  - `versionCode` 高于已安装的 20170509。
- 替换后必须冷重启，原因见 `references/pitfalls.md`。

## 修改桌面时的注意点

- `Launcher.java` 自己用代码创建所有 View，不依赖 `res/` 或 XML 布局；新增资源时需同时在 `aapt2 link` 引入 `res/` 并编译资源。
- `am start -n com.stv.launcher/.activity.Launcher` 可直接验证新桌面是否启动（需电视有 ADB）；想回原桌面时不要在设置里卸载 `com.stv.launcher`，先备份 APK。
- 图标从 `PackageManager.queryIntentActivities` 取 `ACTION_MAIN` + `CATEGORY_LAUNCHER`；排序按 label 排序。若想隐藏某些 App，可在 adapter 构建列表时按包名过滤。
- 桌面使用 `Theme.NoTitleBar.Fullscreen`，不要加 `FLAG_NOT_FOCUSABLE` 或透明主题，否则遥控器方向键无法操作。
- 内存占用实测约 26 MB；如果增加壁纸/动画/网络请求会破坏“极简”的初衷，也可能回到原桌面卡顿的老路。