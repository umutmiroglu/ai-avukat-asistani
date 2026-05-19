import 'package:flutter/material.dart';
import '../auth/auth_service.dart';
import 'profil_service.dart';

class ProfilScreen extends StatefulWidget {
  const ProfilScreen({super.key});

  @override
  State<ProfilScreen> createState() => _ProfilScreenState();
}

class _ProfilScreenState extends State<ProfilScreen> {
  Map<String, dynamic>? _bilgi;
  bool _yukleniyor = true;

  @override
  void initState() {
    super.initState();
    _yukle();
  }

  Future<void> _yukle() async {
    final token = await AuthService().tokenGetir();
    if (token == null) {
      if (mounted) Navigator.pushReplacementNamed(context, '/login');
      return;
    }
    final bilgi = await ProfilService(token: token).bilgiGetir();
    if (mounted) setState(() { _bilgi = bilgi; _yukleniyor = false; });
  }

  Future<void> _cikis() async {
    await AuthService().cikisYap();
    if (mounted) Navigator.pushReplacementNamed(context, '/login');
  }

  @override
  Widget build(BuildContext context) {
    if (_yukleniyor) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final bilgi = _bilgi!;
    final kullanim = (bilgi['aylik_kullanim'] as num?)?.toInt() ?? 0;
    final limit = (bilgi['aylik_limit'] as num?)?.toInt() ?? 5;
    final kalan = limit - kullanim;

    return Scaffold(
      appBar: AppBar(title: const Text('Profil')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                CircleAvatar(
                  radius: 28,
                  child: const Icon(Icons.person, size: 32),
                ),
                const SizedBox(width: 16),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      bilgi['username'] ?? '',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    const SizedBox(height: 4),
                    Chip(
                      label: Text(bilgi['tier'] ?? ''),
                      padding: EdgeInsets.zero,
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 32),
            Row(
              children: [
                _StatKart(deger: kullanim.toString(), etiket: 'Bu ay'),
                const SizedBox(width: 8),
                _StatKart(deger: limit.toString(), etiket: 'Limit'),
                const SizedBox(width: 8),
                _StatKart(deger: kalan.toString(), etiket: 'Kalan'),
              ],
            ),
            const Spacer(),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: Colors.red.shade700,
                ),
                icon: const Icon(Icons.logout),
                label: const Text('Cikis Yap'),
                onPressed: _cikis,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _StatKart extends StatelessWidget {
  final String deger;
  final String etiket;

  const _StatKart({required this.deger, required this.etiket});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 8),
          child: Column(
            children: [
              Text(
                deger,
                style: Theme.of(context)
                    .textTheme
                    .headlineMedium
                    ?.copyWith(fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 4),
              Text(etiket, style: Theme.of(context).textTheme.bodySmall),
            ],
          ),
        ),
      ),
    );
  }
}
