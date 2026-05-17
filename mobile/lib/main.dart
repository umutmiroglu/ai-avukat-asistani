// mobile/lib/main.dart
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'auth/auth_service.dart';
import 'auth/login_screen.dart';
import 'notifications/fcm_service.dart';
import 'takvim/takvim_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('tr_TR', null);
  await Firebase.initializeApp();

  // Token varsa FCM'i başlat
  final token = await AuthService().tokenGetir();
  if (token != null) {
    await FcmService.init(token);
  }

  runApp(const JussiApp());
}

class JussiApp extends StatelessWidget {
  const JussiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Jussi',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1a3a5c)),
        useMaterial3: true,
      ),
      initialRoute: '/login',
      routes: {
        '/login': (_) => const LoginScreen(),
        '/takvim': (_) => const TakvimScreen(),
      },
    );
  }
}
