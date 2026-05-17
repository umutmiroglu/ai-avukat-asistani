// mobile/lib/auth/login_screen.dart
import 'package:flutter/material.dart';
import 'auth_service.dart';
import '../notifications/fcm_service.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _kullaniciCtrl = TextEditingController();
  final _sifreCtrl = TextEditingController();
  final _authService = AuthService();
  bool _yukleniyor = false;
  String? _hata;

  Future<void> _girisYap() async {
    setState(() { _yukleniyor = true; _hata = null; });
    final token = await _authService.girisYap(
      _kullaniciCtrl.text.trim(),
      _sifreCtrl.text,
    );
    if (!mounted) return;
    setState(() => _yukleniyor = false);
    if (token != null) {
      await FcmService.init(token);
      if (!mounted) return;
      Navigator.pushReplacementNamed(context, '/takvim');
    } else {
      setState(() => _hata = 'Kullanıcı adı veya şifre hatalı.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 360),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('Jussi', style: Theme.of(context).textTheme.headlineMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
                const SizedBox(height: 32),
                TextField(
                  controller: _kullaniciCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Kullanıcı Adı',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 16),
                TextField(
                  controller: _sifreCtrl,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'Şifre',
                    border: OutlineInputBorder(),
                  ),
                  onSubmitted: (_) => _girisYap(),
                ),
                if (_hata != null) ...[
                  const SizedBox(height: 8),
                  Text(_hata!, style: const TextStyle(color: Colors.red)),
                ],
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: _yukleniyor ? null : _girisYap,
                    child: _yukleniyor
                        ? const SizedBox(
                            height: 20, width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2))
                        : const Text('Giriş Yap'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
