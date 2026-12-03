"""Configure generated Flutter platform projects for foreground WebRTC calls."""

from pathlib import Path
import plistlib
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
android_ns = 'http://schemas.android.com/apk/res/android'
ET.register_namespace('android', android_ns)
manifest_path = root / 'android/app/src/main/AndroidManifest.xml'
manifest = ET.parse(manifest_path)
parent = manifest.getroot()
permissions = [
    'android.permission.INTERNET',
    'android.permission.CAMERA',
    'android.permission.RECORD_AUDIO',
    'android.permission.MODIFY_AUDIO_SETTINGS',
    'android.permission.ACCESS_NETWORK_STATE',
]
existing = {node.get(f'{{{android_ns}}}name') for node in parent.findall('uses-permission')}
for permission in permissions:
    if permission not in existing:
        ET.SubElement(parent, 'uses-permission', {f'{{{android_ns}}}name': permission})
features = {node.get(f'{{{android_ns}}}name') for node in parent.findall('uses-feature')}
if 'android.hardware.camera' not in features:
    ET.SubElement(parent, 'uses-feature', {
        f'{{{android_ns}}}name': 'android.hardware.camera',
        f'{{{android_ns}}}required': 'false',
    })
application = parent.find('application')
if application is not None:
    application.set(f'{{{android_ns}}}label', 'Linkora')
manifest.write(manifest_path, encoding='utf-8', xml_declaration=True)

gradle = root / 'android/app/build.gradle.kts'
if gradle.exists():
    source = gradle.read_text()
    source = source.replace('minSdk = flutter.minSdkVersion', 'minSdk = 24')
    gradle.write_text(source)

plist_path = root / 'ios/Runner/Info.plist'
if plist_path.exists():
    with plist_path.open('rb') as file:
        plist = plistlib.load(file)
    plist['CFBundleDisplayName'] = 'Linkora'
    plist['NSCameraUsageDescription'] = 'Linkora uses the camera for video calls you join.'
    plist['NSMicrophoneUsageDescription'] = 'Linkora uses the microphone for calls you join.'
    with plist_path.open('wb') as file:
        plistlib.dump(plist, file)
