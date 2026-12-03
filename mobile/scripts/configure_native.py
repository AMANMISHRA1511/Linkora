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
    'android.permission.FOREGROUND_SERVICE',
    'android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION',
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
    if not any(node.get(f'{{{android_ns}}}name') == 'app.linkora.linkora_flutter.ProjectionService'
               for node in application.findall('service')):
        ET.SubElement(application, 'service', {
            f'{{{android_ns}}}name': 'app.linkora.linkora_flutter.ProjectionService',
            f'{{{android_ns}}}exported': 'false',
            f'{{{android_ns}}}foregroundServiceType': 'mediaProjection',
        })
manifest.write(manifest_path, encoding='utf-8', xml_declaration=True)

kotlin = root / 'android/app/src/main/kotlin/app/linkora/linkora_flutter'
kotlin.mkdir(parents=True, exist_ok=True)
(kotlin / 'MainActivity.kt').write_text('''package app.linkora.linkora_flutter

import android.content.Intent
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
  override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
    super.configureFlutterEngine(flutterEngine)
    MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "app.linkora/projection")
      .setMethodCallHandler { call, result ->
        try {
          when (call.method) {
            "start" -> {
              ProjectionService.onReady = { result.success(null) }
              ProjectionService.onError = { e -> result.error("PROJECTION_SERVICE", e.message, null) }
              val intent = Intent(this, ProjectionService::class.java)
              if (Build.VERSION.SDK_INT >= 26) startForegroundService(intent) else startService(intent)
            }
            "stop" -> {
              stopService(Intent(this, ProjectionService::class.java))
              result.success(null)
            }
            else -> result.notImplemented()
          }
        } catch (e: Exception) { result.error("PROJECTION_SERVICE", e.message, null) }
      }
  }
}
''')
(kotlin / 'ProjectionService.kt').write_text('''package app.linkora.linkora_flutter

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder

class ProjectionService : Service() {
  companion object {
    var onReady: (() -> Unit)? = null
    var onError: ((Exception) -> Unit)? = null
  }
  override fun onBind(intent: Intent?): IBinder? = null

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    try {
    val channelId = "linkora_screen_share"
    if (Build.VERSION.SDK_INT >= 26) {
      val manager = getSystemService(NotificationManager::class.java)
      manager.createNotificationChannel(NotificationChannel(channelId,
        "Screen sharing", NotificationManager.IMPORTANCE_LOW))
    }
    val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, channelId)
      else Notification.Builder(this)
    val notification = builder.setContentTitle("Linkora screen sharing")
      .setContentText("Your screen is visible to call participants")
      .setSmallIcon(android.R.drawable.ic_menu_share).setOngoing(true).build()
    if (Build.VERSION.SDK_INT >= 29) {
      startForeground(3817, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
    } else startForeground(3817, notification)
    onReady?.invoke()
    onReady = null
    onError = null
    } catch (e: Exception) {
      onError?.invoke(e)
      onReady = null
      onError = null
      stopSelf()
    }
    return START_NOT_STICKY
  }
}
''')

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
