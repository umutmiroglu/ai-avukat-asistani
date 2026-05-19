// mobile/lib/ictihat/ictihat_screen.dart
import 'package:flutter/material.dart';
import 'package:speech_to_text/speech_to_text.dart';
import '../auth/auth_service.dart';
import 'ictihat_service.dart';
import 'ictihat_detay.dart';

class IctihatScreen extends StatefulWidget {
  final String? baslangicSorgu;
  const IctihatScreen({super.key, this.baslangicSorgu});

  @override
  State<IctihatScreen> createState() => _IctihatScreenState();
}

class _IctihatScreenState extends State<IctihatScreen> {
  final _araCtrl = TextEditingController();
  final _stt = SpeechToText();
  List<IctihatSonuc> _sonuclar = [];
  bool _araniyor = false;
  bool _dinliyor = false;
  bool _sttHazir = false;
  IctihatService? _service;

  @override
  void initState() {
    super.initState();
    if (widget.baslangicSorgu != null) {
      _araCtrl.text = widget.baslangicSorgu!;
    }
    _init();
  }

  @override
  void didUpdateWidget(IctihatScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.baslangicSorgu != oldWidget.baslangicSorgu &&
        widget.baslangicSorgu != null &&
        widget.baslangicSorgu!.isNotEmpty) {
      _araCtrl.text = widget.baslangicSorgu!;
      _ara();
    }
  }

  Future<void> _init() async {
    final token = await AuthService().tokenGetir();
    if (token != null) {
      _service = IctihatService(token: token);
    }
    if (widget.baslangicSorgu != null && widget.baslangicSorgu!.isNotEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _ara());
    }
    final hazir = await _stt.initialize(
      onError: (_) => setState(() => _dinliyor = false),
      onStatus: (s) {
        if (s == 'done' || s == 'notListening') {
          setState(() => _dinliyor = false);
          if (_araCtrl.text.isNotEmpty) _ara();
        }
      },
    );
    if (mounted) setState(() => _sttHazir = hazir);
  }

  Future<void> _ara() async {
    if (_service == null || _araCtrl.text.isEmpty) return;
    setState(() {
      _araniyor = true;
      _sonuclar = [];
    });
    final sonuclar = await _service!.ara(_araCtrl.text.trim());
    if (mounted) {
      setState(() {
        _sonuclar = sonuclar;
        _araniyor = false;
      });
    }
  }

  Future<void> _sesliAra() async {
    if (!_sttHazir) return;
    if (_dinliyor) {
      await _stt.stop();
      setState(() => _dinliyor = false);
      return;
    }
    setState(() => _dinliyor = true);
    await _stt.listen(
      onResult: (r) {
        setState(() => _araCtrl.text = r.recognizedWords);
      },
      localeId: 'tr_TR',
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('İçtihat Ara')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _araCtrl,
                    decoration: InputDecoration(
                      hintText: 'Hukuki konu veya karar no...',
                      border: const OutlineInputBorder(),
                      suffixText: _dinliyor ? 'Dinleniyor...' : null,
                    ),
                    onSubmitted: (_) => _ara(),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton(
                  icon: Icon(_dinliyor ? Icons.mic : Icons.mic_none),
                  color: _dinliyor ? Colors.red : null,
                  tooltip: 'Sesli Ara',
                  onPressed: _sttHazir ? _sesliAra : null,
                ),
                IconButton(
                  icon: const Icon(Icons.search),
                  onPressed: _ara,
                ),
              ],
            ),
          ),
          if (_araniyor) const LinearProgressIndicator(),
          if (!_araniyor && _sonuclar.isEmpty && _araCtrl.text.isNotEmpty)
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text('Sonuç bulunamadı.'),
            ),
          Expanded(
            child: ListView.separated(
              itemCount: _sonuclar.length,
              separatorBuilder: (context2, index2) => const Divider(height: 1),
              itemBuilder: (_, i) {
                final s = _sonuclar[i];
                return ListTile(
                  title: Text(s.baslik,
                      maxLines: 2, overflow: TextOverflow.ellipsis),
                  subtitle: Text(s.ozet,
                      maxLines: 2, overflow: TextOverflow.ellipsis),
                  trailing: Text(s.tarih,
                      style: Theme.of(context).textTheme.bodySmall),
                  onTap: () => Navigator.push(
                    context,
                    MaterialPageRoute(builder: (_) => IctihatDetay(sonuc: s)),
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
