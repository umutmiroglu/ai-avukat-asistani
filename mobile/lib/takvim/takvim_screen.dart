// mobile/lib/takvim/takvim_screen.dart
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../auth/auth_service.dart';
import '../ictihat/ictihat_screen.dart';
import '../ocr/ocr_screen.dart';
import 'takvim_service.dart';
import 'durusma_ekle.dart';

class TakvimScreen extends StatefulWidget {
  const TakvimScreen({super.key});

  @override
  State<TakvimScreen> createState() => _TakvimScreenState();
}

class _TakvimScreenState extends State<TakvimScreen> {
  List<Durusma> _durusmalar = [];
  bool _yukleniyor = true;
  TakvimService? _service;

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
    _service = TakvimService(token: token);
    final liste = await _service!.listele();
    if (mounted) setState(() { _durusmalar = liste; _yukleniyor = false; });
  }

  Future<void> _sync() async {
    if (_service == null) return;
    final sonuc = await _service!.sync();
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('${sonuc['aktarilan']} dava aktarıldı')),
    );
    _yukle();
  }

  Future<void> _sil(Durusma d) async {
    if (_service == null) return;
    await _service!.sil(d.id);
    _yukle();
  }

  String _tarihFormat(String iso) {
    try {
      final dt = DateTime.parse(iso);
      return DateFormat('d MMMM yyyy HH:mm', 'tr_TR').format(dt);
    } catch (_) {
      return iso;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Duruşma Takvimi'),
        actions: [
          IconButton(
            icon: const Icon(Icons.sync),
            tooltip: 'Dava Kasasından Aktar',
            onPressed: _sync,
          ),
          IconButton(
            icon: const Icon(Icons.document_scanner),
            tooltip: 'Metin Çıkar (OCR)',
            onPressed: () => Navigator.push(context,
                MaterialPageRoute(builder: (_) => const OcrScreen())),
          ),
          IconButton(
            icon: const Icon(Icons.search),
            tooltip: 'İçtihat Ara',
            onPressed: () => Navigator.push(context,
                MaterialPageRoute(builder: (_) => const IctihatScreen())),
          ),
        ],
      ),
      body: _yukleniyor
          ? const Center(child: CircularProgressIndicator())
          : _durusmalar.isEmpty
              ? const Center(child: Text('Henüz duruşma yok.'))
              : ListView.separated(
                  itemCount: _durusmalar.length,
                  separatorBuilder: (context, index) => const Divider(height: 1),
                  itemBuilder: (_, i) {
                    final d = _durusmalar[i];
                    return ListTile(
                      leading: Icon(
                        d.kaynak == 'kasam_sync' ? Icons.folder : Icons.gavel,
                        color: Theme.of(context).colorScheme.primary,
                      ),
                      title: Text(d.davaAdi),
                      subtitle: Text('${d.mahkeme}\n${_tarihFormat(d.tarih)}'),
                      isThreeLine: true,
                      trailing: IconButton(
                        icon: const Icon(Icons.delete_outline),
                        onPressed: () => _sil(d),
                      ),
                    );
                  },
                ),
      floatingActionButton: FloatingActionButton(
        child: const Icon(Icons.add),
        onPressed: () async {
          final eklendi = await Navigator.push<bool>(
            context,
            MaterialPageRoute(
              builder: (_) => DurusmaEkle(service: _service!),
            ),
          );
          if (eklendi == true) _yukle();
        },
      ),
    );
  }
}
