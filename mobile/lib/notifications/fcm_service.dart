// mobile/lib/notifications/fcm_service.dart
import 'dart:convert';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

@pragma('vm:entry-point')
Future<void> _backgroundHandler(RemoteMessage message) async {
  // Background mesaj handler — FCM tarafından çağrılır
}

class FcmService {
  static final _localNotif = FlutterLocalNotificationsPlugin();

  static Future<void> init(String jwtToken) async {
    // Local notification kanalı (Android)
    const androidKanal = AndroidNotificationChannel(
      'jussi_durusma', 'Duruşma Bildirimleri',
      importance: Importance.high,
    );
    await _localNotif
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(androidKanal);

    await _localNotif.initialize(
      const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
        iOS: DarwinInitializationSettings(),
      ),
    );

    FirebaseMessaging.onBackgroundMessage(_backgroundHandler);

    // Foreground bildirim gösterimi
    FirebaseMessaging.onMessage.listen((msg) {
      final bildirim = msg.notification;
      if (bildirim == null) return;
      _localNotif.show(
        bildirim.hashCode,
        bildirim.title,
        bildirim.body,
        const NotificationDetails(
          android: AndroidNotificationDetails(
            'jussi_durusma', 'Duruşma Bildirimleri',
            importance: Importance.high,
            priority: Priority.high,
          ),
        ),
      );
    });

    // Token kayıt
    await _tokenKaydet(jwtToken);

    // Token yenilenince güncelle
    FirebaseMessaging.instance.onTokenRefresh.listen(
      (yeniToken) => _tokenGonder(yeniToken, jwtToken),
    );
  }

  static Future<void> _tokenKaydet(String jwtToken) async {
    final fcmToken = await FirebaseMessaging.instance.getToken();
    if (fcmToken == null) return;
    await _tokenGonder(fcmToken, jwtToken);
  }

  static Future<void> _tokenGonder(String fcmToken, String jwtToken) async {
    try {
      await http.post(
        Uri.parse('$kApiBase/api/mobil/fcm-token'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $jwtToken',
        },
        body: jsonEncode({'token': fcmToken}),
      );
    } catch (_) {}
  }
}
