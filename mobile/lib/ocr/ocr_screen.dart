// mobile/lib/ocr/ocr_screen.dart
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import '../auth/auth_service.dart';
import '../ictihat/ictihat_screen.dart';
import 'ocr_service.dart';

class OcrScreen extends StatefulWidget {
  const OcrScreen({super.key});

  @override
  State<OcrScreen> createState() => _OcrScreenState();
}

class _OcrScreenState extends State<OcrScreen> {
  final _picker = ImagePicker();
  final _metinCtrl = TextEditingController();
  Uint8List? _gorselBytes;
  bool _isleniyor = false;
  OcrService? _service;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    final token = await AuthService().tokenGetir();
    if (token != null && mounted) {
      setState(() => _service = OcrService(token: token));
    }
  }

  Future<void> _gorselSec(ImageSource kaynak) async {
    final xfile = await _picker.pickImage(source: kaynak, imageQuality: 85);
    if (xfile == null) return;
    final bytes = await xfile.readAsBytes();
    setState(() {
      _gorselBytes = bytes;
      _metinCtrl.clear();
    });
    await _metinCikar(bytes, xfile.name, xfile.mimeType ?? 'image/jpeg');
  }

  Future<void> _metinCikar(Uint8List bytes, String ad, String mime) async {
    if (_service == null) return;
    setState(() => _isleniyor = true);
    final metin = await _service!.gorseldenMetinCikar(
        bytes, dosyaAdi: ad, mimeType: mime);
    if (!mounted) return;
    setState(() {
      _isleniyor = false;
      _metinCtrl.text = metin ?? '';
    });
    if (metin == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Metin çıkarılamadı.')),
      );
    }
  }

  void _ictihatAra() {
    final sorgu = _metinCtrl.text.trim();
    if (sorgu.isEmpty) return;
    Navigator.push(
      context,
      MaterialPageRoute(builder: (_) => IctihatScreen(baslangicSorgu: sorgu)),
    );
  }

  void _kopyala() {
    Clipboard.setData(ClipboardData(text: _metinCtrl.text));
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Metin kopyalandı.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Metin Çıkar (OCR)')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    icon: const Icon(Icons.camera_alt),
                    label: const Text('Kamera'),
                    onPressed: () => _gorselSec(ImageSource.camera),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton.icon(
                    icon: const Icon(Icons.photo_library),
                    label: const Text('Galeri'),
                    onPressed: () => _gorselSec(ImageSource.gallery),
                  ),
                ),
              ],
            ),
            if (_gorselBytes != null) ...[
              const SizedBox(height: 16),
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Image.memory(_gorselBytes!, height: 200, fit: BoxFit.cover),
              ),
            ],
            if (_isleniyor) ...[
              const SizedBox(height: 16),
              const LinearProgressIndicator(),
              const SizedBox(height: 8),
              const Center(child: Text('Metin çıkarılıyor...')),
            ],
            if (!_isleniyor && _metinCtrl.text.isNotEmpty) ...[
              const SizedBox(height: 16),
              TextField(
                controller: _metinCtrl,
                maxLines: null,
                decoration: const InputDecoration(
                  labelText: 'Çıkarılan Metin',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: FilledButton.icon(
                      icon: const Icon(Icons.search),
                      label: const Text('İçtihat Ara'),
                      onPressed: _ictihatAra,
                    ),
                  ),
                  const SizedBox(width: 12),
                  IconButton(
                    icon: const Icon(Icons.copy),
                    tooltip: 'Kopyala',
                    onPressed: _kopyala,
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
